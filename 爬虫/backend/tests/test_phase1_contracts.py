from __future__ import annotations

import os
from pathlib import Path
import sys
import unittest


BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from storage import RedisTaskRepository
from task_contract import build_task_from_scraper_response, normalize_task_create_payload


REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/15")


class Phase1ContractsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.normalized = normalize_task_create_payload(
            {
                "url": "https://example.com/products/desk-pro",
                "crawl_target": "product_and_reviews",
                "strategy_level": "auto",
                "review_mode": "count",
                "review_limit": 10,
            }
        )

    def test_task_exposes_product_and_product_evidence_contract(self) -> None:
        task, _events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-0001",
            response={
                "success": True,
                "failure_type": None,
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
                "comments_count": 10,
                "comments": [{"author": "A", "date": "2026-01-01", "rating": 5, "content": "Nice"}] * 10,
                "diagnostics": {
                    "stop_reason": "target_reached",
                    "product_field_sources": {
                        "title": "jsonld",
                        "price": "dom",
                    },
                },
            },
            provider_mode="docker",
        )

        self.assertEqual(task["product"]["title"], "Desk Pro")
        self.assertIn("sku", task["product_evidence"]["missing_fields"])
        self.assertEqual(task["product_evidence"]["field_sources"]["title"], "jsonld")

    def test_product_data_extraction_failure_maps_to_product_node(self) -> None:
        task, _events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-0001",
            response={
                "success": False,
                "failure_type": "PRODUCT_DATA_EXTRACTION_FAILED",
                "strategy_used": "browser_render",
                "review_system": "Judge.me",
                "elapsed_ms": 1200,
                "product_url": self.normalized["url"],
                "comments_count": 0,
                "comments": [],
                "diagnostics": {"stop_reason": "product_data_extraction_failed"},
            },
            provider_mode="docker",
        )

        self.assertEqual(task["primary_failed_node_id"], "product_data_extraction")
        self.assertEqual(task["task_result_status"], "failed")

    def test_task_result_status_machine_covers_all_phase1_states(self) -> None:
        fixtures = [
            (
                "success_target_reached",
                {
                    "success": True,
                    "failure_type": None,
                    "strategy_used": "browser_render",
                    "review_system": "Judge.me",
                    "elapsed_ms": 1200,
                    "product_url": self.normalized["url"],
                    "comments_count": 10,
                    "comments": [{"author": "A", "date": "2026-01-01", "rating": 5, "content": "Nice"}] * 10,
                    "diagnostics": {"stop_reason": "target_reached", "review_count_hint": 25},
                },
            ),
            (
                "success_available_exhausted",
                {
                    "success": False,
                    "failure_type": "LOW_REVIEW_COUNT",
                    "strategy_used": "browser_render",
                    "review_system": "Judge.me",
                    "elapsed_ms": 1200,
                    "product_url": self.normalized["url"],
                    "comments_count": 6,
                    "comments": [{"author": "A", "date": "2026-01-01", "rating": 5, "content": "Nice"}] * 6,
                    "diagnostics": {"stop_reason": "site_visible_reviews_exhausted", "review_count_hint": 6},
                },
            ),
            (
                "no_product_reviews",
                {
                    "success": False,
                    "failure_type": "NO_PRODUCT_REVIEWS_AVAILABLE",
                    "strategy_used": "static_html",
                    "review_system": "Shopify",
                    "elapsed_ms": 800,
                    "product_url": self.normalized["url"],
                    "comments_count": 0,
                    "comments": [],
                    "diagnostics": {"stop_reason": "page_has_no_reviews"},
                },
            ),
            (
                "partial_blocked",
                {
                    "success": False,
                    "failure_type": "SCROLL_TRIGGER_MISSING",
                    "strategy_used": "browser_render",
                    "review_system": "Custom",
                    "elapsed_ms": 1500,
                    "product_url": self.normalized["url"],
                    "comments_count": 3,
                    "comments": [{"author": "A", "date": "2026-01-01", "rating": 5, "content": "Nice"}] * 3,
                    "diagnostics": {"stop_reason": "scroll_not_triggered", "review_count_hint": 24},
                },
            ),
            (
                "failed",
                {
                    "success": False,
                    "failure_type": "REVIEW_SYSTEM_NOT_DETECTED",
                    "strategy_used": "browser_render",
                    "review_system": "unknown",
                    "elapsed_ms": 800,
                    "product_url": self.normalized["url"],
                    "comments_count": 0,
                    "comments": [],
                    "diagnostics": {"stop_reason": "review_system_not_detected"},
                },
            ),
        ]

        for expected_status, response in fixtures:
            with self.subTest(expected_status=expected_status):
                task, _events = build_task_from_scraper_response(
                    self.normalized,
                    task_id=f"task-{expected_status}",
                    response=response,
                    provider_mode="docker",
                )
                self.assertEqual(task["task_result_status"], expected_status)
                self.assertEqual(task["review_completeness"]["task_result_status"], expected_status)

    def test_review_completeness_is_persisted_and_restored(self) -> None:
        task, events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-0001",
            response={
                "success": False,
                "failure_type": "LOW_REVIEW_COUNT",
                "strategy_used": "browser_render",
                "review_system": "Judge.me",
                "elapsed_ms": 1200,
                "product_url": self.normalized["url"],
                "comments_count": 6,
                "comments": [{"author": "A", "date": "2026-01-01", "rating": 5, "content": "Nice"}] * 6,
                "diagnostics": {"stop_reason": "site_visible_reviews_exhausted", "review_count_hint": 6},
            },
            provider_mode="docker",
        )

        repo = RedisTaskRepository(REDIS_URL)
        repo.client.flushdb()
        repo.persist_task_bundle(task, events)
        restored = repo.get_task("task-0001")

        self.assertEqual(restored["task_result_status"], "success_available_exhausted")
        self.assertTrue(restored["review_completeness"]["available_exhausted"])
        self.assertIn("product", restored)


if __name__ == "__main__":
    unittest.main()
