from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
import threading
import time
from urllib import error, request as urllib_request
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


REDIS_URL = os.getenv("PHASE6_HTTP_TEST_REDIS_URL", "redis://127.0.0.1:6379/12")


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


class Phase6HttpApiTests(unittest.TestCase):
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
        try:
            with urllib_request.urlopen(req, timeout=10) as response:
                raw = response.read().decode("utf-8")
                return response.status, json.loads(raw)
        except error.HTTPError as exc:
            raw = exc.read().decode("utf-8")
            return exc.code, json.loads(raw)

    def _wait_for_task(self, task_id: str) -> dict[str, object]:
        deadline = time.time() + 8
        while time.time() < deadline:
            status, task = self._request_json("GET", f"/review-crawler/tasks/{task_id}")
            self.assertEqual(status, 200)
            if task["status"] != "running":
                return task
            time.sleep(0.1)
        self.fail(f"task {task_id} did not finish")

    def _create_finished_task(self, url_suffix: str = "desk-pro") -> dict[str, object]:
        status, created = self._request_json(
            "POST",
            "/review-crawler/tasks",
            {
                "url": f"https://example.com/products/{url_suffix}",
                "crawl_target": "product_and_reviews",
                "strategy_level": "L2",
                "review_mode": "count",
                "review_limit": 5,
                "debug_level": "standard",
            },
        )

        self.assertEqual(status, 201)
        return self._wait_for_task(str(created["task_id"]))

    def test_product_endpoint_returns_product_and_evidence_summary(self) -> None:
        task = self._create_finished_task()

        status, product = self._request_json("GET", f"/review-crawler/tasks/{task['task_id']}/product")

        self.assertEqual(status, 200)
        self.assertEqual(product["task_id"], task["task_id"])
        self.assertEqual(product["status"], task["status"])
        self.assertEqual(product["product"]["title"], "Desk Pro Max")
        self.assertEqual(product["product_evidence"]["field_sources"]["title"], "jsonld")
        self.assertEqual(product["product_evidence"]["confidence"], 0.86)
        self.assertEqual(product["product"]["material"], "Solid oak")
        self.assertEqual(product["product_evidence"]["ocr_backlog_fields"], ["assembly"])
        self.assertIn("assembly", product["product_evidence"]["missing_fields"])

    def test_product_endpoint_expresses_product_failure(self) -> None:
        task = self._create_finished_task("phase4-failure")

        status, product = self._request_json("GET", f"/review-crawler/tasks/{task['task_id']}/product")

        self.assertEqual(status, 200)
        self.assertEqual(product["status"], "failed")
        self.assertEqual(product["primary_failed_node_id"], "product_data_extraction")
        self.assertIn("title", product["product_evidence"]["missing_required_fields"])
        self.assertEqual(product["product_evidence"]["failure_category"], "missing_required_fields")
        self.assertEqual(product["product_evidence"]["failure_fields"], ["title"])

    def test_reviews_endpoint_returns_paginated_reviews_and_completeness(self) -> None:
        task = self._create_finished_task()

        status, first_page = self._request_json("GET", f"/review-crawler/tasks/{task['task_id']}/reviews?limit=4")
        status2, second_page = self._request_json(
            "GET",
            f"/review-crawler/tasks/{task['task_id']}/reviews?cursor={first_page['next_cursor']}&limit=4",
        )

        self.assertEqual(status, 200)
        self.assertEqual(status2, 200)
        self.assertEqual(first_page["returned_count"], 4)
        self.assertEqual(first_page["total_count"], 10)
        self.assertTrue(first_page["has_more"])
        self.assertEqual(first_page["next_cursor"], 4)
        self.assertEqual(second_page["cursor"], 4)
        self.assertEqual(second_page["returned_count"], 4)
        self.assertEqual(first_page["review_completeness"]["target_reached"], True)
        self.assertEqual(first_page["review_completeness"]["available_exhausted"], False)
        self.assertIsNone(first_page["review_completeness"]["partial_reason"])

    def test_evidence_and_raw_errors_endpoints_return_structured_diagnostics(self) -> None:
        task = self._create_finished_task("pagination-failure")

        evidence_status, evidence = self._request_json("GET", f"/review-crawler/tasks/{task['task_id']}/evidence")
        raw_status, raw_errors = self._request_json("GET", f"/review-crawler/tasks/{task['task_id']}/raw-errors")

        self.assertEqual(evidence_status, 200)
        self.assertEqual(evidence["task_id"], task["task_id"])
        self.assertEqual(evidence["product_evidence"], task["product_evidence"])
        self.assertEqual(evidence["review_evidence"]["review_completeness"]["partial_reason"], "pagination_failed")
        continuation = next(node for node in evidence["node_evidence"] if node["node_id"] == "review_continuation")
        self.assertEqual(continuation["diagnostics"]["pagination_error"], "next page returned 500")

        self.assertEqual(raw_status, 200)
        self.assertEqual(raw_errors["task_id"], task["task_id"])
        self.assertEqual(raw_errors["raw_errors"]["exception_type"], "PaginationError")
        self.assertEqual(raw_errors["raw_errors"]["exception_message"], "next page returned 500")
        self.assertEqual(raw_errors["failure_record"]["failure_type"], "PAGINATION_FAILED")

    def test_phase6_endpoints_return_json_404_for_unknown_task(self) -> None:
        for suffix in ["product", "reviews", "evidence", "raw-errors"]:
            with self.subTest(suffix=suffix):
                status, payload = self._request_json("GET", f"/review-crawler/tasks/missing-task/{suffix}")

                self.assertEqual(status, 404)
                self.assertEqual(payload["detail"], "not found")

    def test_reviews_endpoint_returns_json_400_for_invalid_pagination(self) -> None:
        task = self._create_finished_task()

        status, payload = self._request_json("GET", f"/review-crawler/tasks/{task['task_id']}/reviews?limit=not-a-number")

        self.assertEqual(status, 400)
        self.assertEqual(payload["field"], "limit")


if __name__ == "__main__":
    unittest.main()
