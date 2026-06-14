from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
import threading
import time
from urllib import request as urllib_request
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from scraper_runtime.fixtures import build_extract_reviews_response
import server as backend_server
from provider import ProviderConfig
from storage import RedisTaskRepository


REDIS_URL = os.getenv("PHASE5_FIXTURE_CONTRACT_TEST_REDIS_URL", "redis://127.0.0.1:6379/13")


class QuietFixtureScraperRuntimeHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, format: str, *args: object) -> None:  # pragma: no cover - test noise suppression
        return

    def _send(self, payload: dict[str, object], *, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict[str, object]:
        length = int(self.headers.get("Content-Length") or "0")
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8")) if raw else {}

    def do_POST(self) -> None:
        if self.path == "/extract-reviews":
            payload = self._read_json()
            self._send(build_extract_reviews_response(payload))
            return
        self._send({"detail": "not found"}, status=404)


class QuietReviewCrawlerHandler(backend_server.ReviewCrawlerHandler):
    def log_message(self, format: str, *args: object) -> None:  # pragma: no cover - test noise suppression
        return


class Phase5FixtureContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = RedisTaskRepository(REDIS_URL)
        self.repo.client.flushdb()

        self.runtime_server = ThreadingHTTPServer(("127.0.0.1", 0), QuietFixtureScraperRuntimeHandler)
        self.runtime_thread = threading.Thread(target=self.runtime_server.serve_forever, daemon=True)
        self.runtime_thread.start()
        runtime_port = self.runtime_server.server_address[1]
        self.runtime_base = f"http://127.0.0.1:{runtime_port}"

        self.previous_store = backend_server.STORE
        backend_server.STORE = backend_server.TaskStore(
            ProviderConfig(
                mode="docker",
                api_base=self.runtime_base,
                auto_start_docker_api=False,
            ),
            redis_url=REDIS_URL,
        )

        self.backend_server = ThreadingHTTPServer(("127.0.0.1", 0), QuietReviewCrawlerHandler)
        self.backend_thread = threading.Thread(target=self.backend_server.serve_forever, daemon=True)
        self.backend_thread.start()
        backend_port = self.backend_server.server_address[1]
        self.backend_base = f"http://127.0.0.1:{backend_port}"

    def tearDown(self) -> None:
        self.backend_server.shutdown()
        self.backend_server.server_close()
        self.backend_thread.join(timeout=5)

        self.runtime_server.shutdown()
        self.runtime_server.server_close()
        self.runtime_thread.join(timeout=5)

        backend_server.STORE = self.previous_store
        self.repo.client.flushdb()

    def _request_json(self, method: str, path: str, payload: dict[str, object] | None = None) -> tuple[int, dict[str, object]]:
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        req = urllib_request.Request(
            f"{self.backend_base}{path}",
            data=body,
            headers={"Content-Type": "application/json"},
            method=method,
        )
        with urllib_request.urlopen(req, timeout=10) as response:
            raw = response.read().decode("utf-8")
            return response.status, json.loads(raw)

    def _wait_for_task(self, task_id: str) -> dict[str, object]:
        deadline = time.time() + 8
        while time.time() < deadline:
            status, task = self._request_json("GET", f"/review-crawler/tasks/{task_id}")
            self.assertEqual(status, 200)
            if task["status"] != "running":
                return task
            time.sleep(0.1)
        self.fail(f"task {task_id} did not finish")

    def test_fixture_provider_success_stores_reviews_and_exposes_preview_completeness(self) -> None:
        status, created = self._request_json(
            "POST",
            "/review-crawler/tasks",
            {
                "url": "https://example.com/products/desk-pro",
                "crawl_target": "product_and_reviews",
                "strategy_level": "L2",
                "review_mode": "count",
                "review_limit": 5,
                "debug_level": "standard",
            },
        )

        self.assertEqual(status, 201)
        task = self._wait_for_task(str(created["task_id"]))
        stored_reviews = self.repo.get_reviews(str(task["task_id"]), cursor=0, limit=20)

        self.assertEqual(task["task_result_status"], "success_target_reached")
        self.assertEqual(task["review_completeness"]["captured_count"], 10)
        self.assertEqual(task["review_completeness"]["deduped_count"], 10)
        self.assertEqual(task["review_completeness"]["duplicate_reviews_removed"], 0)
        self.assertEqual(stored_reviews["total"], 10)
        self.assertEqual(len(task["reviews"]), 10)
        self.assertEqual(task["review_completeness"]["stop_reason"], "target_reached")

    def test_fixture_provider_continuation_failure_is_partial_and_keeps_reviews(self) -> None:
        status, created = self._request_json(
            "POST",
            "/review-crawler/tasks",
            {
                "url": "https://example.com/products/pagination-failure",
                "crawl_target": "product_and_reviews",
                "strategy_level": "L2",
                "review_mode": "count",
                "review_limit": 5,
                "debug_level": "standard",
            },
        )

        self.assertEqual(status, 201)
        task = self._wait_for_task(str(created["task_id"]))
        stored_reviews = self.repo.get_reviews(str(task["task_id"]), cursor=0, limit=20)
        continuation_node = next(node for node in task["nodes"] if node["node_id"] == "review_continuation")

        self.assertEqual(task["status"], "failed")
        self.assertEqual(task["task_result_status"], "partial_blocked")
        self.assertEqual(task["primary_failure_type"], "PAGINATION_FAILED")
        self.assertEqual(task["primary_failed_node_id"], "review_continuation")
        self.assertEqual(task["review_completeness"]["captured_count"], 2)
        self.assertFalse(task["review_completeness"]["full_crawl_reached"])
        self.assertEqual(task["review_completeness"]["stop_reason"], "pagination_failed")
        self.assertEqual(stored_reviews["total"], 2)
        self.assertEqual(continuation_node["status"], "failed")
        self.assertEqual(continuation_node["failure"]["failure_type"], "PAGINATION_FAILED")
        self.assertEqual(continuation_node["diagnostics"]["pagination_error"], "next page returned 500")


if __name__ == "__main__":
    unittest.main()
