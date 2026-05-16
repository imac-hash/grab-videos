#!/usr/bin/env bash
# install.sh — set up grab-videos on macOS
# Usage: bash install.sh
# Or one-liner: curl -fsSL https://raw.githubusercontent.com/imac-hash/grab-videos/main/install.sh | bash

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-install.sh}")" && pwd)"
BIN_DIR="${HOME}/.local/bin"
PLEX_DIR="${HOME}/Movies/plex_temp"
SHELL_RC="${HOME}/.zshrc"

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
info()  { echo -e "${GREEN}==>${NC} $*"; }
warn()  { echo -e "${YELLOW}WARN:${NC} $*"; }
error() { echo -e "${RED}ERROR:${NC} $*" >&2; }

# ── macOS check ────────────────────────────────────────────────────────────────
if [[ "$(uname)" != "Darwin" ]]; then
  error "grab-videos currently requires macOS (Safari cookie extraction)."
  exit 1
fi

# ── Homebrew ───────────────────────────────────────────────────────────────────
if ! command -v brew >/dev/null 2>&1; then
  warn "Homebrew not found. Installing…"
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
fi

# ── Dependencies ───────────────────────────────────────────────────────────────
for pkg in yt-dlp ffmpeg; do
  if ! command -v "$pkg" >/dev/null 2>&1; then
    info "Installing $pkg…"
    brew install "$pkg"
  else
    info "$pkg already installed — skipping"
  fi
done

# ── Scripts ────────────────────────────────────────────────────────────────────
mkdir -p "$BIN_DIR"

install_script() {
  local src="$1" dst="$2"
  cp "$src" "$dst"
  chmod +x "$dst"
  info "Installed $(basename "$dst")"
}

install_script "${REPO_DIR}/grab-videos.sh"    "${HOME}/grab-videos.sh"
install_script "${REPO_DIR}/plex-rename.py"    "${BIN_DIR}/plex-rename.py"
install_script "${REPO_DIR}/import-orphans.py" "${BIN_DIR}/import-orphans.py"

# ── Output directory ───────────────────────────────────────────────────────────
mkdir -p "$PLEX_DIR"
if [[ ! -f "${PLEX_DIR}/urls.txt" ]]; then
  cat > "${PLEX_DIR}/urls.txt" <<'EOF'
# grab-videos URL list — one URL per line, # for comments
# Example:
# https://x.com/user/status/123456789
EOF
  info "Created ${PLEX_DIR}/urls.txt"
fi

# ── PATH + aliases (idempotent) ────────────────────────────────────────────────
MARKER="# grab-videos"
if ! grep -qF "$MARKER" "$SHELL_RC" 2>/dev/null; then
  cat >> "$SHELL_RC" <<EOF

${MARKER}
export PATH="\${HOME}/.local/bin:\${PATH}"
alias grab='bash \${HOME}/grab-videos.sh'
alias grab-edit='open -a TextEdit \${HOME}/Movies/plex_temp/urls.txt'
alias grab-folder='open \${HOME}/Movies/plex_temp'
alias grab-orphans='python3 \${HOME}/.local/bin/import-orphans.py --base \${HOME}/Movies/plex_temp'
EOF
  info "Added aliases to ${SHELL_RC}"
else
  info "Aliases already in ${SHELL_RC} — skipping"
fi

# ── Done ───────────────────────────────────────────────────────────────────────
echo ""
echo -e "${GREEN}Installation complete.${NC}"
echo ""
echo "  Reload your shell:   source ~/.zshrc"
echo "  Add URLs to grab:    grab-edit"
echo "  Download:            grab"
echo "  Clean up orphans:    grab-orphans"
echo "  Open Plex folder:    grab-folder"
echo ""
echo "NOTE: Safari needs Full Disk Access in System Settings > Privacy"
echo "      for cookie extraction to work."
