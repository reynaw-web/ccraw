from __future__ import annotations

from io import BytesIO
import os
from pathlib import Path
from unittest import mock
import sys
import unittest


BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from provider import DockerReviewCrawlerProvider, ProviderConfig
from storage import RedisTaskRepository
from task_contract import build_task_from_scraper_response, normalize_task_create_payload
from urllib import error


REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/15")


class Phase2ProviderContractsTests(unittest.TestCase):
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

    def test_provider_http_failure_preserves_raw_error_contract(self) -> None:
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

        self.assertEqual(response["failure_type"], "DOCKER_PROVIDER_UNAVAILABLE")
        self.assertEqual(response["raw_errors"]["http_status"], 503)
        self.assertIn("temporary outage", response["raw_errors"]["response_body_excerpt"])
        self.assertEqual(response["raw_errors"]["exception_type"], "HTTPError")
        self.assertEqual(response["failure_record"]["failure_type"], "DOCKER_PROVIDER_UNAVAILABLE")
        self.assertEqual(response["failure_record"]["strategy_level"], "L2")

    def test_task_exposes_phase2_provider_response_contract(self) -> None:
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
                "product": {
                    "title": "Desk Pro",
                    "brand": "Example",
                    "price": 499,
                    "currency": "EUR",
                    "availability": "in_stock",
                },
                "product_evidence": {
                    "field_sources": {"title": "jsonld", "price": "dom"},
                    "missing_fields": ["sku"],
                    "confidence": 0.82,
                },
                "reviews": [{"author": "A", "date": "2026-01-01", "rating": 5, "content": "Nice"}] * 3,
                "comments_count": 3,
                "request_fulfillment": {
                    "target_reached": False,
                    "available_exhausted": False,
                    "limit_cap_applied": True,
                    "target_count": 10,
                },
                "raw_errors": {
                    "exception_type": "ScrollError",
                    "exception_message": "scroll threshold not reached",
                },
                "diagnostics": {
                    "stop_reason": "scroll_not_triggered",
                    "review_count_hint": 24,
                    "node_diagnostics": {
                        "review_continuation": {"scroll_attempts": 4}
                    },
                },
            },
            provider_mode="docker",
        )

        self.assertEqual(task["strategy_used"], "browser_render")
        self.assertEqual(task["review_system"], "Judge.me")
        self.assertEqual(len(task["reviews"]), 3)
        self.assertEqual(task["request_fulfillment"]["target_count"], 10)
        self.assertTrue(task["request_fulfillment"]["limit_cap_applied"])
        self.assertEqual(task["raw_errors"]["exception_type"], "ScrollError")
        self.assertEqual(task["failure_record"]["failure_type"], "SCROLL_TRIGGER_MISSING")

    def test_provider_supplied_review_completeness_and_status_are_preserved(self) -> None:
        task, _events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-0002",
            response={
                "success": False,
                "failure_type": "SCROLL_TRIGGER_MISSING",
                "task_result_status": "partial_blocked",
                "strategy_used": "browser_render",
                "review_system": "Judge.me",
                "elapsed_ms": 900,
                "product_url": self.normalized["url"],
                "comments_count": 2,
                "reviews": [{"author": "A", "date": "2026-01-01", "rating": 5, "content": "Nice"}] * 2,
                "review_completeness": {
                    "partial_reason": "provider supplied partial reason",
                    "task_result_status": "partial_blocked",
                    "available_exhausted": False,
                },
                "diagnostics": {"stop_reason": "scroll_not_triggered"},
            },
            provider_mode="docker",
        )

        self.assertEqual(task["task_result_status"], "partial_blocked")
        self.assertEqual(task["review_completeness"]["partial_reason"], "provider supplied partial reason")
        self.assertEqual(task["reviews"][0]["author"], "A")

    def test_phase2_provider_fields_are_persisted_and_restored(self) -> None:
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
                    "exception_type": "RuntimeError",
                    "exception_message": "provider offline",
                },
                "diagnostics": {
                    "stop_reason": "provider_error",
                },
            },
            provider_mode="docker",
        )

        repo = RedisTaskRepository(REDIS_URL)
        repo.client.flushdb()
        repo.persist_task_bundle(task, events)
        restored = repo.get_task("task-0001")

        self.assertEqual(restored["raw_errors"]["exception_type"], "RuntimeError")
        self.assertEqual(restored["failure_record"]["failure_type"], "DOCKER_PROVIDER_UNAVAILABLE")
        self.assertEqual(restored["reviews"], [])


if __name__ == "__main__":
    unittest.main()
