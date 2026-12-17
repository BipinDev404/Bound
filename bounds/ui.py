"""Terminal presentation and monochrome interactive prompts."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator, Optional

import questionary
from prompt_toolkit.styles import Style
from rich import box
from rich.console import Console
from rich.console import Group
from rich.panel import Panel
from rich.padding import Padding
from rich.progress import (
    Progress,
    ProgressColumn,
    TaskID,
    TextColumn,
)
from rich.rule import Rule
from rich.table import Table
from rich.text import Text


# Central design settings: edit these values to customize Bounds' appearance.
THEME: dict[str, Any] = {
    "border_style": "rounded",
    "border_color": "grey70",
    "text_style": "white",
    "muted_style": "grey70",
    "accent_style": "bright_cyan",
    "success_style": "bold green",
    "error_style": "bold red",
    "warning_style": "yellow",
    "banner_art": (
        "████   ███    █   █  █   █  ████   █████\n"
        "█   █ █   █   █   █  ██  █  █   █  █\n"
        "████  █   █   █   █  █ █ █  █   █  ████\n"
        "█   █ █   █   █   █  █  ██  █   █      █\n"
        "████   ███     ███   █   █  ████   █████"
    ),
    "tagline": "Drop the link. Bounds handles the rest.",
    "tagline_style": "bold white",
    "banner_style": "bold bright_cyan",
    "banner_width": 76,
    "banner_kicker": "BOUNDS  /  MEDIA DOWNLOADER",
    "banner_divider": "grey50",
    "banner_features": "VIDEO    AUDIO    IMAGES    PLAYLISTS",
    "banner_hint": "PASTE A LINK TO BEGIN  ·  Q TO QUIT",
    "developer_name": "Bipin Yadav",
    "github_handle": "Bipindev404",
    "bar_complete": "bright_cyan",
    "bar_incomplete": "grey30",
    "bar_complete_char": "━",
    "bar_incomplete_char": "━",
    "bar_width": 22,
    "spacing": 1,
    "left_margin": 4,
    "panel_vertical_padding": 0,
    "panel_horizontal_padding": 2,
    "prompt": "Link › ",
    "loading_spinner": "dots",
    "loading_style": "grey70",
    "loading_message": "SEARCHING  Looking up media details…",
    "success_panel_width": 72,
    "success_title": "✓  DOWNLOAD COMPLETE",
    "percent_style": "white",
    "progress_info_style": "grey70",
    "progress_size_label": "SIZE",
    "progress_speed_label": "SPEED",
    "progress_eta_label": "LEFT",
    "media_panel_width": 82,
    "media_panel_title": "MEDIA DETAILS",
    "media_label_width": 10,
    "format_prompt": "FORMAT › Choose video quality or audio format",
    "ffmpeg_install_prompt": "Install ffmpeg now? Press Enter for Yes.",
    "next_action_prompt": "DOWNLOAD COMPLETE  What would you like to do?",
    "border_boxes": {
        "rounded": box.ROUNDED,
        "square": box.SQUARE,
        "double": box.DOUBLE,
        "ascii": box.ASCII,
    },
    "menu_style": [
        ("qmark", "fg:#ffffff"),
        ("question", "fg:#ffffff"),
        ("answer", "fg:#00d7ff"),
        ("pointer", "fg:#00d7ff"),
        ("highlighted", "fg:#00d7ff"),
        ("selected", "fg:#00d7ff"),
        ("instruction", "fg:#999999"),
        ("text", "fg:#ffffff"),
        ("disabled", "fg:#777777"),
    ],
}

console = Console()
_question_style = Style.from_dict(dict(THEME["menu_style"]))


def set_border_style(style: str) -> None:
    """Select one of the supported monochrome panel border styles."""
    if style not in THEME["border_boxes"]:
        raise ValueError(f"Unsupported border style: {style}")
    THEME["border_style"] = style


def _panel_box() -> Any:
    return THEME["border_boxes"][THEME["border_style"]]


def _print_left(renderable: Any) -> None:
    console.print(Padding(renderable, (0, 0, 0, THEME["left_margin"])))


def _panel_width(max_width: int) -> int:
    return max(12, min(max_width, console.width - THEME["left_margin"]))


def show_banner() -> None:
    wordmark = Text(
        str(THEME["banner_art"]),
        style=THEME["banner_style"],
        no_wrap=True,
    )
    tagline = Text(str(THEME["tagline"]), style=THEME["tagline_style"])
    features = Text(str(THEME["banner_features"]), style=THEME["accent_style"])
    hint = Text(str(THEME["banner_hint"]), style=THEME["muted_style"])
    credits = Text("MADE BY  ", style=THEME["muted_style"])
    credits.append(str(THEME["developer_name"]), style=THEME["text_style"])
    credits.append("   ·   ", style=THEME["muted_style"])
    credits.append(
        str(THEME["github_handle"]),
        style=f"{THEME['accent_style']} underline link https://github.com/{THEME['github_handle']}",
    )
    content = Group(
        wordmark,
        tagline,
        features,
        Rule(style=THEME["banner_divider"]),
        hint,
        credits,
    )
    _print_left(
        Panel(
            content,
            box=_panel_box(),
            border_style=THEME["border_color"],
            padding=(THEME["spacing"], THEME["panel_horizontal_padding"]),
            width=_panel_width(THEME["banner_width"]),
            title=Text(str(THEME["banner_kicker"]), style=THEME["accent_style"]),
            title_align="left",
            expand=False,
        )
    )


def show_video(info: dict[str, Any]) -> None:
    duration = info.get("duration")
    if isinstance(duration, (int, float)):
        total_seconds = int(duration)
        hours, remainder = divmod(total_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        duration_text = (
            f"{hours}:{minutes:02d}:{seconds:02d}"
            if hours
            else f"{minutes}:{seconds:02d}"
        )
    else:
        duration_text = "Unknown"
    metadata = Table.grid(padding=(0, 2), expand=True)
    metadata.add_column(
        style=THEME["muted_style"],
        width=THEME["media_label_width"],
    )
    metadata.add_column(style=THEME["text_style"], ratio=1)
    metadata.add_row(
        "CHANNEL",
        str(info.get("channel") or info.get("uploader") or "Unknown"),
    )
    metadata.add_row("DURATION", duration_text)
    detail_rows: list[Any] = [
        Text(str(info.get("title") or "Untitled"), style=THEME["text_style"])
    ]
    preview = _preview_link(info)
    if preview is not None:
        detail_rows.append(preview)
    detail_rows.extend((Rule(style=THEME["banner_divider"]), metadata))
    details = Group(*detail_rows)
    _print_left(
        Panel(
            details,
            box=_panel_box(),
            border_style=THEME["border_color"],
            padding=(THEME["spacing"], THEME["panel_horizontal_padding"]),
            title=THEME["media_panel_title"],
            title_align="left",
            width=_panel_width(THEME["media_panel_width"]),
            expand=False,
        )
    )


def _preview_link(info: dict[str, Any]) -> Optional[Text]:
    preview = Text()
    thumbnail = info.get("thumbnail")
    if isinstance(thumbnail, str) and thumbnail.startswith(("https://", "http://")):
        preview.append(
            "OPEN PREVIEW ↗",
            style=f"{THEME['accent_style']} underline link {thumbnail}",
        )
        return preview
    return None


def show_playlist(entries: list[dict[str, Any]]) -> Optional[list[int]]:
    choices = [
        questionary.Choice(
            f"{index + 1}. {entry.get('title') or entry.get('id') or 'Untitled'}",
            value=index,
        )
        for index, entry in enumerate(entries)
    ]
    choices.insert(0, questionary.Choice("Download all", value=-1))
    selected = questionary.checkbox(
        " " * THEME["left_margin"]
        + "Playlist › Select items (space to toggle, enter to confirm)",
        choices=choices,
        style=_question_style,
        instruction="(↑/↓ move, space select, enter confirm)",
    ).ask()
    if selected is None:
        return None
    if -1 in selected:
        return list(range(len(entries)))
    return selected


def choose_format(
    formats: list[dict[str, str]],
    default_mode: str,
    default_quality: str,
    exclude: Optional[list[str]] = None,
    prompt: Optional[str] = None,
) -> Optional[dict[str, str]]:
    excluded = set(exclude or [])
    available = [item for item in formats if item["key"] not in excluded]
    if not available:
        return None
    if len(available) == 1:
        return available[0]
    preferred = (
        f"video:{default_quality}"
        if default_mode == "video"
        else "audio:MP3"
    )
    default = next(
        (item["key"] for item in available if item["key"].startswith(preferred)),
        available[0]["key"],
    )
    selected = questionary.select(
        " " * THEME["left_margin"] + (prompt or THEME["format_prompt"]),
        choices=[
            questionary.Choice(item["label"], value=item["key"])
            for item in available
        ],
        default=default,
        style=_question_style,
    ).ask()
    if selected is None:
        return None
    return next(item for item in available if item["key"] == selected)


def confirm_ffmpeg_install() -> Optional[bool]:
    return questionary.confirm(
        " " * THEME["left_margin"] + THEME["ffmpeg_install_prompt"],
        default=True,
        style=_question_style,
    ).ask()


def choose_next_action() -> Optional[str]:
    return questionary.select(
        " " * THEME["left_margin"] + THEME["next_action_prompt"],
        choices=[
            questionary.Choice("Download another", value="another"),
            questionary.Choice("Exit", value="exit"),
        ],
        default="another",
        style=_question_style,
    ).ask()


class ThemedBarColumn(ProgressColumn):
    """Draw a progress bar with the characters and grayscale in THEME."""

    def render(self, task: Any) -> Text:
        width = int(THEME["bar_width"])
        ratio = task.percentage / 100 if task.total else 0
        complete_width = min(width, max(0, int(width * ratio)))
        bar = Text()
        bar.append(
            str(THEME["bar_complete_char"]) * complete_width,
            style=THEME["bar_complete"],
        )
        bar.append(
            str(THEME["bar_incomplete_char"]) * (width - complete_width),
            style=THEME["bar_incomplete"],
        )
        return bar


class ProgressDisplay:
    """Adapts yt-dlp progress-hook data to a compact Rich progress row."""

    def __init__(self) -> None:
        self._progress = Progress(
            TextColumn(
                " " * THEME["left_margin"]
                + f"[{THEME['percent_style']}]{{task.percentage:>3.0f}}%[/]"
            ),
            ThemedBarColumn(),
            TextColumn(
                f"[{THEME['progress_info_style']}]"
                f"{THEME['progress_size_label']} {{task.fields[size]}}[/]"
            ),
            TextColumn(
                f"[{THEME['progress_info_style']}]"
                f"{THEME['progress_speed_label']} {{task.fields[speed]}}[/]"
            ),
            TextColumn(
                f"[{THEME['progress_info_style']}]"
                f"{THEME['progress_eta_label']} {{task.fields[eta]}}[/]"
            ),
            console=console,
            transient=True,
        )
        self._task: Optional[TaskID] = None

    def __enter__(self) -> "ProgressDisplay":
        self._progress.start()
        self._task = self._progress.add_task(
            "download",
            total=100,
            size="—",
            speed="—",
            eta="—",
        )
        return self

    def update(self, info: dict[str, Any]) -> None:
        if self._task is None:
            return
        downloaded = info.get("downloaded_bytes") or 0
        total = info.get("total_bytes") or info.get("total_bytes_estimate")
        percentage = downloaded / total * 100 if total else 0
        speed = info.get("speed")
        eta = info.get("eta")
        self._progress.update(
            self._task,
            completed=percentage,
            total=100,
            size=f"{self._format_bytes(downloaded)} / {self._format_bytes(total)}"
            if total
            else self._format_bytes(downloaded),
            speed=f"{self._format_bytes(speed)}/s" if speed else "—",
            eta=self._format_time(eta) if eta is not None else "—",
        )

    @staticmethod
    def _format_bytes(value: Any) -> str:
        if not isinstance(value, (int, float)):
            return "—"
        size = float(value)
        for unit in ("B", "KB", "MB", "GB", "TB"):
            if size < 1000 or unit == "TB":
                return f"{size:.1f} {unit}"
            size /= 1000
        return "—"

    @staticmethod
    def _format_time(seconds: Any) -> str:
        if not isinstance(seconds, (int, float)):
            return "—"
        minutes, seconds_left = divmod(max(0, int(seconds)), 60)
        hours, minutes = divmod(minutes, 60)
        return (
            f"{hours:d}:{minutes:02d}:{seconds_left:02d}"
            if hours
            else f"{minutes:d}:{seconds_left:02d}"
        )

    def __exit__(self, *_: object) -> None:
        self._progress.stop()


def show_error(message: str) -> None:
    line = Text("×  ", style=THEME["error_style"])
    line.append(message, style=THEME["muted_style"])
    _print_left(line)


@contextmanager
def loading(message: str) -> Iterator[None]:
    """Show a subdued animated status while metadata is being fetched."""
    if console.is_terminal:
        console.print(" " * THEME["left_margin"], end="")
    with console.status(
        Text(message, style=THEME["loading_style"]),
        spinner=THEME["loading_spinner"],
        spinner_style=THEME["text_style"],
    ):
        yield


def show_success(path: str) -> None:
    content = Group(
        Text(str(THEME["success_title"]), style=THEME["success_style"]),
        Text(f"Saved to  {path}", style=THEME["muted_style"]),
    )
    _print_left(
        Panel(
            content,
            box=_panel_box(),
            border_style=THEME["border_color"],
            padding=(THEME["spacing"], THEME["panel_horizontal_padding"]),
            width=_panel_width(THEME["success_panel_width"]),
            expand=False,
        )
    )


def show_warning(message: str) -> None:
    _print_left(
        Panel(
            Text(message),
            title=Text("NOTICE", style=THEME["warning_style"]),
            box=_panel_box(),
            border_style=THEME["border_color"],
            padding=(THEME["panel_vertical_padding"], THEME["panel_horizontal_padding"]),
            expand=False,
        )
    )


def show_config(config: dict[str, Any], config_path: str) -> None:
    table = Table(
        box=_panel_box(),
        border_style=THEME["border_color"],
        header_style=THEME["muted_style"],
        show_header=False,
        pad_edge=False,
    )
    table.add_column("Setting", style=THEME["muted_style"])
    table.add_column("Value", style=THEME["text_style"])
    for key, value in config.items():
        table.add_row(key.replace("_", " ").title(), str(value))
    table.add_row("Config file", config_path)
    _print_left(table)


def show_history(entries: list[dict[str, Any]]) -> None:
    if not entries:
        _print_left(Text("No downloads yet.", style=THEME["muted_style"]))
        return
    table = Table(
        box=_panel_box(),
        border_style=THEME["border_color"],
        header_style=THEME["muted_style"],
    )
    table.add_column("Title", style=THEME["text_style"], overflow="fold")
    table.add_column("Type", style=THEME["muted_style"])
    table.add_column("Saved to", style=THEME["muted_style"], overflow="fold")
    for entry in entries[:10]:
        table.add_row(
            str(entry.get("title", "Untitled")),
            str(entry.get("mode", "")),
            str(entry.get("saved_path", "")),
        )
    _print_left(table)


def ask_link() -> Optional[str]:
    return questionary.text(
        " " * THEME["left_margin"] + THEME["prompt"].rstrip(),
        qmark="",
        style=_question_style,
    ).ask()
