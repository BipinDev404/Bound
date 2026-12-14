"""Bounds command-line entry point and interactive workflow."""

from __future__ import annotations

import argparse
import platform
import shutil
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any, Optional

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

    if unavailable_items:
        if direct_mode is not None:
            ui.show_error(
                f"{len(unavailable_items)} playlist item(s) did not support the requested format."
            )
            return downloaded
        ui.show_warning(
            f"{len(unavailable_items)} item(s) did not support the selected format. "
            "Choose another format to retry them."
        )
        alternate = ui.choose_format(
            format_choices,
            mode,
            quality,
            exclude=selected_format["key"],
            prompt="FORMAT › Choose another format for unavailable items",
        )
        if alternate is None:
            return downloaded
        alternate_mode = alternate["mode"]
        alternate_quality = alternate["quality"]
        alternate_audio = alternate["audio_format"] or None
        for item_url, item_info in unavailable_items:
            ui.show_video(item_info)
            try:
                item_downloaded = _download_one(
                    item_url,
                    item_info,
                    settings,
                    alternate_mode,
                    alternate_quality,
                    alternate_audio,
                    alternate["selector"],
                )
            except downloader.FormatUnavailableError:
                ui.show_error(
                    "This item is also unavailable in the alternate format."
                )
                continue
            downloaded = item_downloaded or downloaded
    return downloaded


def _interactive_loop(settings: config_store.Config) -> int:
    while True:
        try:
            link = ui.ask_link()
        except (KeyboardInterrupt, EOFError):
            return 0
        if link is None or link.strip().lower() == "q":
            return 0
        if not link.strip():
            continue
        try:
            downloaded = _interactive_download(link.strip(), settings)
        except (KeyboardInterrupt, EOFError):
            ui.show_error("Cancelled.")
            continue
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
    _offer_ffmpeg_install()

    if arguments:
        try:
            downloaded = _interactive_download(
                arguments[0],
                settings,
                direct_mode="audio" if len(arguments) == 2 else "video",
            )
            if downloaded and ui.choose_next_action() == "another":
                return _interactive_loop(settings)
        except (KeyboardInterrupt, EOFError):
            ui.show_error("Cancelled.")
        return 0

    return _interactive_loop(settings)


if __name__ == "__main__":
    raise SystemExit(main())
