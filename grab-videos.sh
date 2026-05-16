#!/usr/bin/env bash
# grab-videos.sh — download videos from a URL list using yt-dlp + Safari cookies.
# Usage: ./grab-videos.sh [urls-file]
# Default urls file: ~/Movies/plex_temp/urls.txt

set -u

OUT_DIR="${HOME}/Movies/plex_temp"
URLS_FILE="${1:-${OUT_DIR}/urls.txt}"
LOG_FILE="${OUT_DIR}/grab.log"

mkdir -p "${OUT_DIR}"

if [[ ! -f "${URLS_FILE}" ]]; then
  echo "ERROR: URL list not found: ${URLS_FILE}" >&2
  echo "Create it with one URL per line, then re-run." >&2
  exit 1
fi

if ! command -v yt-dlp >/dev/null 2>&1; then
  echo "ERROR: yt-dlp not installed. Install with: brew install yt-dlp" >&2
  exit 1
fi
if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "ERROR: ffmpeg not installed. Install with: brew install ffmpeg" >&2
  exit 1
fi

# Read URLs, strip blank lines + comments
URLS=()
while IFS= read -r line; do
  line="${line%%#*}"
  line="${line#"${line%%[![:space:]]*}"}"
  line="${line%"${line##*[![:space:]]}"}"
  [[ -n "${line}" ]] && URLS+=("${line}")
done < "${URLS_FILE}"

if [[ ${#URLS[@]} -eq 0 ]]; then
  echo "No URLs to process in ${URLS_FILE}" >&2
  exit 0
fi

echo "==> Downloading ${#URLS[@]} URL(s) to ${OUT_DIR}"
echo "==> Log: ${LOG_FILE}"
{
  echo ""
  echo "==> Run started $(date)"
} >> "${LOG_FILE}"

OK=0
FAIL=0
FAILED_URLS=()

for url in "${URLS[@]}"; do
  echo "" | tee -a "${LOG_FILE}"
  echo "--- $(date '+%H:%M:%S')  ${url}" | tee -a "${LOG_FILE}"

  if yt-dlp \
      --cookies-from-browser safari \
      --no-mtime \
      --format "bv*+ba/b" \
      --merge-output-format mp4 \
      --embed-metadata \
      --embed-thumbnail \
      --convert-thumbnails jpg \
      --write-info-json \
      --download-archive "${OUT_DIR}/.archive.txt" \
      --no-overwrites \
      --continue \
      --retries 5 \
      --fragment-retries 10 \
      --concurrent-fragments 4 \
      --exec "after_move:${HOME}/.local/bin/plex-rename.py %(infojson_filename)q --base ${OUT_DIR}" \
      --output "${OUT_DIR}/%(uploader,uploader_id,channel,extractor)s/%(upload_date>%Y-%m-%d)s - %(title).180B [%(id)s].%(ext)s" \
      "${url}" 2>&1 | tee -a "${LOG_FILE}"; then
    OK=$((OK + 1))
  else
    FAIL=$((FAIL + 1))
    FAILED_URLS+=("${url}")
  fi
done

echo "" | tee -a "${LOG_FILE}"
echo "==> Cleanup: removing .part / .ytdl / .temp fragments" | tee -a "${LOG_FILE}"
find "${OUT_DIR}" -maxdepth 2 -type f \( \
    -name "*.part" -o \
    -name "*.ytdl" -o \
    -name "*.temp" -o \
    -name "*.part-Frag*" \
  \) -print -delete | tee -a "${LOG_FILE}"

# Drop .info.json files whose matching media file no longer exists
while IFS= read -r -d '' info; do
  base="${info%.info.json}"
  shopt -s nullglob
  matches=( "${base}".* )
  shopt -u nullglob
  media_count=0
  for m in "${matches[@]}"; do
    [[ "${m}" == *.info.json ]] && continue
    media_count=$((media_count + 1))
  done
  if [[ ${media_count} -eq 0 ]]; then
    echo "  rm orphan ${info}" | tee -a "${LOG_FILE}"
    rm -f "${info}"
  fi
done < <(find "${OUT_DIR}" -maxdepth 2 -type f -name "*.info.json" -print0)

echo "" | tee -a "${LOG_FILE}"
echo "==> Done $(date)" | tee -a "${LOG_FILE}"
echo "    OK:     ${OK}" | tee -a "${LOG_FILE}"
echo "    FAILED: ${FAIL}" | tee -a "${LOG_FILE}"
if [[ ${FAIL} -gt 0 ]]; then
  echo "    Failed URLs:" | tee -a "${LOG_FILE}"
  for u in "${FAILED_URLS[@]}"; do
    echo "      - ${u}" | tee -a "${LOG_FILE}"
  done
fi

open "${OUT_DIR}"
