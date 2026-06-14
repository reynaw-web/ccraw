from __future__ import annotations

from io import BytesIO, StringIO
import json
import logging
import os
from pathlib import Path
import threading
import time
from unittest import mock
import sys
import unittest
from urllib import request as urllib_request


BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from provider import DockerReviewCrawlerProvider, ProviderConfig
from storage import RedisTaskRepository
from task_contract import build_task_from_scraper_response, normalize_task_create_payload
from urllib import error
import server as backend_server


REDIS_URL = os.getenv("PHASE7_TEST_REDIS_URL", "redis://127.0.0.1:6379/11")


class Phase7RawErrorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.normalized = normalize_task_create_payload(
            {
                "url": "https://example.com/products/desk-pro",
                "crawl_target": "product_and_reviews",
                "strategy_level": "L2",
                "review_mode": "count",
                "review_limit": 10,
            }
        )

    def test_provider_failure_raw_error_uses_unified_shape_and_preserves_native_message(self) -> None:
        provider = DockerReviewCrawlerProvider(
            ProviderConfig(
                mode="docker",
                api_base="http://127.0.0.1:8765",
                timeout_seconds=5,
                include_diagnostics=True,
                allow_browser_fallback=True,
                auto_start_docker_api=False,
            )
        )
        http_error = error.HTTPError(
            url="http://127.0.0.1:8765/extract-reviews",
            code=503,
            msg="Service Unavailable",
            hdrs=None,
            fp=BytesIO(b'{"error":"temporary outage"}'),
        )

        with mock.patch("provider.urllib_request.urlopen", side_effect=http_error):
            response = provider.run(self.normalized)

        raw_error = response["raw_errors"]
        self.assertEqual(raw_error["error_type"], "HTTPError")
        self.assertIn("Service Unavailable", raw_error["error_message"])
        self.assertEqual(raw_error["http_status"], 503)
        self.assertIn("temporary outage", raw_error["response_body_preview"])
        self.assertIn("HTTPError", raw_error["traceback_preview"])
        self.assertEqual(raw_error["source"], "provider.extract_reviews")
        self.assertRegex(raw_error["created_at"], r"^\d{4}-\d{2}-\d{2}T")

    def test_task_mapping_normalizes_legacy_raw_error_fields(self) -> None:
        task, _events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-0001",
            response={
                "success": False,
                "failure_type": "SCROLL_TRIGGER_MISSING",
                "strategy_used": "browser_render",
                "review_system": "Judge.me",
                "elapsed_ms": 1200,
                "product_url": self.normalized["url"],
                "reviews": [{"author": "A", "date": "2026-01-01", "rating": 5, "content": "Nice"}],
                "comments_count": 1,
                "raw_errors": {
                    "exception_type": "ScrollError",
                    "exception_message": "scroll threshold not reached",
                    "response_body_excerpt": "upstream scroll payload",
                    "traceback_excerpt": "Traceback excerpt",
                    "provider_stage": "review_continuation",
                },
                "diagnostics": {"stop_reason": "scroll_not_triggered"},
            },
            provider_mode="docker",
        )

        raw_error = task["raw_errors"]
        self.assertEqual(raw_error["error_type"], "ScrollError")
        self.assertEqual(raw_error["error_message"], "scroll threshold not reached")
        self.assertEqual(raw_error["response_body_preview"], "upstream scroll payload")
        self.assertEqual(raw_error["traceback_preview"], "Traceback excerpt")
        self.assertEqual(raw_error["source"], "provider.review_continuation")
        self.assertRegex(raw_error["created_at"], r"^\d{4}-\d{2}-\d{2}T")

    def test_unified_raw_error_round_trips_through_storage(self) -> None:
        task, events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-0001",
            response={
                "success": False,
                "failure_type": "DOCKER_PROVIDER_UNAVAILABLE",
                "strategy_used": "docker_provider_unavailable",
                "review_system": "unknown",
                "elapsed_ms": 0,
                "product_url": self.normalized["url"],
                "reviews": [],
                "comments_count": 0,
                "raw_errors": {
                    "error_type": "RuntimeError",
                    "error_message": "provider offline",
                    "http_status": None,
                    "response_body_preview": None,
                    "traceback_preview": "Traceback excerpt",
                    "source": "provider.extract_reviews",
                    "created_at": "2026-06-13T00:00:00Z",
                },
                "diagnostics": {"stop_reason": "provider_error"},
            },
            provider_mode="docker",
        )

        repo = RedisTaskRepository(REDIS_URL)
        repo.client.flushdb()
        repo.persist_task_bundle(task, events)
        restored = repo.get_task("task-0001")

        self.assertEqual(restored["raw_errors"]["error_type"], "RuntimeError")
        self.assertEqual(restored["raw_errors"]["error_message"], "provider offline")
        self.assertEqual(restored["raw_errors"]["source"], "provider.extract_reviews")


