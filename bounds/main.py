"""Bounds command-line entry point and interactive workflow."""

from __future__ import annotations

import argparse
import base64
import json
import platform
import queue
import re
import shutil
import subprocess
import sys
import threading
from dataclasses import asdict
from pathlib import Path
from typing import Any, Optional
from urllib.request import Request, urlopen

from bounds import __version__
from bounds import config as config_store

try:
    from bounds import downloader, ui
except ModuleNotFoundError as error:
    if error.name in {"questionary", "prompt_toolkit", "rich", "yt_dlp"}:
        sys.stderr.write(
            "Bounds dependencies are missing. From the project folder run: "
            "python -m pip install -e .\n"
        )
        raise SystemExit(1) from None
    raise


_UPDATE_URL = (
    "https://github.com/BipinDev404/Bound/archive/refs/heads/main.zip"
)
_REMOTE_PROJECT_FILE = (
    "https://api.github.com/repos/BipinDev404/Bound/contents/pyproject.toml?ref=main"
)


def _version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", version))


def _start_background_update_check() -> tuple[
    "queue.Queue[tuple[str, str]]",
    Any,
]:
    results: "queue.Queue[tuple[str, str]]" = queue.Queue(maxsize=1)
    update_lock = threading.Lock()

    def check_and_install() -> None:
        try:
            request = Request(
                _REMOTE_PROJECT_FILE,
                headers={
                    "Accept": "application/vnd.github+json",
                    "User-Agent": "Bounds-CLI",
                },
            )
            with urlopen(request, timeout=3) as response:
                file_data = json.loads(response.read(256_000).decode("utf-8"))
            project_file = base64.b64decode(file_data["content"]).decode("utf-8")
            match = re.search(
                r'(?m)^version\s*=\s*"([^"]+)"',
                project_file,
            )
            if not match:
                return
            remote_version = match.group(1)
            if _version_key(remote_version) <= _version_key(__version__):
                return
        except (KeyError, OSError, TypeError, UnicodeDecodeError, ValueError):
            return

        with update_lock:
            pipx = shutil.which("pipx")
            if not pipx:
                results.put(("failed", remote_version))
                return
            try:
                completed = subprocess.run(
                    [pipx, "install", "--force", _UPDATE_URL],
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=300,
                )
            except (OSError, subprocess.TimeoutExpired):
                results.put(("failed", remote_version))
                return
            results.put(
                ("updated" if completed.returncode == 0 else "failed", remote_version)
            )

    threading.Thread(
        target=check_and_install,
        name="bounds-update-check",
        daemon=True,
    ).start()
    return results, update_lock


def _report_background_update(
    results: Optional["queue.Queue[tuple[str, str]]"],
) -> bool:
    if results is None:
        return False
    try:
        status, version = results.get_nowait()
    except queue.Empty:
        return False
    if status == "updated":
        ui.show_warning(
            f"Bounds {version} was installed. Restart Bounds to use the update."
        )
        return True
    ui.show_error(
        f"Bounds {version} is available, but automatic update failed. "
        "Run the update command on the Bounds website."
    )
    return False


def _ffmpeg_install_command() -> tuple[Optional[list[str]], str]:
    system = platform.system()
    if system == "Windows":
        if shutil.which("winget"):
            return (
                ["winget", "install", "--id", "Gyan.FFmpeg", "-e"],
                "winget install --id Gyan.FFmpeg -e",
            )
        return None, "Install ffmpeg from https://ffmpeg.org/download.html"
    elif system == "Darwin":
        if shutil.which("brew"):
            return ["brew", "install", "ffmpeg"], "brew install ffmpeg"
        return None, "Install Homebrew, then run `brew install ffmpeg`"
    else:
        if shutil.which("apt"):
            return ["sudo", "apt", "install", "ffmpeg"], "sudo apt install ffmpeg"
        if shutil.which("dnf"):
            return ["sudo", "dnf", "install", "ffmpeg"], "sudo dnf install ffmpeg"
        if shutil.which("pacman"):
            return ["sudo", "pacman", "-S", "--needed", "ffmpeg"], "sudo pacman -S ffmpeg"
        return None, "Install ffmpeg using your Linux distribution's package manager"


def _offer_ffmpeg_install() -> None:
    if downloader.ffmpeg_path():
        return

    command, instruction = _ffmpeg_install_command()
    ui.show_warning(
        "ffmpeg is needed for audio conversion and merged video. "
        f"Install command: {instruction}"
    )
    if command is None:
        return
    try:
        should_install = ui.confirm_ffmpeg_install()
    except (KeyboardInterrupt, EOFError):
        return
    if not should_install:
        return

    ui.console.print("Installing ffmpeg…")
    try:
        result = subprocess.run(command, check=False)
    except OSError:
        ui.show_error(f"Could not start the installer. Run `{instruction}` manually.")
        return
    if result.returncode:
        ui.show_error(f"ffmpeg installation failed. Run `{instruction}` manually.")
    elif not downloader.ffmpeg_path():
        ui.show_warning("Installation finished. Restart your terminal if ffmpeg is still not detected.")
    else:
        ui.console.print("[green]✓ ffmpeg is ready.[/]")


