#!/usr/bin/env python3
"""import-orphans.py — clean up orphan mp4 files dropped into plex_temp/

For each orphan mp4 at the top level of $BASE:
  1. Parse filename heuristically into uploader / title / id.
  2. If `id` matches an entry in .archive.txt → move to _duplicates/ for review.
  3. If parsed → folder = clean(uploader), filename = "{YYYY-MM-DD} - {clean title}.mp4"
     (date = file mtime, since older orphans have no upload_date sidecar).
  4. If unparseable → folder = "Manual Imports", filename = "{YYYY-MM-DD} - {stem}.mp4".
  5. Append new ids to .archive.txt as `twitter <id>`.

No transcoding, no remux — sampled orphans were already h264 + faststart.

Usage: import-orphans.py --base ~/Movies/plex_temp [--dry-run]
"""
import argparse
import datetime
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
    "：": ":",  # fullwidth colon (from --restrict-filenames URL mangling)
    "⧸": "/",  # division slash (same source)
})

PATH_BAD = re.compile(r"[/\\:]+")
ALL_URL = re.compile(r"https?[:：]?[/⧸]+\S+", re.IGNORECASE)
HASHTAG = re.compile(r"#(\w+)")
MULTISPACE = re.compile(r"\s+")
TRAILING_DOTS = re.compile(r"\.{2,}$")

YTDLP_RE = re.compile(
    r"^(?P<uploader>.+?)\s+-\s+(?P<title>.+?)(?:\s+\[(?P<id>[A-Za-z0-9_-]{8,})\])?$"
)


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


def sanitize(s: str) -> str:
    if not s:
        return ""
    s = unicodedata.normalize("NFKD", s)
    s = unicodedata.normalize("NFC", s)
    s = strip_emoji(s)
    s = s.translate(SMART_QUOTE_MAP)
    s = s.replace("|", " - ")
    s = PATH_BAD.sub("-", s)
    s = MULTISPACE.sub(" ", s).strip(" .-")
    return s


def clean_title(title: str, uploader: str) -> str:
    src = title or ""
    if uploader:
        pat = re.compile(
            r"^\s*" + re.escape(uploader) + r"\s*[-–—]\s*",
            re.IGNORECASE,
        )
        src = pat.sub("", src, count=1)
    src = ALL_URL.sub("", src)
    src = HASHTAG.sub(r"\1", src)
    src = sanitize(src)
    src = TRAILING_DOTS.sub("", src).strip(" .-")
    MAX = 150
    if len(src) > MAX:
        src = src[:MAX]
        idx = src.rfind(" ")
        if idx > 80:
            src = src[:idx]
        src = src.rstrip(" .-")
    return src


def mtime_yyyymmdd(p: Path) -> str:
    ts = p.stat().st_mtime
    return datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d")


def load_archive_ids(archive: Path) -> set:
    ids = set()
    if archive.is_file():
        for line in archive.read_text().splitlines():
            parts = line.split()
            if len(parts) == 2:
                ids.add(parts[1])
    return ids


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", type=Path, required=True)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    base = args.base.resolve()
    archive = base / ".archive.txt"
    dup_dir = base / "_duplicates"

    archive_ids = load_archive_ids(archive)
    new_archive_lines = []

    orphans = sorted(
        p for p in base.iterdir()
        if p.is_file() and p.suffix.lower() in (".mp4", ".mov", ".mkv")
    )
    if not orphans:
        print("No orphan media at top level. Done.")
        return 0

    moved = 0
    duplicated = 0
    manual = 0

    for src in orphans:
        stem = src.stem
        m = YTDLP_RE.match(stem)

        if m and m.group("id") and m.group("id") in archive_ids:
            target = dup_dir / src.name
            kind = "DUP "
            duplicated += 1
        elif m:
            uploader_raw = m.group("uploader").strip()
            title_raw = m.group("title").strip()
            vid_id = m.group("id")
            folder = sanitize(uploader_raw) or "Manual Imports"
            date = mtime_yyyymmdd(src)
            body = clean_title(title_raw, uploader_raw)
            if body:
                new_stem = f"{date} - {body}"
            else:
                new_stem = date
            target = base / folder / f"{new_stem}{src.suffix}"
            kind = "MV  "
            moved += 1
            if vid_id and vid_id not in archive_ids:
                new_archive_lines.append(f"twitter {vid_id}")
                archive_ids.add(vid_id)
        else:
            folder = "Manual Imports"
            date = mtime_yyyymmdd(src)
            body = sanitize(stem)
            new_stem = f"{date} - {body}" if body else date
            target = base / folder / f"{new_stem}{src.suffix}"
            kind = "MAN "
            manual += 1

        if target.exists() and target != src:
            i = 2
            while True:
                cand = target.with_name(f"{target.stem} ({i}){target.suffix}")
                if not cand.exists():
                    target = cand
                    break
                i += 1

        rel_src = src.relative_to(base)
        try:
            rel_dst = target.relative_to(base)
        except ValueError:
            rel_dst = target
        print(f"{kind} {rel_src}  ->  {rel_dst}")

        if args.dry_run:
            continue

        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(target))

    print()
    print(f"==> moved={moved}  duplicates={duplicated}  manual={manual}")

    if new_archive_lines and not args.dry_run:
        existing = archive.read_text().splitlines() if archive.is_file() else []
        merged = sorted(set(existing) | set(new_archive_lines))
        archive.write_text("\n".join(merged) + "\n")
        print(f"==> archive now {len(merged)} entries (+{len(new_archive_lines)})")

    return 0


if __name__ == "__main__":
    sys.exit(main())
