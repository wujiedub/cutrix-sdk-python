from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any

from .._http import HTTPClient
from ..exceptions import APIError, SDKError
from ..models import (
    SentenceListResponse,
    TaskDownloadUrlResponse,
    UploadProgressCallback,
    UploadVideoCompleteResponse,
    UploadVideoInitResponse,
    VideoTaskDetailResponse,
    VideoTranslateTaskResponse,
    VideoTranslateToLanguageResponse,
)

# The API field ``erase_subtitle_region`` carries the subtitle area as
# "[x1,y1,x2,y2]": (x1, y1) is the top-left corner, (x2, y2) the bottom-right
# corner, both in pixels of the source video.
Point = tuple[float, float]


def _format_coordinate(value: float) -> str:
    """Render a pixel coordinate without a trailing ".0" for whole numbers."""
    as_int = int(value)
    return str(as_int) if as_int == value else str(value)


def _validate_point(point: object, name: str) -> Point:
    """Normalize one public corner argument into a validated ``(x, y)`` pair."""
    if not isinstance(point, (tuple, list)) or len(point) != 2:
        raise SDKError(f"{name} must be an (x, y) pair of pixel coordinates.")

    coordinates: list[float] = []
    for label, value in zip(("x", "y"), point):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise SDKError(f"{name} {label} must be a number of pixels, got {value!r}.")
        if value < 0:
            raise SDKError(f"{name} {label} must not be negative, got {value!r}.")
        coordinates.append(float(value))
    return (coordinates[0], coordinates[1])


def _format_subtitle_region(
    top_left: Point | None,
    bottom_right: Point | None,
) -> str | None:
    """Validate both corners and serialize them for the ``erase_subtitle_region`` field.

    Returns ``None`` when no region is given, so the field stays out of the request
    and the server keeps its whole-screen default.
    """
    if top_left is None and bottom_right is None:
        return None
    if top_left is None or bottom_right is None:
        raise SDKError(
            "subtitle_region_top_left and subtitle_region_bottom_right must be "
            "provided together."
        )

    x1, y1 = _validate_point(top_left, "subtitle_region_top_left")
    x2, y2 = _validate_point(bottom_right, "subtitle_region_bottom_right")
    if x2 <= x1 or y2 <= y1:
        raise SDKError(
            "subtitle_region_bottom_right must be to the bottom-right of "
            f"subtitle_region_top_left, got ({x1}, {y1}) -> ({x2}, {y2})."
        )

    return (
        f"[{_format_coordinate(x1)},{_format_coordinate(y1)},"
        f"{_format_coordinate(x2)},{_format_coordinate(y2)}]"
    )


# SRT is plain text; the server reads the part body directly, so a text MIME
# type keeps the upload unambiguous without relying on server-side sniffing.
_SRT_MEDIA_TYPE = "text/plain"


def _read_srt_part(path: str | Path, field_name: str) -> tuple[str, bytes, str]:
    """Read one local subtitle file into an ``(filename, content, content_type)`` part.

    Only existence is checked client-side; the server validates SRT format and
    content and reports ``100001`` on a bad file, mirroring how the video upload
    defers format checks to the server.
    """
    file = Path(path).expanduser()
    if not file.is_file():
        raise SDKError(f"Local {field_name} file does not exist: {file}")
    return (file.name, file.read_bytes(), _SRT_MEDIA_TYPE)


def _validate_video_url(url: object) -> str:
    """Check a public video link is a non-empty ``http(s)://`` URL before submitting.

    Mirrors the server's ``100001`` rule (``url`` must start with ``http(s)://``) but
    fails fast, so a typo never costs a request.  Whether the link is actually
    reachable stays the server's job -- it downloads the video -- so this checks the
    scheme only, not the content.
    """
    if not isinstance(url, str) or not url.lower().startswith(("http://", "https://")):
        raise SDKError(
            "url must be a publicly downloadable video link starting with "
            "http:// or https://."
        )
    return url


