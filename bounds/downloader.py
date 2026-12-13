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


def download(
    url: str,
    output_folder: Path,
    mode: str = "video",
    quality: str = "Best",
    audio_format: Optional[str] = None,
    progress_hook: Optional[ProgressHook] = None,
) -> DownloadResult:
    """Download a single media URL and return the final saved file details."""
    output_folder = output_folder.expanduser()
    try:
        output_folder.mkdir(parents=True, exist_ok=True)
        options: dict[str, Any] = {
            "format": _format_selector(mode, quality, audio_format),
            "outtmpl": str(output_folder / "%(title).200B [%(id)s].%(ext)s"),
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "restrictfilenames": False,
            "windowsfilenames": True,
        }
        if mode == "video":
            options["merge_output_format"] = "mp4"
        elif audio_format == "MP3":
            if not ffmpeg_path():
                raise DownloadError("ffmpeg is required for MP3 conversion.")
            options["postprocessors"] = [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "0",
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
            if mode == "audio" and audio_format == "MP3":
                filename = str(Path(filename).with_suffix(".mp3"))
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
                mode="audio" if mode == "audio" else "video",
            )
    except DownloadError:
        raise
    except (yt_dlp.utils.DownloadError, OSError, ValueError) as error:
        raise DownloadError(_error_message(error)) from error
