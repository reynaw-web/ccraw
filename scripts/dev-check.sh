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
VENV_PYTHON="$APP_ROOT/.venv/bin/python"

if [[ -x "$VENV_PYTHON" ]]; then
  PYTHON_BIN="$VENV_PYTHON"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="python3"
elif command -v python >/dev/null 2>&1; then
  PYTHON_BIN="python"
else
  echo "Python was not found. Run scripts/dev-bootstrap.sh first." >&2
  exit 1
fi

exec "$PYTHON_BIN" "$REPO_ROOT/scripts/dev-check.py" "$@"
