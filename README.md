# grab-videos

Download videos from X/Twitter (and other sites) into a clean, Plex-friendly folder layout using yt-dlp + Safari cookies.

## Install

```bash
git clone https://github.com/YOUR_USERNAME/grab-videos.git
cd grab-videos
bash install.sh
source ~/.zshrc
```

> **Requires macOS** — uses Safari for cookie-based auth.  
> Safari needs **Full Disk Access** in System Settings → Privacy & Security.

## Usage

```bash
grab-edit      # open urls.txt — add one URL per line
grab           # download everything in urls.txt
grab-orphans   # rename/organize any mp4s you dropped in manually
grab-folder    # open the output folder in Finder
```

## Output layout

```
~/Movies/plex_temp/
├── Uploader Name/
│   └── 2026-05-16 - Clean video title.mp4
├── Another Creator/
│   └── 2026-05-14 - Another video.mp4
└── .archive.txt   ← tracks downloaded IDs, prevents re-downloading
```

Add `~/Movies/plex_temp` as a **Home Videos** library in Plex.

## What's included

| File | Role |
|---|---|
| `grab-videos.sh` | Main download script |
| `plex-rename.py` | Post-download rename hook (reads .info.json) |
| `import-orphans.py` | Renames mp4s you dropped in manually |
| `install.sh` | Installer |

## Dependencies

Installed automatically by `install.sh`:
- [Homebrew](https://brew.sh)
- `yt-dlp`
- `ffmpeg`