def _envelope_error_message(raw: dict[str, Any], code: Any) -> str:
    """Pick the most actionable text out of a failed API envelope.

    Every endpoint answers with HTTP 200 and reports failures in the body, where
    ``message`` is a machine-readable key (``permission_denied``) and ``display_message``
    spells out what went wrong.  Only the text is surfaced here; the business ``code``
    and ``detail`` stay reachable through :attr:`APIError.raw_response`.
    """
    for field in ("display_message", "message"):
        value = raw.get(field)
        if isinstance(value, str) and value:
            return value
    return f"API returned code {code}"


class VideoResource:
    _GET_TASK_MIN_INTERVAL_SECONDS = 1.0
    # Creating a task from a URL is synchronous server-side: the API downloads and
    # probes the remote video (to read its duration) before answering, so a slow CDN
    # link can block well past the 30s client default.  Give this one call a generous
    # floor so a legit link never surfaces as a client-side timeout (see the URL
    # regression reported by users on a ~30s download).
    _URL_CREATE_MIN_TIMEOUT_SECONDS = 300.0

    def __init__(self, http_client: HTTPClient) -> None:
        # See: docs/ARCHITECTURE.md#resource-layer
        self._http = http_client
        self._get_task_lock = threading.Lock()
        self._next_get_task_at = 0.0

    def translate(
        self,
        *,
        file_path: str | Path | None = None,
        url: str | None = None,
        target_lang: str,
        source_lang: str = "auto",
        task_name: str | None = None,
        add_subtitle: bool = True,
        erase_original_subtitle: bool = False,
        remove_cutrix_logo: bool = False,
        lip_sync: bool = False,
        subtitle_region_top_left: Point | None = None,
        subtitle_region_bottom_right: Point | None = None,
        origin_srt: str | Path | None = None,
        target_srt: str | Path | None = None,
        progress_callback: UploadProgressCallback | None = None,
    ) -> VideoTranslateTaskResponse:
        """Create a video translation task from a local file or a public video link.

        Provide exactly one of ``file_path`` (a local video the SDK uploads for you)
        or ``url`` (a publicly downloadable video link the server fetches); passing
        both or neither raises :class:`~cutrix.exceptions.SDKError`.

        Args:
            file_path: Local path of the source video file to upload.  Mutually
                exclusive with ``url``.
            url: Publicly downloadable ``http(s)://`` video link.  The server downloads
                it, so no file is uploaded and ``progress_callback`` never fires; the
                returned task starts in ``status == "downloading"``.  Because the server
                fetches the link synchronously before answering, this call uses a longer
                request timeout (at least 300 seconds, or the client's own timeout when
                larger) so a slow CDN link doesn't surface as a client-side timeout.
                Mutually exclusive with ``file_path``.
            target_lang: BCP-47 language code for the output language.
                See :data:`cutrix.TARGET_LANGUAGES` for supported values.
            source_lang: BCP-47 language code of the source audio, or ``"auto"`` for
                automatic detection.  See :data:`cutrix.SOURCE_LANGUAGES` for supported
                values.  Defaults to ``"auto"``.
            task_name: Optional human-readable label for the task.
            add_subtitle: Whether to burn subtitles into the output video. Defaults to ``True``.
            erase_original_subtitle: Whether to erase existing hard-coded subtitles from the
                source video before adding translated ones. Defaults to ``False``.
            remove_cutrix_logo: Whether to request removal of the built-in Cutrix logo
                from the output. This means the **opposite** of the API field ``is_logo``
                (a keep-logo flag): ``False`` keeps the logo (``is_logo=True``), ``True``
                removes it (``is_logo=False``). Defaults to ``False`` (logo kept).
            lip_sync: Whether to sync lip according to the translated voice.
            subtitle_region_top_left: ``(x, y)`` pixel coordinate of the top-left corner of the
                subtitle area, measured against the source video resolution. Must be passed
                together with ``subtitle_region_bottom_right``. Maps to the API fields
                ``erase_subtitle_type="region"`` and ``erase_subtitle_region="[x1,y1,x2,y2]"``,
                which restricts subtitle processing to that area instead of the whole frame.
                Takes effect only when ``erase_original_subtitle=True``. Defaults to ``None``,
                which keeps the whole-screen default.
            subtitle_region_bottom_right: ``(x, y)`` pixel coordinate of the bottom-right corner
                of the subtitle area. See ``subtitle_region_top_left``.
            origin_srt: Optional local path to a source-language ``.srt`` subtitle file.
                When provided, the server skips speech recognition and translates from
                this text instead of the video audio.
            target_srt: Optional local path to a target-language ``.srt`` subtitle file.
                When provided, the server skips translation and goes straight to
                dubbing/subtitling from this text.
            progress_callback: Optional callback receiving upload progress percentages from
                0 to 100.

        Returns:
            :class:`VideoTranslateTaskResponse` containing the ``task_id`` for polling.
        """
        if file_path is not None and url is not None:
            raise SDKError("Provide only one of file_path or url, not both.")
        if file_path is None and url is None:
            raise SDKError(
                "Provide one of file_path (a local video) or url (a video link)."
            )

        # Validated before the upload so a bad region never costs a full file transfer.
        subtitle_region = _format_subtitle_region(
            subtitle_region_top_left,
            subtitle_region_bottom_right,
        )

        # Read subtitle files before the upload too, so a missing/broken .srt fails
        # fast instead of after the (expensive) video has already been transferred.
        srt_files: dict[str, tuple[str, bytes, str]] = {}
        if origin_srt is not None:
            srt_files["origin_srt"] = _read_srt_part(origin_srt, "origin_srt")
        if target_srt is not None:
            srt_files["target_srt"] = _read_srt_part(target_srt, "target_srt")

        upload_video_id = ""
        video_url = ""
        if url is not None:
            # The server fetches the link itself, so there is no local upload to run
            # and nothing for progress_callback to report on this path.
            video_url = _validate_video_url(url)
        elif file_path is not None:
            path = Path(file_path).expanduser()
            if not path.is_file():
                raise SDKError(f"Local file does not exist: {path}")

            if progress_callback is not None:
                progress_callback(0)

            init = self._init_upload_video(path.name)
            self._upload_to_cos(
                file_path=path,
                init=init,
                progress_callback=progress_callback,
            )
            self._complete_upload_video(init.upload_video_id)
            upload_video_id = init.upload_video_id
            if progress_callback is not None:
                progress_callback(100)

        create_timeout: float | None = None
        if url is not None:
            # Only raise, never lower: honour a caller who already configured a
            # longer client timeout, but lift the common 30s default for this slow
            # endpoint so remote-download latency doesn't trip ReadTimeout.
            create_timeout = max(
                self._URL_CREATE_MIN_TIMEOUT_SECONDS,
                self._http.timeout,
            )

        raw = self._http.request_form(
            "POST",
            "/translate_video_task/create",
            data=self._build_create_form(
                upload_video_id=upload_video_id,
                url=video_url,
                target_lang=target_lang,
                source_lang=source_lang,
                task_name=task_name,
                add_subtitle=add_subtitle,
                erase_original_subtitle=erase_original_subtitle,
                remove_cutrix_logo=remove_cutrix_logo,
                lip_sync=lip_sync,
                subtitle_region=subtitle_region,
            ),
            files=srt_files,
            timeout=create_timeout,
        )
        detail = self._unwrap(raw)
        return VideoTranslateTaskResponse.model_validate(detail)

    def translate_file(
        self,
        *,
        file_path: str | Path | None = None,
        url: str | None = None,
        target_lang: str,
        source_lang: str = "auto",
        task_name: str | None = None,
        add_subtitle: bool = True,
        erase_original_subtitle: bool = False,
        remove_cutrix_logo: bool = False,
        lip_sync: bool = False,
        subtitle_region_top_left: Point | None = None,
        subtitle_region_bottom_right: Point | None = None,
        origin_srt: str | Path | None = None,
        target_srt: str | Path | None = None,
        progress_callback: UploadProgressCallback | None = None,
    ) -> VideoTranslateTaskResponse:
        """Backward-compatible alias for :meth:`translate`."""
        return self.translate(
            file_path=file_path,
            url=url,
            target_lang=target_lang,
            source_lang=source_lang,
            task_name=task_name,
            add_subtitle=add_subtitle,
            erase_original_subtitle=erase_original_subtitle,
            remove_cutrix_logo=remove_cutrix_logo,
            lip_sync=lip_sync,
            subtitle_region_top_left=subtitle_region_top_left,
            subtitle_region_bottom_right=subtitle_region_bottom_right,
            origin_srt=origin_srt,
            target_srt=target_srt,
            progress_callback=progress_callback,
        )

    def translate_to_language(
        self,
        *,
        task_id: int,
        target_lang: str,
        task_name: str | None = None,
        add_subtitle: bool | None = None,
        subtitle_pos_y: float | None = None,
        remove_cutrix_logo: bool | None = None,
        remove_background_audio: bool | None = None,
    ) -> VideoTranslateToLanguageResponse:
        """Clone an already-translated task into a new target language (加译).

        Reuses the source task's proofread text and ASR/VSR intermediate results, so
        speech recognition is skipped and processing resumes directly at the
        translation step.  No video is re-uploaded.  The result is a brand-new,
        independent task; poll its ``task_id`` with :meth:`get_task` until
        ``status == "succeed"``, then read artifacts exactly as for a normal task.

        Args:
            task_id: Source task ID. Must belong to this account and be in
                ``status == "succeed"``; a task older than 30 days or a rewrite-type
                task has no reusable artifacts and will be rejected (see
                :attr:`VideoTaskDetailResponse.able_to_clone`).
            target_lang: New BCP-47 target language code. Must differ from the source
                task's ``target_lang``.  See :data:`cutrix.TARGET_LANGUAGES`.
            task_name: Optional name for the new task; when omitted the source task's
                name is reused (max 512 characters).
            add_subtitle: Optional override for burning subtitles; when omitted the
                source task's setting is reused.
            subtitle_pos_y: Optional subtitle vertical position ratio (about ``0~1``);
                when omitted the source task's setting is reused.
            remove_cutrix_logo: Optional override for the built-in logo. Maps inversely
                to the API field ``is_logo`` (a keep-logo flag), same as in
                :meth:`translate`: ``True`` removes the logo, ``False`` keeps it. When
                omitted the source task's setting is reused.
            remove_background_audio: Optional override for keeping vocals only; when
                omitted the source task's setting is reused.

        Returns:
            :class:`VideoTranslateToLanguageResponse` whose ``task_id`` is the **new**
            task and ``source_task_id`` points back at ``task_id`` passed in.

        Raises:
            APIError: ``target_lang`` empty or equal to the source task's, the source
                task is not ``succeed``, ``task_name`` too long, or no active plan
                (``100001``); the source ``task_id`` missing or not yours (``100004``);
                insufficient credits (``400005``); or concurrency limit reached
                (``429``).
        """
        raw = self._http.request_form(
            "POST",
            "/translate_video_task/translate_to_language",
            data=self._build_clone_form(
                task_id=task_id,
                target_lang=target_lang,
                task_name=task_name,
                add_subtitle=add_subtitle,
                subtitle_pos_y=subtitle_pos_y,
                remove_cutrix_logo=remove_cutrix_logo,
                remove_background_audio=remove_background_audio,
            ),
        )
        detail = self._unwrap(raw)
        return VideoTranslateToLanguageResponse.model_validate(detail)

    def get_task(self, *, task_id: int) -> VideoTaskDetailResponse:
        """Fetch a video translation task by task ID."""
        self._throttle_get_task()
        raw = self._http.request_form(
            "POST",
            "/get_video_task",
            data={"task_id": str(task_id)},
        )
        detail = self._unwrap(raw)
        return VideoTaskDetailResponse.model_validate(detail)

    def get_srt_download_url(self, *, task_id: int) -> TaskDownloadUrlResponse:
        """Fetch a signed download URL for the translated subtitles of a task.

        The subtitle file name is chosen by the processing engine and recorded in the
        task's intermediate result, so it is not a parameter here: the server resolves
        the real path and signs that object.

        Args:
            task_id: Task identifier returned by :meth:`translate`.

        Returns:
            :class:`TaskDownloadUrlResponse` whose ``url`` serves the ``.srt`` file as an
            attachment and stays valid for 12 hours.

        Raises:
            APIError: The task does not exist or is not yours (``code`` ``400001``), it
                has not reached ``succeed`` yet (``100001``), the subtitle file is not
                there yet (``100001`` with ``detail.reason`` ``translated_srt_not_ready``),
                or the account runs a ``free`` plan, which does not include subtitle
                download (``100003`` with ``detail.reason`` ``srt_requires_paid_plan``).
        """
        return self._request_download_url("/get_task_srt_download_url", task_id=task_id)

    def get_voice_download_url(self, *, task_id: int) -> TaskDownloadUrlResponse:
        """Fetch a signed download URL for the translated voice track of a task.

        The file holds the dubbed voice only; background audio and music stay in the
        translated video.

        Args:
            task_id: Task identifier returned by :meth:`translate`.

        Returns:
            :class:`TaskDownloadUrlResponse` whose ``url`` serves a 24 kHz mono ``.wav``
            file as an attachment and stays valid for 12 hours.

        Raises:
            APIError: The task does not exist or is not yours (``code`` ``400001``), it
                has not reached ``succeed`` yet (``100001``), or the voice track is not
                there yet (``100001`` with ``detail.reason``
                ``translated_voice_not_ready``).
        """
        return self._request_download_url("/get_task_voice_download_url", task_id=task_id)

    def get_sentence_list(self, *, task_id: int) -> SentenceListResponse:
        """Fetch the per-sentence source and target timeline of a finished task.

        Timestamps are **milliseconds**, not seconds; the response repeats the unit in
        :attr:`SentenceListResponse.time_unit`.  Sentences keep the stored timeline
        order.  Unlike the editor endpoints this returns text and timing only — no audio
        clip per sentence — so it stays cheap to pull.

        Args:
            task_id: Task identifier returned by :meth:`translate`.

        Returns:
            :class:`SentenceListResponse`; every
            :class:`~cutrix.models.video.SentenceItem` carries ``start``, ``end``,
            ``speaker``, ``text`` and ``translated_text``.  ``speaker`` is a numeric
            string such as ``"1"``, not a person's name, and is empty when the task has
            no speaker-separation result.

        Raises:
            APIError: The task does not exist or is not yours (``code`` ``400001``), it
                has not reached ``succeed`` yet (``100001``), or its intermediate result
                holds no sentence list yet (``100001`` with ``detail.reason``
                ``intermediate_result_not_ready``, ``intermediate_result_unparsable`` or
                ``sentence_list_not_ready``).
        """
        raw = self._http.request_form(
            "POST",
            "/get_sentence_list",
            data={"task_id": str(task_id)},
        )
        detail = self._unwrap(raw)
        return SentenceListResponse.model_validate(detail)

    def _build_create_form(
        self,
        *,
        upload_video_id: str,
        url: str,
        target_lang: str,
        source_lang: str,
        task_name: str | None,
        add_subtitle: bool,
        erase_original_subtitle: bool,
        remove_cutrix_logo: bool,
        lip_sync: bool,
        subtitle_region: str | None = None,
    ) -> dict[str, str]:
        # `is_logo` is the API's keep-logo flag and means the opposite of
        # `remove_cutrix_logo`: asking to remove the logo clears `is_logo`.
        # `url` and `upload_video_id` are the server's interchangeable source fields:
        # exactly one is non-empty, the other stays "" (the API treats "" as unset).
        form: dict[str, str] = {
            "url": url,
            "upload_video_id": upload_video_id,
            "target_lang": target_lang,
            "source_lang": source_lang,
            "task_name": task_name or "",
            "add_subtitle": str(add_subtitle).lower(),
            "erase_original_subtitle": str(erase_original_subtitle).lower(),
            # Fixed internal fields — not exposed to callers in this SDK version.
            "type": "one_click",
            "is_multi_speaker": "true",
            "dynamic_adjust_duration": "true",
            "is_logo": str(not remove_cutrix_logo).lower(),
            "lip_sync": str(lip_sync).lower(),
        }
        if subtitle_region is not None:
            # See: docs/ARCHITECTURE.md#client-to-resource-to-http
            form["erase_subtitle_type"] = "region"
            form["erase_subtitle_region"] = subtitle_region
        return form

    def _build_clone_form(
        self,
        *,
        task_id: int,
        target_lang: str,
        task_name: str | None,
        add_subtitle: bool | None,
        subtitle_pos_y: float | None,
        remove_cutrix_logo: bool | None,
        remove_background_audio: bool | None,
    ) -> dict[str, str]:
        form: dict[str, str] = {
            "task_id": str(task_id),
            "target_lang": target_lang,
        }
        # Optional overrides are sent only when the caller set them, so the server
        # inherits the source task's value otherwise.  Sending an explicit
        # "false"/"0" would override rather than inherit.
        if task_name is not None:
            form["task_name"] = task_name
        if add_subtitle is not None:
            form["add_subtitle"] = str(add_subtitle).lower()
        if subtitle_pos_y is not None:
            form["subtitle_pos_y"] = str(subtitle_pos_y)
        if remove_cutrix_logo is not None:
            # `is_logo` is the keep-logo flag, the opposite of `remove_cutrix_logo`:
            # removing the logo clears `is_logo`.
            form["is_logo"] = str(not remove_cutrix_logo).lower()
        if remove_background_audio is not None:
            form["remove_background_audio"] = str(remove_background_audio).lower()
        return form

    def _init_upload_video(self, file_name: str) -> UploadVideoInitResponse:
        raw = self._http.request_form(
            "POST",
            "/upload_video/init",
            data={"file_name": file_name},
        )
        detail = self._unwrap(raw)
        return UploadVideoInitResponse.model_validate(detail)

    def _complete_upload_video(self, upload_video_id: str) -> UploadVideoCompleteResponse:
        raw = self._http.request_form(
            "POST",
            "/upload_video/complete",
            data={"upload_video_id": upload_video_id},
        )
        detail = self._unwrap(raw)
        return UploadVideoCompleteResponse.model_validate(detail)

    def _upload_to_cos(
        self,
        *,
        file_path: Path,
        init: UploadVideoInitResponse,
        progress_callback: UploadProgressCallback | None,
    ) -> None:
        try:
            from qcloud_cos import CosConfig, CosS3Client
        except ImportError as exc:
            raise SDKError(
                "Missing required dependency 'cos-python-sdk-v5'. "
                "Install the package with: pip install cutrix-video-translate-sdk"
            ) from exc

        config = CosConfig(
            Region=init.sts.region,
            SecretId=init.sts.tmp_secret_id,
            SecretKey=init.sts.tmp_secret_key,
            Token=init.sts.session_token,
        )
        client = CosS3Client(config)

        def _report_progress(consumed_bytes: int, total_bytes: int) -> None:
            if progress_callback is None or total_bytes <= 0:
                return
            progress = round(consumed_bytes / total_bytes * 95)
            progress_callback(progress)

        # MD5 is disabled to avoid the extra per-chunk computation overhead
        # on large files; COS server-side integrity checks remain active.
        client.upload_file(
            Bucket=init.sts.bucket,
            Key=init.upload_cos_key,
            LocalFilePath=str(file_path),
            EnableMD5=False,
            progress_callback=_report_progress,
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _request_download_url(self, path: str, *, task_id: int) -> TaskDownloadUrlResponse:
        """Call one of the signed-address endpoints, which all answer with ``{"url": ...}``."""
        raw = self._http.request_form(
            "POST",
            path,
            data={"task_id": str(task_id)},
        )
        detail = self._unwrap(raw)
        return TaskDownloadUrlResponse.model_validate(detail)

    def _throttle_get_task(self) -> None:
        """Apply a small per-client delay to avoid hot-loop task polling."""
        with self._get_task_lock:
            now = time.monotonic()
            wait_seconds = self._next_get_task_at - now
            if wait_seconds > 0:
                time.sleep(wait_seconds)
                now = self._next_get_task_at

            self._next_get_task_at = now + self._GET_TASK_MIN_INTERVAL_SECONDS

    def _unwrap(self, raw: dict[str, Any]) -> dict[str, Any]:
        """Extract ``detail`` from the standard API envelope.

        The Cutrix API wraps every response in::

            {"code": 0, "message": "success", "detail": {...}}

        A non-zero ``code`` is treated as an application-level error.
        """
        code = raw.get("code")
        if code != 0:
            raise APIError(
                message=_envelope_error_message(raw, code),
                status_code=None,
                raw_response=raw,
            )

        detail = raw.get("detail")
        if not isinstance(detail, dict):
            raise APIError(
                message="Expected 'detail' object in API response.",
                status_code=None,
                raw_response=raw,
            )
        return detail
