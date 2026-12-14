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

ffmpeg is a separate system tool and must be installed once using the command
for your operating system; pipx cannot install system packages.
If Bounds does not find ffmpeg when it starts, it offers to run the detected
package-manager install command. Press Enter to accept or choose No to skip.

Install Bounds directly from GitHub with pipx. This installs the Python
dependencies automatically and makes the `bounds` command available:

```bash
pipx install "https://github.com/BipinDev404/Bound/archive/refs/heads/main.zip"
```

This ZIP install does not require Git to be installed.

After the `bound_cli` package is published to PyPI, users can instead run:

```bash
pipx install bound_cli
```

The PyPI name `bounds` is already used by another project, so Bounds will use
the distribution name `bound_cli`. The app command remains `bounds`.

Or clone the project and install it locally:

```bash
git clone https://github.com/BipinDev404/Bound.git
cd Bound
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

Interactive mode detects formats reported for each link, including available
video resolutions, audio formats, and image-only links. A single available
format downloads automatically; playlist format choices are reused for all
selected items. Files are saved to `~/Downloads` by default.
Settings and download history live in `~/.bounds/config.json` and
`~/.bounds/history.json`.

Configuration values can be edited in `~/.bounds/config.json`:

```json
{
  "download_folder": "~/Downloads",
  "default_mode": "video",
  "default_quality": "Best",
  "border_style": "rounded",
  "banner": true,
  "auto_update": true
}
```

Supported `border_style` values are `rounded`, `square`, `double`, and `ascii`.
Change `THEME` in `bounds/ui.py` to customize the banner, spacing, border,
progress bar, and color styling.
Bounds checks GitHub for a newer version in the background when it starts.
Automatic updates are enabled by default and can be disabled with
`"auto_update": false` in this file. If an update is installed, restart Bounds
to use it.

For personal use. Only download content you own or have permission to download.

## Website

The static install guide is in `docs/`. To publish it with GitHub Pages, open
the repository's **Settings → Pages**, choose **Deploy from a branch**, select
`main` and the `/docs` folder, then save. The site will be available at
`https://bipindev404.github.io/Bound/`.
