# Bounds

Bounds is a minimal terminal app with focused color accents for downloading video and audio
from YouTube and other sites supported by [yt-dlp](https://github.com/yt-dlp/yt-dlp).
It uses Rich for its terminal display and ffmpeg for media conversion and
merging separate video/audio streams.

Created by Bipin Yadav · GitHub: [Bipindev404](https://github.com/Bipindev404)

> **Screenshot placeholder:** add a terminal capture of Bounds here.

## Install

Install ffmpeg first (required for MP3 conversion and merged video):

```text
# Windows
winget install ffmpeg

# macOS
brew install ffmpeg

# Debian/Ubuntu
sudo apt install ffmpeg
```

Install Bounds from the repository with pipx:

```bash
pipx install git+https://github.com/Bipindev404/Bounds.git
```

Or clone the project and install it locally:

```bash
git clone https://github.com/Bipindev404/Bounds.git
cd Bounds
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
bounds
```

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1` instead of
`source .venv/bin/activate`. Use the same virtual environment in PyCharm; this
avoids system-Python installation restrictions and missing-package errors.

## Usage

```bash
bounds                       # interactive mode; q quits
bounds "https://example.com/video"
bounds "https://example.com/video" mp3
bounds history               # most recent downloads
bounds config                # current settings and config path
bounds update                # update yt-dlp
```

Interactive mode offers video qualities (360p through Best), MP3/M4A audio,
and playlist item selection. Files are saved to `~/Downloads` by default.
Settings and download history live in `~/.bounds/config.json` and
`~/.bounds/history.json`.

Configuration values can be edited in `~/.bounds/config.json`:

```json
{
  "download_folder": "~/Downloads",
  "default_mode": "video",
  "default_quality": "Best",
  "border_style": "rounded",
  "banner": true
}
```

Supported `border_style` values are `rounded`, `square`, `double`, and `ascii`.
Change `THEME` in `bounds/ui.py` to customize the banner, spacing, border,
progress bar, and monochrome prompt styling.

For personal use. Only download content you own or have permission to download.
