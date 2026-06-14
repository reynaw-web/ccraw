from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any
from urllib import error, request

CURRENT_DIR = Path(__file__).resolve().parent
REPO_ROOT = CURRENT_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.dev_paths import discover_app_root, discover_repo_root


DEFAULT_SMOKE_URL = "https://eu.mustardmade.com/products/the-shorty-in-poppy"


def _request_json(url: str, *, method: str = "GET", payload: dict[str, Any] | None = None, timeout: int = 15) -> dict[str, Any]:
    data = None
    headers: dict[str, str] = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = request.Request(url, data=data, headers=headers, method=method)
    try:
        with request.urlopen(req, timeout=timeout) as response:
            body = response.read().decode("utf-8")
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"{method} {url} failed with HTTP {exc.code}: {detail}") from exc
    except Exception as exc:
        raise RuntimeError(f"{method} {url} failed: {exc}") from exc
    if not body.strip():
        return {}
    return json.loads(body)


def _request_text(url: str, *, timeout: int = 15) -> str:
    req = request.Request(url, method="GET")
    try:
        with request.urlopen(req, timeout=timeout) as response:
            return response.read().decode("utf-8", errors="replace")
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GET {url} failed with HTTP {exc.code}: {detail}") from exc
    except Exception as exc:
        raise RuntimeError(f"GET {url} failed: {exc}") from exc


def _wait_for_task(backend_base: str, task_id: str, *, timeout_seconds: int = 120) -> dict[str, Any]:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        task = _request_json(f"{backend_base}/review-crawler/tasks/{task_id}", timeout=20)
        status = str(task.get("status") or "").lower()
        if status in {"success", "failed", "cancelled"}:
            return task
        time.sleep(2)
    raise RuntimeError(f"task {task_id} did not complete within {timeout_seconds} seconds")


def _assert_provider(provider_base: str) -> dict[str, Any]:
    data = _request_json(f"{provider_base}/health", timeout=10)
    if data.get("service") != "local-scraper-runtime":
        raise RuntimeError(f"unexpected provider health payload: {data}")
    return data


def _assert_backend(backend_base: str) -> dict[str, Any]:
    data = _request_json(f"{backend_base}/health", timeout=10)
    if data.get("service") != "review-crawler-debug-standalone-backend":
        raise RuntimeError(f"unexpected backend health payload: {data}")
    return data


def _assert_frontend(frontend_base: str) -> dict[str, Any]:
    html = _request_text(frontend_base, timeout=10)
    if "Review Crawler Debug Standalone" not in html:
        raise RuntimeError("frontend homepage loaded, but expected title text was not found")
    return {"status": "ok", "title_contains": "Review Crawler Debug Standalone"}


def _assert_active_testset(backend_base: str) -> dict[str, Any]:
    payload = _request_json(f"{backend_base}/review-crawler/testsets/active", timeout=15)
    if payload.get("status") == "configuration_error":
        raise RuntimeError(f"active testset configuration error: {payload}")
    return {
        "status": payload.get("status"),
        "source_file": payload.get("source_file"),
        "total_urls": ((payload.get("summary") or {}).get("total_urls")),
    }


def _run_smoke_task(backend_base: str, smoke_url: str, max_reviews: int) -> dict[str, Any]:
    created = _request_json(
        f"{backend_base}/review-crawler/tasks",
        method="POST",
        payload={
            "url": smoke_url,
            "collection_mode": "fixed_count",
            "max_reviews": max_reviews,
            "pagination_mode": "auto",
            "render_mode": "browser_render",
            "debug_level": "standard",
        },
        timeout=20,
    )
    task_id = str(created.get("task_id") or "")
    if not task_id:
        raise RuntimeError(f"task creation did not return task_id: {created}")
    task = _wait_for_task(backend_base, task_id)
    if str(task.get("status") or "").lower() != "success":
        raise RuntimeError(f"smoke task did not succeed: {task}")
    completeness = task.get("completeness") or {}
    comments = task.get("comments") or []
    captured = completeness.get("captured_reviews")
    if captured in (None, ""):
        captured = len(comments)
    if int(captured or 0) < 1:
        raise RuntimeError(f"smoke task succeeded but captured zero reviews: {task}")
    return {
        "task_id": task_id,
        "task_result_status": task.get("task_result_status"),
        "review_system": task.get("review_system"),
        "captured_reviews": captured,
        "target_reviews": completeness.get("target_reviews"),
        "stop_reason": completeness.get("stop_reason"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Check local dev services for the 6.12 repo.")
    parser.add_argument("--provider-base", default="http://127.0.0.1:8765")
    parser.add_argument("--backend-base", default="http://127.0.0.1:8011")
    parser.add_argument("--frontend-base", default="http://127.0.0.1:3011")
    parser.add_argument("--smoke-url", default=DEFAULT_SMOKE_URL)
    parser.add_argument("--max-reviews", type=int, default=2)
    parser.add_argument("--skip-smoke", action="store_true")
    args = parser.parse_args()

    repo_root = discover_repo_root(Path(__file__))
    app_root = discover_app_root(repo_root)

    result: dict[str, Any] = {
        "repo_root": str(repo_root),
        "app_root": str(app_root),
        "provider": _assert_provider(args.provider_base),
        "backend": _assert_backend(args.backend_base),
        "frontend": _assert_frontend(args.frontend_base),
        "active_testset": _assert_active_testset(args.backend_base),
    }
    if not args.skip_smoke:
        result["smoke"] = _run_smoke_task(args.backend_base, args.smoke_url, args.max_reviews)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
