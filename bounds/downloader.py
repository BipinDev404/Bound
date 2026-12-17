"""yt-dlp integration, format selection, progress, and friendly errors."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional, Union

import yt_dlp


ProgressHook = Callable[[dict[str, Any]], None]


class DownloadError(Exception):
    """A download problem that can be shown directly to the user."""


class FormatUnavailableError(DownloadError):
    """Raised when a media item does not offer the selected format."""


@dataclass
class DownloadResult:
    title: str
    channel: str
    duration: Optional[Union[int, float]]
    saved_path: Path
    mode: str


def ffmpeg_path() -> Optional[str]:
    """Return the ffmpeg executable path if it is installed."""
    return shutil.which("ffmpeg")


def extract_info(url: str) -> dict[str, Any]:
    """Fetch metadata without downloading media."""
    options = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": False,
        "extract_flat": "in_playlist",
    }
    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=False)
    except yt_dlp.utils.DownloadError as error:
        raise DownloadError(friendly_error(str(error))) from error
    except (OSError, ValueError) as error:
        raise DownloadError(friendly_error(str(error))) from error
    if not isinstance(info, dict):
        raise DownloadError("Could not read video details from that link.")
    return info


def playlist_entries(info: dict[str, Any]) -> list[dict[str, Any]]:
    entries = info.get("entries")
    return [entry for entry in entries or [] if isinstance(entry, dict)]


def available_formats(info: dict[str, Any]) -> list[dict[str, str]]:
    """Build choices from formats actually reported by yt-dlp."""
    formats = info.get("formats") or []
    video_formats: set[tuple[int, str]] = set()
    has_audio = False
    has_video = False
    image_exts: set[str] = set()
    audio_exts: set[str] = set()
    image_extensions = {"avif", "bmp", "gif", "jpeg", "jpg", "png", "webp"}

    for media_format in formats:
        if not isinstance(media_format, dict):
            continue
        ext = str(media_format.get("ext") or "").lower()
        vcodec = media_format.get("vcodec")
        acodec = media_format.get("acodec")
        has_video_stream = bool(vcodec and vcodec != "none")
        has_audio_stream = bool(acodec and acodec != "none")
        has_video = has_video or has_video_stream
        has_audio = has_audio or has_audio_stream
        if has_audio_stream and ext:
            audio_exts.add(ext)
        height = media_format.get("height")
        if has_video_stream and isinstance(height, int) and height > 0 and ext:
            video_formats.add((height, ext))
        elif not has_video_stream and not has_audio_stream and ext in image_extensions:
            image_exts.add(ext)

    choices: list[dict[str, str]] = []
    for height, ext in sorted(video_formats, reverse=True):
        quality = f"{height}p"
        key = f"video:{quality}:{ext}"
        if ext == "mp4":
            selector = (
                f"bv*[height<={height}][ext=mp4]+ba[ext=m4a]"
                f"/b[height<={height}][ext=mp4]"
            )
        else:
            selector = (
                f"bv*[height<={height}][ext={ext}]+ba"
                f"/b[height<={height}][ext={ext}]"
            )
        choices.append(
            {
                "key": key,
                "label": f"Video  ·  {quality}  ·  {ext.upper()}",
                "mode": "video",
                "quality": quality,
                "audio_format": "",
                "selector": selector,
            }
        )

    if has_audio:
        if ffmpeg_path():
            audio_choices = [
                (audio_format, "bestaudio/best")
                for audio_format in ("MP3", "M4A")
            ]
        elif "m4a" in audio_exts:
            audio_choices = [("M4A", "bestaudio[ext=m4a]")]
        else:
            audio_choices = [
                (f"Original ({ext.upper()})", f"bestaudio[ext={ext}]")
                for ext in sorted(audio_exts)
            ]
        for audio_format, selector in audio_choices:
            is_conversion = audio_format in {"MP3", "M4A"}
            choices.append(
                {
                    "key": f"audio:{audio_format}",
                    "label": f"Audio  ·  {audio_format}",
                    "mode": "audio",
                    "quality": "Best",
                    "audio_format": audio_format if is_conversion else "",
                    "selector": selector,
                }
            )
    elif image_exts:
        for ext in sorted(image_exts):
            choices.append(
                {
                    "key": f"image:{ext}",
                    "label": f"Image  ·  {ext.upper()}",
                    "mode": "image",
                    "quality": "Best",
                    "audio_format": "",
                    "selector": f"best[ext={ext}]",
                }
            )

    if not choices:
        ext = str(info.get("ext") or "").lower()
        if ext in image_extensions:
            return [{
                "key": f"image:{ext}",
                "label": f"Image  ·  {ext.upper()}",
                "mode": "image",
                "quality": "Best",
                "audio_format": "",
                "selector": f"best[ext={ext}]",
            }]
        return [{
            "key": "video:Best",
            "label": "Best available",
            "mode": "video",
            "quality": "Best",
            "audio_format": "",
            "selector": _format_selector("video", "Best", None),
        }]
    return choices


def combine_format_choices(
    infos: list[dict[str, Any]],
) -> list[dict[str, str]]:
    """Combine formats across a playlist, preserving each distinct choice."""
    combined: dict[str, dict[str, str]] = {}
    for info in infos:
        for choice in available_formats(info):
            combined.setdefault(choice["key"], choice)
    return list(combined.values())


def _format_selector(mode: str, quality: str, audio_format: Optional[str]) -> str:
    if mode == "audio":
        if audio_format == "MP3":
            return "bestaudio/best"
        return "bestaudio[ext=m4a]/best[ext=m4a]/bestaudio/best"

    if quality == "Best":
        return "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]"
    height = quality.removesuffix("p")
    return (
        f"bv*[height<={height}][ext=mp4]+ba[ext=m4a]"
        f"/b[height<={height}][ext=mp4]"
    )


def _error_message(error: Exception) -> str:
    if isinstance(error, yt_dlp.utils.DownloadError):
        return friendly_error(str(error))
    if isinstance(error, OSError):
        return f"Could not save the file: {error.strerror or error}"
    return friendly_error(str(error))


def friendly_error(message: str) -> str:
    """Translate common yt-dlp/network failures to a short user-facing message."""
    lowered = message.lower()
    if "ffmpeg" in lowered or "postprocessing" in lowered:
        return "ffmpeg is required for this format. Install ffmpeg and try again."
    if any(term in lowered for term in ("private video", "sign in", "login required")):
        return "This video is private or requires an account."
    if any(term in lowered for term in ("unsupported url", "not a valid url")):
        return "That link is not supported or is invalid."
    if any(
        term in lowered
        for term in (
            "unable to download webpage",
            "unable to download api page",
            "timed out",
            "connection refused",
            "network is unreachable",
            "name or service not known",
            "no address associated with hostname",
            "temporary failure",
        )
    ):
        return "No internet connection. Check your network and try again."
    if any(term in lowered for term in ("video unavailable", "does not exist", "not available")):
        return "This video is unavailable."
    if "permission" in lowered or "access is denied" in lowered:
        return "Cannot write to the download folder. Check its permissions."
    return "Download failed. Check the link and try again."


def _is_format_unavailable(message: str) -> bool:
    lowered = message.lower()
    return any(
        phrase in lowered
        for phrase in (
            "requested format is not available",
            "requested format not available",
            "no video formats found",
            "no formats found",
            "no matching formats",
            "requested format is not available",
            "no such format",
            "format selection",
        )
    )


def download(
    url: str,
    output_folder: Path,
    mode: str = "video",
    quality: str = "Best",
    audio_format: Optional[str] = None,
    progress_hook: Optional[ProgressHook] = None,
    format_selector: Optional[str] = None,
) -> DownloadResult:
    """Download a single media URL and return the final saved file details."""
    output_folder = output_folder.expanduser()
    try:
        output_folder.mkdir(parents=True, exist_ok=True)
        options: dict[str, Any] = {
            "format": format_selector or _format_selector(mode, quality, audio_format),
            "outtmpl": str(output_folder / "%(title).200B [%(id)s].%(ext)s"),
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "restrictfilenames": False,
            "windowsfilenames": True,
        }
        if mode == "video" and (
            format_selector is None or "ext=mp4" in format_selector
        ):
            options["merge_output_format"] = "mp4"
        elif mode == "audio" and audio_format in {"MP3", "M4A"} and not (
            audio_format == "M4A"
            and format_selector is not None
            and "ext=m4a" in format_selector
            and not ffmpeg_path()
        ):
            if not ffmpeg_path():
                raise DownloadError(f"ffmpeg is required for {audio_format} conversion.")
            options["postprocessors"] = [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": audio_format.lower(),
                    "preferredquality": "0" if audio_format == "MP3" else "5",
                }
            ]
        if progress_hook is not None:
            options["progress_hooks"] = [progress_hook]

        final_file: list[str] = []

        def remember_final_file(data: dict[str, Any]) -> None:
            info_dict = data.get("info_dict")
            if data.get("status") == "finished" and isinstance(info_dict, dict):
                filepath = info_dict.get("filepath")
                if filepath:
                    final_file[:] = [str(filepath)]

        options["postprocessor_hooks"] = [remember_final_file]
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=True)
            if not isinstance(info, dict):
                raise DownloadError("The download completed without file details.")
            filename = info.get("_filename") or ydl.prepare_filename(info)
            if mode == "audio" and audio_format in {"MP3", "M4A"}:
                filename = str(Path(filename).with_suffix(f".{audio_format.lower()}"))
            final_path = Path(
                (final_file[0] if final_file else None)
                or info.get("filepath")
                or filename
            )
            return DownloadResult(
                title=str(info.get("title") or "Untitled"),
                channel=str(info.get("channel") or info.get("uploader") or "Unknown"),
                duration=info.get("duration"),
                saved_path=final_path,
                mode=mode,
            )
    except DownloadError:
        raise
    except (yt_dlp.utils.DownloadError, OSError, ValueError) as error:
        if isinstance(error, yt_dlp.utils.DownloadError) and _is_format_unavailable(
            str(error)
        ):
            raise FormatUnavailableError(
                "The selected format is unavailable for this item."
            ) from error
        raise DownloadError(_error_message(error)) from error
