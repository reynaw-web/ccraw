from __future__ import annotations

from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse
import hashlib
import json
import logging
import os
import sys
import threading
import time
import traceback
import uuid

CURRENT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CURRENT_DIR.parent
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))

from provider import ProviderConfig, build_provider
from rollout import build_active_rollout, build_task_rollout_payload
from runtime_logging import configure_logging, get_logger, log_event
from storage import RedisTaskRepository
from task_contract import (
    TaskRequestValidationError,
    build_running_task,
    build_task_from_scraper_response,
    make_provider_failure_response,
    normalize_task_create_payload,
    normalize_raw_error,
    iso_now,
)
from testsets import build_active_testset_payload, next_unrun_row


configure_logging()
LOGGER = get_logger("server")


def default_provider_config() -> ProviderConfig:
    mode = os.environ.get("REVIEW_CRAWLER_PROVIDER_MODE", "docker").strip().lower() or "docker"
    api_base = os.environ.get("REVIEW_CRAWLER_DOCKER_API_BASE", "http://127.0.0.1:8765").strip()
    timeout_seconds = float(os.environ.get("REVIEW_CRAWLER_TIMEOUT_SECONDS", "45"))
    include_diagnostics = os.environ.get("REVIEW_CRAWLER_INCLUDE_DIAGNOSTICS", "1") != "0"
    allow_browser_fallback = os.environ.get("REVIEW_CRAWLER_ALLOW_BROWSER_FALLBACK", "1") != "0"
    auto_start = os.environ.get("REVIEW_CRAWLER_AUTO_START_DOCKER_API", "1") != "0"
    scraper_compose_file = os.environ.get("REVIEW_CRAWLER_SCRAPER_COMPOSE_FILE", "").strip() or str(PROJECT_ROOT / "scraper_runtime" / "docker-compose.yml")
    scraper_working_dir = os.environ.get("REVIEW_CRAWLER_SCRAPER_WORKING_DIR", "").strip() or str(PROJECT_ROOT)
    return ProviderConfig(
        mode=mode,
        api_base=api_base,
        timeout_seconds=timeout_seconds,
        include_diagnostics=include_diagnostics,
        allow_browser_fallback=allow_browser_fallback,
        auto_start_docker_api=auto_start,
        scraper_compose_file=scraper_compose_file,
        scraper_working_dir=scraper_working_dir,
    )


