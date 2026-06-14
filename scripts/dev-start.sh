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
RUNTIME_DIR="$APP_ROOT/.dev-runtime"
LOG_DIR="$RUNTIME_DIR/logs"
PID_DIR="$RUNTIME_DIR/pids"
VENV_PYTHON="$APP_ROOT/.venv/bin/python"
FRONTEND_ENV="$APP_ROOT/frontend/.env.local"
FRONTEND_ENV_EXAMPLE="$APP_ROOT/frontend/.env.local.example"
COMPOSE_FILE="$REPO_ROOT/scripts/dev-redis-compose.yml"
REDIS_STATE="$RUNTIME_DIR/redis-managed.txt"

mkdir -p "$LOG_DIR" "$PID_DIR"

if [[ ! -x "$VENV_PYTHON" ]]; then
  echo "Python virtualenv not found at $VENV_PYTHON. Run scripts/dev-bootstrap.sh first." >&2
  exit 1
fi

if [[ ! -f "$FRONTEND_ENV" && -f "$FRONTEND_ENV_EXAMPLE" ]]; then
  cp "$FRONTEND_ENV_EXAMPLE" "$FRONTEND_ENV"
fi

ensure_port_free() {
  local port="$1"
  local name="$2"
  if lsof -iTCP:"$port" -sTCP:LISTEN -t >/dev/null 2>&1; then
    local pids
    pids="$(lsof -iTCP:"$port" -sTCP:LISTEN -t | tr '\n' ' ')"
    echo "$name port $port is already in use by PID(s): $pids" >&2
    exit 1
  fi
}

ensure_redis() {
  if python3 - <<'PY' >/dev/null 2>&1
import socket
s = socket.socket()
s.settimeout(1)
try:
    s.connect(("127.0.0.1", 6379))
except Exception:
    raise SystemExit(1)
raise SystemExit(0)
PY
  then
    return
  fi
  if ! command -v docker >/dev/null 2>&1; then
    echo "Redis is not available on 127.0.0.1:6379 and Docker is not installed." >&2
    exit 1
  fi
  docker compose -f "$COMPOSE_FILE" up -d >/dev/null
  echo "managed" > "$REDIS_STATE"
  sleep 3
  if ! python3 - <<'PY' >/dev/null 2>&1
import socket
s = socket.socket()
s.settimeout(1)
try:
    s.connect(("127.0.0.1", 6379))
except Exception:
    raise SystemExit(1)
raise SystemExit(0)
PY
  then
    echo "Redis failed to start on 127.0.0.1:6379" >&2
    exit 1
  fi
}

start_service() {
  local name="$1"
  shift
  local out_log="$LOG_DIR/$name.out.log"
  local err_log="$LOG_DIR/$name.err.log"
  rm -f "$out_log" "$err_log"
  (
    cd "$APP_ROOT"
    "$@"
  ) >"$out_log" 2>"$err_log" &
  echo $! > "$PID_DIR/$name.pid"
}

ensure_port_free 8765 provider
ensure_port_free 8011 backend
ensure_port_free 3011 frontend
ensure_redis

start_service provider env \
  SCRAPER_RUNTIME_PORT=8765 \
  "$VENV_PYTHON" -m scraper_runtime.server

start_service backend env \
  REVIEW_CRAWLER_PROVIDER_MODE=docker \
  REVIEW_CRAWLER_DOCKER_API_BASE=http://127.0.0.1:8765 \
  REVIEW_CRAWLER_ACTIVE_TESTSET_PATH=docs/testsets/active-testset-derived.md \
  REVIEW_CRAWLER_ARCHIVE_VALIDATED_TESTSET_PATH=docs/testsets/hard-site-rollout.md \
  REVIEW_CRAWLER_REDIS_URL=redis://127.0.0.1:6379/15 \
  REVIEW_CRAWLER_TIMEOUT_SECONDS=45 \
  REVIEW_CRAWLER_INCLUDE_DIAGNOSTICS=1 \
  REVIEW_CRAWLER_ALLOW_BROWSER_FALLBACK=1 \
  REVIEW_CRAWLER_AUTO_START_DOCKER_API=0 \
  LOG_LEVEL=INFO \
  "$VENV_PYTHON" backend/server.py

start_service frontend env \
  NEXT_PUBLIC_API_BASE=http://127.0.0.1:8011 \
  npm --workspace frontend run dev

sleep 5

echo "Provider: http://127.0.0.1:8765"
echo "Backend:  http://127.0.0.1:8011"
echo "Frontend: http://127.0.0.1:3011"
echo "Logs:     $LOG_DIR"