def _url_for_entry(entry: dict[str, Any]) -> Optional[str]:
    webpage_url = entry.get("webpage_url")
    if webpage_url:
        return str(webpage_url)
    entry_url = entry.get("url")
    if isinstance(entry_url, str) and "://" in entry_url:
        return entry_url
    extractor = str(entry.get("ie_key") or entry.get("extractor_key") or "").lower()
    video_id = entry.get("id") or entry_url
    if video_id and "youtube" in extractor:
        return f"https://www.youtube.com/watch?v={video_id}"
    return str(entry_url) if entry_url else None


def _select_media(
    info: dict[str, Any],
    interactive: bool = True,
) -> Optional[list[dict[str, Any]]]:
    entries = downloader.playlist_entries(info)
    if not entries:
        return [info]
    if not interactive:
        ui.show_warning("This link contains a playlist. Select items in interactive mode.")
        return None
    selected = ui.show_playlist(entries)
    if selected is None:
        return None
    return [entries[index] for index in selected]


def _download_one(
    url: str,
    info: dict[str, Any],
    settings: config_store.Config,
    mode: str,
    quality: str,
    audio_format: Optional[str],
    format_selector: Optional[str] = None,
) -> bool:
    try:
        with ui.ProgressDisplay() as progress:
            result = downloader.download(
                url,
                Path(settings.download_folder),
                mode=mode,
                quality=quality,
                audio_format=audio_format,
                progress_hook=progress.update,
                format_selector=format_selector,
            )
    except downloader.FormatUnavailableError:
        raise
    except downloader.DownloadError as error:
        ui.show_error(str(error))
        return False

    ui.show_success(str(result.saved_path))
    try:
        config_store.add_history(
            {
                "title": result.title,
                "channel": result.channel,
                "mode": result.mode,
                "saved_path": str(result.saved_path),
                "url": url,
                "duration": result.duration,
            }
        )
    except config_store.ConfigError as error:
        ui.show_error(str(error))
    return True


def _interactive_download(
    url: str,
    settings: config_store.Config,
    direct_mode: Optional[str] = None,
) -> bool:
    try:
        with ui.loading(ui.THEME["loading_message"]):
            info = downloader.extract_info(url)
    except downloader.DownloadError as error:
        ui.show_error(str(error))
        return False

    media = _select_media(info, interactive=True)
    if not media:
        return False
    is_playlist = bool(downloader.playlist_entries(info))
    prepared_items: list[tuple[str, dict[str, Any]]] = []
    for entry in media:
        item_url = _url_for_entry(entry)
        if not item_url:
            ui.show_error("Could not read a download link for this playlist item.")
            continue
        try:
            if is_playlist:
                with ui.loading("SEARCHING  Checking available formats…"):
                    item_info = downloader.extract_info(item_url)
            else:
                item_info = info
        except downloader.DownloadError as error:
            ui.show_error(str(error))
            continue
        prepared_items.append((item_url, item_info))
    if not prepared_items:
        return False

    ui.show_video(info if is_playlist else prepared_items[0][1])
    format_choices = downloader.combine_format_choices(
        [item_info for _, item_info in prepared_items]
    )
    if direct_mode is None:
        selected_format = ui.choose_format(
            format_choices,
            settings.default_mode,
            settings.default_quality,
        )
        if selected_format is None:
            return False
        mode = selected_format["mode"]
        quality = selected_format["quality"]
        audio_format = selected_format["audio_format"] or None
        format_selector = selected_format["selector"]
    else:
        mode = direct_mode
        quality = "Best"
        audio_format = "MP3" if mode == "audio" else None
        format_selector = None

    downloaded = False
    unavailable_items: list[tuple[str, dict[str, Any]]] = []
    attempted_formats: set[str] = set()
    if direct_mode is None:
        attempted_formats.add(selected_format["key"])
    for item_url, item_info in prepared_items:
        if is_playlist:
            ui.show_video(item_info)
        try:
            item_downloaded = _download_one(
                item_url,
                item_info,
                settings,
                mode,
                quality,
                audio_format,
                format_selector,
            )
        except downloader.FormatUnavailableError:
            unavailable_items.append((item_url, item_info))
            continue
        downloaded = item_downloaded or downloaded

    while unavailable_items:
        ui.show_error(
            f"{len(unavailable_items)} item(s) failed with the selected format."
        )
        alternate = ui.choose_format(
            format_choices,
            mode,
            quality,
            exclude=sorted(attempted_formats),
            prompt="FORMAT › Choose another format to retry failed item(s)",
        )
        if alternate is None:
            break
        attempted_formats.add(alternate["key"])
        alternate_unavailable: list[tuple[str, dict[str, Any]]] = []
        for item_url, item_info in unavailable_items:
            if is_playlist:
                ui.show_video(item_info)
            try:
                item_downloaded = _download_one(
                    item_url,
                    item_info,
                    settings,
                    alternate["mode"],
                    alternate["quality"],
                    alternate["audio_format"] or None,
                    alternate["selector"],
                )
            except downloader.FormatUnavailableError:
                alternate_unavailable.append((item_url, item_info))
                continue
            downloaded = item_downloaded or downloaded
        unavailable_items = alternate_unavailable
        mode = alternate["mode"]
        quality = alternate["quality"]
        if not unavailable_items:
            break
    if unavailable_items:
        ui.show_error(
            f"{len(unavailable_items)} item(s) still failed. "
            "No more untried formats are available."
        )
    return downloaded