class TaskStore:
    def __init__(self, provider_config: ProviderConfig, *, redis_url: str | None = None) -> None:
        self.provider_config = provider_config
        self.provider = build_provider(provider_config)
        resolved_redis_url = (redis_url or os.environ.get("REVIEW_CRAWLER_REDIS_URL", "redis://127.0.0.1:6379/15")).strip()
        self.repository = RedisTaskRepository(resolved_redis_url)
        self._counter = self.repository.next_task_number()
        self._lock = threading.Lock()

    def _config_hash(self, payload: dict[str, Any]) -> str:
        stable = {
            "url": str(payload.get("url") or "").strip(),
            "collection_mode": str(payload.get("collection_mode") or ""),
            "max_reviews": int(payload.get("max_reviews") or 0),
            "pagination_mode": str(payload.get("pagination_mode") or ""),
            "render_mode": str(payload.get("render_mode") or ""),
            "debug_level": str(payload.get("debug_level") or ""),
            "time_range_label": str(payload.get("time_range_label") or ""),
        }
        encoded = json.dumps(stable, ensure_ascii=False, sort_keys=True).encode("utf-8")
        return hashlib.sha1(encoded).hexdigest()[:16]

    def _reserve_task_id(self) -> str:
        with self._lock:
            task_id = f"task-{self._counter:04d}"
            self._counter += 1
            return task_id

    def _replace_task_bundle(self, task: dict[str, Any], events: list[dict[str, Any]]) -> None:
        with self._lock:
            self.repository.persist_task_bundle(task, events)

    def _append_events(self, task_id: str, extra_events: list[dict[str, Any]]) -> None:
        if not extra_events:
            return
        with self._lock:
            current = deepcopy(self.repository.get_events(task_id) or [])
            current.extend(deepcopy(extra_events))
            task = deepcopy(self.repository.get_task(task_id))
            if task is None:
                return
            self.repository.persist_task_bundle(task, current)

    def _run_task_in_background(
        self,
        *,
        task_id: str,
        request_payload: dict[str, Any],
        config_hash: str,
        history: dict[str, Any],
        created_at: str,
    ) -> None:
        progress_event = {
            "type": "task_progress",
            "task_id": task_id,
            "node_id": "page_fetch",
            "status": "running",
            "created_at": created_at,
            "action_summary": "真实 provider 已接单，正在抓取页面、识别评论系统并提取评论。",
            "output_summary": "任务仍在运行，前端可以继续刷新详情与事件。",
        }
        started_at = time.time()
        site_id = str(urlparse(request_payload["url"]).netloc.lower()).replace(".", "-") or "unknown-site"
        try:
            self._append_events(task_id, [progress_event])
            provider_response = self.provider.run(request_payload)
            task, events = build_task_from_scraper_response(
                request_payload,
                task_id=task_id,
                response=provider_response,
                provider_mode=self.provider_config.mode,
                config_hash=config_hash,
                history=history,
                created_at=created_at,
            )
            task["hard_site_rollout"] = build_task_rollout_payload(self.repository)
            self._replace_task_bundle(task, events)
        except Exception as exc:
            raw_errors = normalize_raw_error(
                {
                    "exception_type": type(exc).__name__,
                    "exception_message": str(exc),
                    "traceback_excerpt": "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))[-2000:],
                    "provider_stage": "task_worker",
                    "provider_mode": self.provider_config.mode,
                    "created_at": iso_now(),
                },
                fallback_type=type(exc).__name__,
                fallback_message=str(exc),
                source="task_worker",
            )
            log_event(
                LOGGER,
                logging.ERROR,
                "task_worker_failed",
                f"task_worker_failed task_id={task_id} error={raw_errors.get('error_message')}",
                task_id=task_id,
                site_id=site_id,
                provider_mode=self.provider_config.mode,
                duration_ms=int((time.time() - started_at) * 1000),
                error_type=raw_errors.get("error_type"),
                error_message=raw_errors.get("error_message"),
            )
            failure_response = make_provider_failure_response(
                request_payload,
                message=str(exc),
                provider_mode=self.provider_config.mode,
                raw_errors=raw_errors,
                failure_type="TASK_WORKER_FAILED",
                stop_reason="task_worker_failed",
                failed_node_id="task_worker",
            )
            task, events = build_task_from_scraper_response(
                request_payload,
                task_id=task_id,
                response=failure_response,
                provider_mode=self.provider_config.mode,
                config_hash=config_hash,
                history=history,
                created_at=created_at,
            )
            task["hard_site_rollout"] = build_task_rollout_payload(self.repository)
            self._replace_task_bundle(task, events)

    def create_task(self, payload: dict[str, Any]) -> dict[str, Any]:
        request_payload = normalize_task_create_payload(payload)
        config_hash = self._config_hash(request_payload)
        site_id = str(urlparse(request_payload["url"]).netloc.lower()).replace(".", "-") or "unknown-site"
        history = self.repository.find_history(site_id=site_id, config_hash=config_hash)
        task_id = self._reserve_task_id()
        created_at = iso_now()
        running_task, running_events = build_running_task(
            request_payload,
            task_id=task_id,
            provider_mode=self.provider_config.mode,
            config_hash=config_hash,
            history=history,
            created_at=created_at,
        )
        running_task["hard_site_rollout"] = build_task_rollout_payload(self.repository)
        self._replace_task_bundle(running_task, running_events)
        log_event(
            LOGGER,
            logging.INFO,
            "task_created",
            f"task_created task_id={task_id} site_id={site_id} provider_mode={self.provider_config.mode}",
            task_id=task_id,
            site_id=site_id,
            provider_mode=self.provider_config.mode,
            crawl_target=request_payload.get("crawl_target"),
            review_mode=request_payload.get("review_mode"),
        )
        worker = threading.Thread(
            target=self._run_task_in_background,
            kwargs={
                "task_id": task_id,
                "request_payload": request_payload,
                "config_hash": config_hash,
                "history": history,
                "created_at": created_at,
            },
            daemon=True,
        )
        worker.start()
        return deepcopy(running_task)

    def list_tasks(self, limit: int = 20) -> list[dict[str, Any]]:
        return [deepcopy(item) for item in self.repository.list_tasks(limit=limit)]

    def get_task(self, task_id: str) -> dict[str, Any] | None:
        task = self.repository.get_task(task_id)
        if task:
            task["hard_site_rollout"] = build_task_rollout_payload(self.repository)
            return deepcopy(task)
        return None

    def get_events(self, task_id: str) -> list[dict[str, Any]] | None:
        events = self.repository.get_events(task_id)
        return deepcopy(events) if events else None

    def get_task_product(self, task_id: str) -> dict[str, Any] | None:
        task = self.get_task(task_id)
        if task is None:
            return None
        return {
            "task_id": task["task_id"],
            "status": task["status"],
            "task_result_status": task.get("task_result_status"),
            "primary_failure_type": task.get("primary_failure_type"),
            "primary_failed_node_id": task.get("primary_failed_node_id"),
            "product": deepcopy(task.get("product") or {}),
            "product_evidence": deepcopy(task.get("product_evidence") or {}),
        }

    def get_task_reviews(self, task_id: str, *, cursor: int = 0, limit: int = 20) -> dict[str, Any] | None:
        task = self.get_task(task_id)
        if task is None:
            return None
        page = self.repository.get_reviews(task_id, cursor=cursor, limit=limit)
        reviews = deepcopy(page["reviews"])
        review_completeness = self._api_review_completeness(task)
        next_cursor = page.get("next_cursor")
        return {
            "task_id": task_id,
            "reviews": reviews,
            "cursor": page["cursor"],
            "limit": page["limit"],
            "returned_count": len(reviews),
            "total_count": page["total"],
            "has_more": next_cursor is not None,
            "next_cursor": next_cursor,
            "review_completeness": review_completeness,
        }

    def get_task_evidence(self, task_id: str) -> dict[str, Any] | None:
        task = self.get_task(task_id)
        if task is None:
            return None
        nodes = []
        for node in task.get("nodes") or []:
            nodes.append(
                {
                    "node_id": node.get("node_id"),
                    "status": node.get("status"),
                    "input_summary": node.get("input_summary"),
                    "action_summary": node.get("action_summary"),
                    "output_summary": node.get("output_summary"),
                    "diagnostics": deepcopy(node.get("diagnostics") or {}),
                    "failure": deepcopy(node.get("failure")),
                }
            )
        return {
            "task_id": task_id,
            "product_evidence": deepcopy(task.get("product_evidence") or {}),
            "review_evidence": {
                "review_completeness": self._api_review_completeness(task),
                "request_fulfillment": deepcopy(task.get("request_fulfillment") or {}),
                "discovery": deepcopy(task.get("discovery") or {}),
            },
            "node_evidence": nodes,
        }

    def get_task_raw_errors(self, task_id: str) -> dict[str, Any] | None:
        task = self.get_task(task_id)
        if task is None:
            return None
        return {
            "task_id": task_id,
            "raw_errors": deepcopy(task.get("raw_errors") or {}),
            "failure_record": deepcopy(task.get("failure_record") or {}),
        }

    def _api_review_completeness(self, task: dict[str, Any]) -> dict[str, Any]:
        review_completeness = deepcopy(task.get("review_completeness") or task.get("completeness") or {})
        task_result_status = review_completeness.get("task_result_status") or task.get("task_result_status")
        partial_reason = None
        if task_result_status in {"partial_blocked", "failed"}:
            partial_reason = review_completeness.get("stop_reason") or review_completeness.get("partial_reason")
        return {
            "target_reached": bool(review_completeness.get("target_reached")),
            "available_exhausted": bool(review_completeness.get("available_exhausted")),
            "partial_reason": partial_reason,
            "task_result_status": task_result_status,
            "captured_count": review_completeness.get("captured_count"),
            "deduped_count": review_completeness.get("deduped_count"),
        }

    def get_sites(self) -> list[dict[str, Any]]:
        return self.repository.get_sites()

    def get_site(self, site_id: str) -> dict[str, Any] | None:
        return self.repository.get_site(site_id)

    def get_active_rollout(self) -> dict[str, Any]:
        return build_active_rollout(self.repository)

    def get_active_testset(self) -> dict[str, Any]:
        return build_active_testset_payload(self.repository)

    def run_next_testset_url(self) -> dict[str, Any]:
        active_testset = self.get_active_testset()
        if active_testset.get("status") == "configuration_error":
            return active_testset
        row = next_unrun_row(self.repository)
        if row is None:
            return {
                "status": "complete",
                "message": "active testset has no unrun URLs",
                "testset": active_testset,
            }
        payload = {
            "url": row.url,
            "collection_mode": "fixed_count",
            "max_reviews": 20,
            "pagination_mode": "auto",
            "render_mode": "browser_render",
            "debug_level": "standard",
            "time_range_label": "最近一年",
        }
        task = self.create_task(payload)
        return {
            "status": "started",
            "row": {
                "row_id": row.row_id,
                "site_id": row.site_id,
                "brand": row.brand,
                "category": row.category,
                "url": row.url,
                "domain": row.domain,
                "estimated_review_count": row.estimated_review_count,
            },
            "task": task,
            "testset": active_testset,
        }


