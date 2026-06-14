#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
discover_app_root() {
  local repo_root="$1"
  local candidates=()
  local child=""
  while IFS= read -r -d '' child; do
    if [[ -f "$child/package.json" && -f "$child/frontend/package.json" && -f "$child/backend/server.py" && -f "$child/scraper_runtime/server.py" ]]; then
      candidates+=("$child")
    fi
  done < <(find "$repo_root" -mindepth 1 -maxdepth 1 -type d -print0)
  if [[ "${#candidates[@]}" -ne 1 ]]; then
    echo "Could not uniquely determine app root under $repo_root" >&2
    exit 1
  fi
  printf '%s\n' "${candidates[0]}"
}

APP_ROOT="$(discover_app_root "$REPO_ROOT")"
VENV_DIR="$APP_ROOT/.venv"
VENV_PYTHON="$VENV_DIR/bin/python"

if command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="python3"
elif command -v python >/dev/null 2>&1; then
  PYTHON_BIN="python"
else
  echo "Python 3.12+ was not found." >&2
  exit 1
fi

command -v npm >/dev/null 2>&1 || { echo "npm was not found." >&2; exit 1; }

if [[ ! -x "$VENV_PYTHON" ]]; then
  echo "Creating virtual environment at $VENV_DIR"
  "$PYTHON_BIN" -m venv "$VENV_DIR"
fi

echo "Installing Python dependencies"
"$VENV_PYTHON" -m pip install --upgrade pip
"$VENV_PYTHON" -m pip install -r "$APP_ROOT/requirements.txt"

echo "Installing Playwright Chromium"
"$VENV_PYTHON" -m playwright install chromium

echo "Installing Node dependencies"
(
  cd "$APP_ROOT"
  npm install
)

echo "Bootstrap complete"
