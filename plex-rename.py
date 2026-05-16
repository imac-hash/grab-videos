#!/usr/bin/env python3
"""plex-rename.py — move a yt-dlp download triple (mp4 + .info.json + .jpg) into
Plex-friendly per-uploader/date layout.

Usage:
    plex-rename.py PATH_TO_INFO_JSON --base BASE_DIR [--dry-run]

Reads the .info.json metadata, computes a clean folder + filename per the
naming rules, then moves every sibling file sharing the source basename.
"""
import argparse
import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path

SMART_QUOTE_MAP = str.maketrans({
    "‘": "'", "’": "'",
    "“": '"', "”": '"',
    "–": "-", "—": "-",
    "…": "",
})

PATH_BAD = re.compile(r"[/\\:]+")
ALL_URL = re.compile(r"https?://\S+", re.IGNORECASE)
HASHTAG = re.compile(r"#(\w+)")
MULTISPACE = re.compile(r"\s+")
TRAILING_DOTS = re.compile(r"\.{2,}$")


def is_emoji(ch: str) -> bool:
    cp = ord(ch)
    if 0x1F000 <= cp <= 0x1FFFF:
        return True
    if 0x2300 <= cp <= 0x23FF:
        return True
    if 0x2600 <= cp <= 0x27BF:
        return True
    if 0x2B00 <= cp <= 0x2BFF:
        return True
    if cp in (0x200D, 0xFE0F):
        return True
    if 0x1F1E6 <= cp <= 0x1F1FF:
        return True
    if 0xE0020 <= cp <= 0xE007F:
        return True
    return False


def strip_emoji(s: str) -> str:
    return "".join(ch for ch in s if not is_emoji(ch))


def sanitize_component(s: str) -> str:
    if not s:
        return ""
    s = unicodedata.normalize("NFC", s)
    s = strip_emoji(s)
    s = s.translate(SMART_QUOTE_MAP)
    s = s.replace("|", " - ")
    s = PATH_BAD.sub("-", s)
    s = MULTISPACE.sub(" ", s).strip(" .-")
    return s


def clean_title(title: str, description: str, uploader: str) -> str:
    src = title or ""
    if src.endswith("...") and description:
        src = description

    if uploader:
        pat = re.compile(
            r"^\s*" + re.escape(uploader) + r"\s*[-–—]\s*",
            re.IGNORECASE,
        )
        src = pat.sub("", src, count=1)

    src = ALL_URL.sub("", src)
    src = HASHTAG.sub(r"\1", src)
    src = sanitize_component(src)
    src = TRAILING_DOTS.sub("", src).strip(" .-")

    MAX = 150
    if len(src) > MAX:
        src = src[:MAX]
        idx = src.rfind(" ")
        if idx > 80:
            src = src[:idx]
        src = src.rstrip(" .-")
    return src


def format_date(yyyymmdd: str) -> str:
    if not yyyymmdd or len(yyyymmdd) != 8 or not yyyymmdd.isdigit():
        return ""
    return f"{yyyymmdd[0:4]}-{yyyymmdd[4:6]}-{yyyymmdd[6:8]}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("info_json", type=Path)
    ap.add_argument("--base", type=Path, required=True)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    info_path: Path = args.info_json.resolve()
    base: Path = args.base.resolve()

    if not info_path.is_file():
        print(f"ERROR: not a file: {info_path}", file=sys.stderr)
        return 2
    if not info_path.name.endswith(".info.json"):
        print(f"ERROR: not an info.json: {info_path}", file=sys.stderr)
        return 2

    try:
        meta = json.loads(info_path.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"ERROR: cannot parse {info_path}: {e}", file=sys.stderr)
        return 2

    uploader = (meta.get("uploader") or "").strip()
    uploader_id = (meta.get("uploader_id") or "").strip()
    title = (meta.get("title") or "").strip()
    description = (meta.get("description") or "").strip()
    upload_date = (meta.get("upload_date") or "").strip()
    extractor = (meta.get("extractor") or "unknown").strip().lower()
    video_id = (meta.get("id") or "").strip()

    folder = (
        sanitize_component(uploader)
        or sanitize_component(uploader_id)
        or extractor
        or "unknown"
    )
    date = format_date(upload_date)
    body = clean_title(title, description, uploader)

    if date and body:
        new_stem = f"{date} - {body}"
    elif date:
        new_stem = date
    elif body:
        new_stem = body
    else:
        new_stem = video_id or info_path.stem

    target_dir = base / folder
    src_dir = info_path.parent
    src_stem = info_path.name[: -len(".info.json")]

    siblings = sorted(
        p for p in src_dir.iterdir()
        if p.is_file() and p.name.startswith(src_stem + ".")
    )
    if not siblings:
        print(f"WARN: no siblings found for stem '{src_stem}'", file=sys.stderr)
        return 1

    moves = []
    for src in siblings:
        ext = src.name[len(src_stem):]
        dst = target_dir / f"{new_stem}{ext}"
        moves.append((src, dst))

    if args.dry_run:
        print(f"DRY: mkdir {target_dir}")
        for src, dst in moves:
            try:
                rel = dst.relative_to(base)
            except ValueError:
                rel = dst
            print(f"DRY: {src.name}  ->  {rel}")
        return 0

    if all(src == dst for src, dst in moves):
        print(f"NOOP: already in place: {target_dir / new_stem}")
        return 0

    target_dir.mkdir(parents=True, exist_ok=True)

    moved = 0
    skipped = 0
    for src, dst in moves:
        if src == dst:
            continue
        if dst.exists():
            print(f"SKIP: target exists: {dst}", file=sys.stderr)
            skipped += 1
            continue
        shutil.move(str(src), str(dst))
        try:
            rel = dst.relative_to(base)
        except ValueError:
            rel = dst
        print(f"mv: {src.name}  ->  {rel}")
        moved += 1

    if moved == 0 and skipped > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
