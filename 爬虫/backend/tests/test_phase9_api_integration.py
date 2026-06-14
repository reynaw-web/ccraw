from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import threading
import time
from urllib import error, request as urllib_request
import unittest


BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from provider import ProviderConfig
from storage import RedisTaskRepository
import server as backend_server


REDIS_URL = os.getenv("PHASE9_API_TEST_REDIS_URL", "redis://127.0.0.1:6379/9")


class QuietReviewCrawlerHandler(backend_server.ReviewCrawlerHandler):
    def log_message(self, format: str, *args: object) -> None:  # pragma: no cover - test noise suppression
        return


class Phase9ApiIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = RedisTaskRepository(REDIS_URL)
        self.repo.client.flushdb()
        self.previous_store = backend_server.STORE
        backend_server.STORE = backend_server.TaskStore(
            ProviderConfig(
                mode="docker",
                api_base="http://127.0.0.1:65530",
                auto_start_docker_api=False,
                timeout_seconds=0.2,
            ),
            redis_url=REDIS_URL,
        )

        self.backend_server = backend_server.ThreadingHTTPServer(("127.0.0.1", 0), QuietReviewCrawlerHandler)
        self.backend_thread = threading.Thread(target=self.backend_server.serve_forever, daemon=True)
        self.backend_thread.start()
        self.backend_base = f"http://127.0.0.1:{self.backend_server.server_address[1]}"

    def tearDown(self) -> None:
        self.backend_server.shutdown()
        self.backend_server.server_close()
        self.backend_thread.join(timeout=5)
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
        try:
            with urllib_request.urlopen(req, timeout=10) as response:
                raw = response.read().decode("utf-8")
                return response.status, json.loads(raw)
        except error.HTTPError as exc:
            raw = exc.read().decode("utf-8")
            return exc.code, json.loads(raw)

    def _wait_for_terminal_task(self, task_id: str) -> dict[str, object]:
        deadline = time.time() + 8
        while time.time() < deadline:
            status, task = self._request_json("GET", f"/review-crawler/tasks/{task_id}")
            self.assertEqual(status, 200)
            if task["status"] != "running":
                return task
            time.sleep(0.1)
        self.fail(f"task {task_id} did not finish")

    def test_health_and_missing_task_endpoints_return_json(self) -> None:
        health_status, health = self._request_json("GET", "/health")
        task_status, task = self._request_json("GET", "/review-crawler/tasks/missing-task")
        product_status, product = self._request_json("GET", "/review-crawler/tasks/missing-task/product")
        reviews_status, reviews = self._request_json("GET", "/review-crawler/tasks/missing-task/reviews")
        evidence_status, evidence = self._request_json("GET", "/review-crawler/tasks/missing-task/evidence")
        raw_status, raw = self._request_json("GET", "/review-crawler/tasks/missing-task/raw-errors")

        self.assertEqual(health_status, 200)
        self.assertEqual(health["status"], "ok")
        self.assertEqual(task_status, 404)
        self.assertEqual(product_status, 404)
        self.assertEqual(reviews_status, 404)
        self.assertEqual(evidence_status, 404)
        self.assertEqual(raw_status, 404)
        self.assertEqual(task["detail"], "not found")
        self.assertEqual(product["detail"], "not found")
        self.assertEqual(reviews["detail"], "not found")
        self.assertEqual(evidence["detail"], "not found")
        self.assertEqual(raw["detail"], "not found")

    def test_task_create_validation_errors_are_field_specific(self) -> None:
        status, payload = self._request_json("POST", "/review-crawler/tasks", {"url": "not-a-url"})

        self.assertEqual(status, 400)
        self.assertEqual(payload["field"], "url")
        self.assertIn("valid http", payload["detail"])

    def test_provider_unavailable_creates_visible_failed_task_without_success_claim(self) -> None:
        create_status, created = self._request_json(
            "POST",
            "/review-crawler/tasks",
            {
                "url": "https://example.com/products/desk-pro",
                "crawl_target": "product_and_reviews",
                "strategy_level": "auto",
                "review_mode": "count",
                "review_limit": 3,
                "debug_level": "standard",
            },
        )
        self.assertEqual(create_status, 201)
        task = self._wait_for_terminal_task(str(created["task_id"]))

        detail_status, detail = self._request_json("GET", f"/review-crawler/tasks/{created['task_id']}")
        raw_status, raw = self._request_json("GET", f"/review-crawler/tasks/{created['task_id']}/raw-errors")
        events_status, events = self._request_json("GET", f"/review-crawler/tasks/{created['task_id']}/events")

        self.assertEqual(detail_status, 200)
        self.assertEqual(raw_status, 200)
        self.assertEqual(events_status, 200)
        self.assertEqual(task["status"], "failed")
        self.assertEqual(detail["task_result_status"], "failed")
        self.assertEqual(detail["primary_failed_node_id"], "page_fetch")
        self.assertIn(detail["primary_failure_type"], {"DOCKER_PROVIDER_UNAVAILABLE", "TIMEOUT_OR_NETWORK_ERROR"})
        self.assertTrue(raw["raw_errors"]["error_message"])
        self.assertEqual(raw["failure_record"]["failed_node_id"], "page_fetch")
        self.assertEqual(events["events"][-1]["type"], "task_failed")


if __name__ == "__main__":
    unittest.main()