STORE: TaskStore | None = None


def get_store() -> TaskStore:
    global STORE
    if STORE is None:
        STORE = TaskStore(default_provider_config())
    return STORE


class ReviewCrawlerHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def _with_request_logging(self, handler: Any) -> None:
        request_id = str(uuid.uuid4())
        started_at = time.time()
        method = getattr(self, "command", "")
        path = urlparse(self.path).path
        status_holder = {"status": 500}
        self._phase7_request_id = request_id
        self._phase7_status_holder = status_holder
        log_event(
            LOGGER,
            logging.INFO,
            "request_started",
            f"request_started request_id={request_id} method={method} path={path}",
            request_id=request_id,
            method=method,
            path=path,
        )
        try:
            handler()
        except Exception as exc:
            log_event(
                LOGGER,
                logging.ERROR,
                "request_failed",
                f"request_failed request_id={request_id} method={method} path={path} error={exc}",
                request_id=request_id,
                method=method,
                path=path,
                duration_ms=int((time.time() - started_at) * 1000),
                error_type=type(exc).__name__,
                error_message=str(exc),
            )
            raise
        finally:
            log_event(
                LOGGER,
                logging.INFO,
                "request_completed",
                (
                    f"request_completed request_id={request_id} method={method} path={path} "
                    f"status={status_holder['status']} duration_ms={int((time.time() - started_at) * 1000)}"
                ),
                request_id=request_id,
                method=method,
                path=path,
                status=status_holder["status"],
                duration_ms=int((time.time() - started_at) * 1000),
            )

    def _send(self, payload: Any, status: int = 200) -> None:
        status_holder = getattr(self, "_phase7_status_holder", None)
        if isinstance(status_holder, dict):
            status_holder["status"] = status
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Connection", "close")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _not_found(self) -> None:
        self._send({"detail": "not found"}, status=404)

    def _bad_request(self, field: str, detail: str) -> None:
        self._send({"detail": detail, "field": field}, status=400)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length") or "0")
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        if not raw:
            return {}
        return json.loads(raw.decode("utf-8"))

    def do_OPTIONS(self) -> None:
        self._with_request_logging(self._do_OPTIONS)

    def _do_OPTIONS(self) -> None:
        self.send_response(204)
        status_holder = getattr(self, "_phase7_status_holder", None)
        if isinstance(status_holder, dict):
            status_holder["status"] = 204
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:
        self._with_request_logging(self._do_GET)

    def _do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        if path == "/health":
            self._send(
                {
                    "status": "ok",
                    "service": "review-crawler-debug-standalone-backend",
                    "provider_mode": get_store().provider_config.mode,
                    "docker_api_base": get_store().provider_config.api_base,
                }
            )
            return
        if path == "/review-crawler/sites":
            self._send({"items": get_store().get_sites()})
            return
        if path == "/review-crawler/rollouts/active":
            self._send(get_store().get_active_rollout())
            return
        if path == "/review-crawler/testsets/active":
            self._send(get_store().get_active_testset())
            return
        if path.startswith("/review-crawler/sites/"):
            site_id = path.removeprefix("/review-crawler/sites/").strip("/")
            site = get_store().get_site(site_id)
            if site is None:
                self._not_found()
                return
            self._send(site)
            return
        if path == "/review-crawler/tasks":
            limit = int(query.get("limit", ["20"])[0])
            self._send({"items": get_store().list_tasks(limit=limit)})
            return
        if path.startswith("/review-crawler/tasks/"):
            suffix = path.removeprefix("/review-crawler/tasks/")
            if suffix.endswith("/events"):
                task_id = suffix.removesuffix("/events").rstrip("/")
                events = get_store().get_events(task_id)
                if events is None:
                    self._not_found()
                    return
                self._send({"task_id": task_id, "events": events})
                return
            if suffix.endswith("/product"):
                task_id = suffix.removesuffix("/product").rstrip("/")
                product = get_store().get_task_product(task_id)
                if product is None:
                    self._not_found()
                    return
                self._send(product)
                return
            if suffix.endswith("/reviews"):
                task_id = suffix.removesuffix("/reviews").rstrip("/")
                try:
                    cursor = int(query.get("cursor", ["0"])[0])
                except ValueError:
                    self._bad_request("cursor", "cursor must be a non-negative integer")
                    return
                try:
                    limit = int(query.get("limit", ["20"])[0])
                except ValueError:
                    self._bad_request("limit", "limit must be a positive integer")
                    return
                if cursor < 0:
                    self._bad_request("cursor", "cursor must be a non-negative integer")
                    return
                if limit <= 0:
                    self._bad_request("limit", "limit must be a positive integer")
                    return
                reviews = get_store().get_task_reviews(task_id, cursor=cursor, limit=limit)
                if reviews is None:
                    self._not_found()
                    return
                self._send(reviews)
                return
            if suffix.endswith("/evidence"):
                task_id = suffix.removesuffix("/evidence").rstrip("/")
                evidence = get_store().get_task_evidence(task_id)
                if evidence is None:
                    self._not_found()
                    return
                self._send(evidence)
                return
            if suffix.endswith("/raw-errors"):
                task_id = suffix.removesuffix("/raw-errors").rstrip("/")
                raw_errors = get_store().get_task_raw_errors(task_id)
                if raw_errors is None:
                    self._not_found()
                    return
                self._send(raw_errors)
                return
            task = get_store().get_task(suffix)
            if task is None:
                self._not_found()
                return
            self._send(task)
            return
        self._not_found()

    def do_POST(self) -> None:
        self._with_request_logging(self._do_POST)

    def _do_POST(self) -> None:
        if self.path == "/review-crawler/tasks":
            try:
                payload = self._read_json()
                task = get_store().create_task(payload)
            except TaskRequestValidationError as exc:
                self._send({"detail": exc.message, "field": exc.field}, status=400)
                return
            self._send(task, status=201)
            return
        if self.path == "/review-crawler/testsets/active/run-next":
            result = get_store().run_next_testset_url()
            self._send(result, status=201)
            return
        self._not_found()


if __name__ == "__main__":
    store = get_store()
    server = ThreadingHTTPServer(("127.0.0.1", 8011), ReviewCrawlerHandler)
    log_event(
        LOGGER,
        logging.INFO,
        "backend_started",
        "backend_started review-crawler-debug-standalone backend listening",
        provider_mode=store.provider_config.mode,
        docker_api_base=store.provider_config.api_base,
        host="127.0.0.1",
        port=8011,
    )
    server.serve_forever()