class Phase7StructuredLoggingTests(unittest.TestCase):
    def test_provider_call_logs_start_and_failure_as_structured_json(self) -> None:
        provider = DockerReviewCrawlerProvider(
            ProviderConfig(
                mode="docker",
                api_base="http://127.0.0.1:8765",
                auto_start_docker_api=False,
            )
        )

        with mock.patch("provider.urllib_request.urlopen", side_effect=RuntimeError("provider offline")):
            with self.assertLogs("review_crawler.provider", level="INFO") as captured:
                provider.run(
                    {
                        "url": "https://example.com/products/desk-pro",
                        "crawl_target": "product_and_reviews",
                        "strategy_level": "L2",
                        "review_mode": "count",
                        "debug_level": "standard",
                    }
                )

        joined = "\n".join(captured.output)
        self.assertIn("provider_call_started", joined)
        self.assertIn("provider_call_failed", joined)
        self.assertIn("provider offline", joined)

    def test_json_log_formatter_outputs_required_fields_without_full_traceback(self) -> None:
        import runtime_logging

        stream = StringIO()
        handler = logging.StreamHandler(stream)
        handler.setFormatter(runtime_logging.JsonLogFormatter())
        logger = logging.getLogger("phase7-formatter-test")
        logger.handlers = [handler]
        logger.propagate = False
        logger.setLevel(logging.INFO)

        runtime_logging.log_event(
            logger,
            logging.ERROR,
            "task_worker_failed",
            "worker failed",
            task_id="task-0001",
            error_type="RuntimeError",
            error_message="provider offline",
            traceback_preview="Traceback line 1\nTraceback line 2",
        )

        payload = json.loads(stream.getvalue())
        self.assertEqual(payload["level"], "ERROR")
        self.assertEqual(payload["logger"], "phase7-formatter-test")
        self.assertEqual(payload["event"], "task_worker_failed")
        self.assertEqual(payload["message"], "worker failed")
        self.assertEqual(payload["task_id"], "task-0001")
        self.assertEqual(payload["error_type"], "RuntimeError")
        self.assertNotIn("traceback_preview", payload)

    def test_task_creation_logs_task_created_with_correlation_fields(self) -> None:
        repo = RedisTaskRepository(REDIS_URL)
        repo.client.flushdb()
        store = backend_server.TaskStore(
            ProviderConfig(mode="docker", api_base="http://127.0.0.1:8765", auto_start_docker_api=False),
            redis_url=REDIS_URL,
        )

        with mock.patch.object(store.provider, "run", side_effect=RuntimeError("stop background")):
            with self.assertLogs("review_crawler.server", level="INFO") as captured:
                task = store.create_task(
                    {
                        "url": "https://example.com/products/desk-pro",
                        "crawl_target": "product_and_reviews",
                        "strategy_level": "L2",
                        "review_mode": "count",
                        "review_limit": 5,
                        "debug_level": "standard",
                    }
                )
                deadline = time.time() + 2
                while time.time() < deadline and len(captured.records) < 2:
                    time.sleep(0.05)

        joined = "\n".join(record.getMessage() for record in captured.records)
        self.assertIn("task_created", joined)
        self.assertIn(str(task["task_id"]), joined)
        self.assertIn("example-com", joined)
        self.assertIn("docker", joined)
        self.assertIn("task_worker_failed", joined)

    def test_request_lifecycle_logs_request_id_path_status_and_duration(self) -> None:
        class QuietReviewCrawlerHandler(backend_server.ReviewCrawlerHandler):
            def log_message(self, format: str, *args: object) -> None:  # pragma: no cover - test noise
                return

        httpd = backend_server.ThreadingHTTPServer(("127.0.0.1", 0), QuietReviewCrawlerHandler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        previous_store = backend_server.STORE
        backend_server.STORE = mock.Mock()
        backend_server.STORE.provider_config.mode = "docker"
        backend_server.STORE.provider_config.api_base = "http://127.0.0.1:8765"
        base = f"http://127.0.0.1:{httpd.server_address[1]}"
        try:
            with self.assertLogs("review_crawler.server", level="INFO") as captured:
                with urllib_request.urlopen(f"{base}/health", timeout=5) as response:
                    self.assertEqual(response.status, 200)
                    response.read()
                deadline = time.time() + 2
                while time.time() < deadline and len(captured.records) < 2:
                    time.sleep(0.05)
        finally:
            backend_server.STORE = previous_store
            httpd.shutdown()
            httpd.server_close()
            thread.join(timeout=5)

        messages = "\n".join(record.getMessage() for record in captured.records)
        self.assertIn("request_started", messages)
        self.assertIn("request_completed", messages)
        self.assertIn("/health", messages)
        self.assertIn("status=200", messages)
        self.assertIn("request_id=", messages)
        self.assertIn("duration_ms=", messages)

    def test_redis_write_failure_is_logged_and_rethrown(self) -> None:
        repo = RedisTaskRepository(REDIS_URL)
        task, events = build_task_from_scraper_response(
            normalize_task_create_payload(
                {
                    "url": "https://example.com/products/desk-pro",
                    "crawl_target": "product_and_reviews",
                    "strategy_level": "L2",
                    "review_mode": "count",
                    "review_limit": 5,
                }
            ),
            task_id="task-redis-failure",
            response={
                "success": False,
                "failure_type": "DOCKER_PROVIDER_UNAVAILABLE",
                "strategy_used": "docker_provider_unavailable",
                "review_system": "unknown",
                "elapsed_ms": 0,
                "product_url": "https://example.com/products/desk-pro",
                "reviews": [],
                "comments_count": 0,
                "raw_errors": {"error_type": "RuntimeError", "error_message": "provider offline"},
            },
            provider_mode="docker",
        )

        with mock.patch.object(repo.client, "pipeline", side_effect=RuntimeError("redis offline")):
            with self.assertLogs("review_crawler.storage", level="ERROR") as captured:
                with self.assertRaises(RuntimeError):
                    repo.persist_task_bundle(task, events)

        joined = "\n".join(record.getMessage() for record in captured.records)
        self.assertIn("redis_failure", joined)
        self.assertIn("persist_task_bundle", joined)
        self.assertIn("redis offline", joined)


if __name__ == "__main__":
    unittest.main()