def _download_with_update_pause(
    url: str,
    settings: config_store.Config,
    update_results: Optional["queue.Queue[tuple[str, str]]"],
    update_lock: Optional[Any],
    direct_mode: Optional[str] = None,
) -> Optional[bool]:
    if update_lock is None:
        return _interactive_download(url, settings, direct_mode)
    with update_lock:
        if _report_background_update(update_results):
            return None
        return _interactive_download(url, settings, direct_mode)


def _interactive_loop(
    settings: config_store.Config,
    update_results: Optional["queue.Queue[tuple[str, str]]"] = None,
    update_lock: Optional[Any] = None,
) -> int:
    while True:
        if _report_background_update(update_results):
            return 0
        try:
            link = ui.ask_link()
        except (KeyboardInterrupt, EOFError):
            return 0
        if link is None or link.strip().lower() == "q":
            return 0
        if not link.strip():
            continue
        if _report_background_update(update_results):
            return 0
        try:
            downloaded = _download_with_update_pause(
                link.strip(),
                settings,
                update_results,
                update_lock,
            )
        except (KeyboardInterrupt, EOFError):
            ui.show_error("Cancelled.")
            continue
        if downloaded is None:
            return 0
        if _report_background_update(update_results):
            return 0
        if downloaded:
            try:
                action = ui.choose_next_action()
            except (KeyboardInterrupt, EOFError):
                return 0
            if action != "another":
                return 0


def _run_update() -> int:
    ui.console.print("Updating yt-dlp…")
    try:
        completed = subprocess.run(
            [sys.executable, "-m", "pip", "install", "--upgrade", "yt-dlp"],
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError:
        ui.show_error("Could not start pip to update yt-dlp.")
        return 1
    if completed.returncode:
        ui.show_error("Could not update yt-dlp. Check your Python/pip installation.")
        return 1
    ui.console.print("yt-dlp is up to date.")
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bounds",
        description="A minimal terminal media downloader.",
    )
    parser.add_argument("--version", action="version", version=f"Bounds {__version__}")
    parser.add_argument(
        "arguments",
        nargs="*",
        metavar="LINK",
        help="download a link, or use history, config, or update",
    )
    return parser


def main() -> int:
    args = _parser().parse_args()
    arguments = args.arguments
    if arguments and arguments[0] == "history" and len(arguments) == 1:
        try:
            ui.show_history(config_store.load_history())
        except config_store.ConfigError as error:
            ui.show_error(str(error))
            return 1
        return 0
    if arguments and arguments[0] == "config" and len(arguments) == 1:
        try:
            settings = config_store.load_config()
        except config_store.ConfigError as error:
            ui.show_error(str(error))
            return 1
        ui.set_border_style(settings.border_style)
        ui.show_config(asdict(settings), str(config_store.CONFIG_PATH))
        return 0
    if arguments and arguments[0] == "update" and len(arguments) == 1:
        return _run_update()
    if len(arguments) > 2 or (len(arguments) == 2 and arguments[1].lower() != "mp3"):
        _parser().error('use: bounds "LINK" [mp3]')

    try:
        settings = config_store.load_config()
    except config_store.ConfigError as error:
        ui.show_error(str(error))
        return 1
    ui.set_border_style(settings.border_style)
    if settings.banner:
        ui.show_banner()
    update_results = None
    update_lock = None
    if settings.auto_update:
        update_results, update_lock = _start_background_update_check()
    _offer_ffmpeg_install()
    if _report_background_update(update_results):
        return 0

    if arguments:
        try:
            downloaded = _download_with_update_pause(
                arguments[0],
                settings,
                update_results,
                update_lock,
                direct_mode="audio" if len(arguments) == 2 else "video",
            )
            if _report_background_update(update_results):
                return 0
            if downloaded and ui.choose_next_action() == "another":
                return _interactive_loop(settings, update_results, update_lock)
        except (KeyboardInterrupt, EOFError):
            ui.show_error("Cancelled.")
        return 0

    return _interactive_loop(settings, update_results, update_lock)


if __name__ == "__main__":
    raise SystemExit(main())
