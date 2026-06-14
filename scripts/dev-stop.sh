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
PID_DIR="$RUNTIME_DIR/pids"
REDIS_STATE="$RUNTIME_DIR/redis-managed.txt"
COMPOSE_FILE="$REPO_ROOT/scripts/dev-redis-compose.yml"

stop_pid_file() {
  local name="$1"
  local path="$PID_DIR/$name.pid"
  if [[ ! -f "$path" ]]; then
    return
  fi
  local pid
  pid="$(head -n 1 "$path" || true)"
  if [[ "$pid" =~ ^[0-9]+$ ]] && kill -0 "$pid" 2>/dev/null; then
    kill "$pid" 2>/dev/null || true
    sleep 1
    kill -9 "$pid" 2>/dev/null || true
  fi
  rm -f "$path"
}

stop_port_listener() {
  local port="$1"
  if ! command -v lsof >/dev/null 2>&1; then
    return
  fi
  local pids=""
  pids="$(lsof -iTCP:"$port" -sTCP:LISTEN -t 2>/dev/null | sort -u || true)"
  if [[ -z "$pids" ]]; then
    return
  fi
  while read -r pid; do
    [[ -z "$pid" ]] && continue
    kill "$pid" 2>/dev/null || true
    sleep 1
    kill -9 "$pid" 2>/dev/null || true
  done <<< "$pids"
}

stop_pid_file frontend
stop_pid_file backend
stop_pid_file provider
stop_port_listener 3011
stop_port_listener 8011
stop_port_listener 8765

if [[ -f "$REDIS_STATE" && -f "$COMPOSE_FILE" ]] && command -v docker >/dev/null 2>&1; then
  docker compose -f "$COMPOSE_FILE" down >/dev/null 2>&1 || true
  rm -f "$REDIS_STATE"
fi

echo "Stopped local dev services"
