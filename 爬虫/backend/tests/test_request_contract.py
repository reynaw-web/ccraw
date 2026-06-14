from __future__ import annotations

from pathlib import Path
import sys
import unittest


BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from task_contract import (
    TaskRequestValidationError,
    build_running_task,
    build_task_from_scraper_response,
    normalize_task_create_payload,
)
from provider import ProviderConfig, build_provider_request_payload


class NormalizeTaskCreatePayloadTests(unittest.TestCase):
    def test_normalizes_new_count_mode_payload(self) -> None:
        normalized = normalize_task_create_payload(
            {
                "url": "https://example.com/products/desk-pro",
                "crawl_target": "product_and_reviews",
                "strategy_level": "L2",
                "review_mode": "count",
                "review_limit": 12,
                "debug_level": "verbose",
            }
        )

        self.assertEqual(normalized["crawl_target"], "product_and_reviews")
        self.assertEqual(normalized["strategy_level"], "L2")
        self.assertEqual(normalized["review_mode"], "count")
        self.assertEqual(normalized["review_limit"], 12)
        self.assertEqual(normalized["collection_mode"], "fixed_count")
        self.assertEqual(normalized["max_reviews"], 12)
        self.assertEqual(normalized["debug_level"], "verbose")

    def test_legacy_payload_still_maps_to_count_mode(self) -> None:
        normalized = normalize_task_create_payload(
            {
                "url": "https://example.com/products/desk-pro",
                "collection_mode": "fixed_count",
                "max_reviews": 8,
            }
        )

        self.assertEqual(normalized["crawl_target"], "product_and_reviews")
        self.assertEqual(normalized["strategy_level"], "auto")
        self.assertEqual(normalized["review_mode"], "count")
        self.assertEqual(normalized["review_limit"], 8)
        self.assertEqual(normalized["collection_mode"], "fixed_count")
        self.assertEqual(normalized["max_reviews"], 8)

    def test_rejects_unknown_crawl_target(self) -> None:
        with self.assertRaises(TaskRequestValidationError) as context:
            normalize_task_create_payload(
                {
                    "url": "https://example.com/products/desk-pro",
                    "crawl_target": "catalog_discovery",
                }
            )

        self.assertEqual(context.exception.field, "crawl_target")

    def test_rejects_non_positive_review_limit_in_count_mode(self) -> None:
        with self.assertRaises(TaskRequestValidationError) as context:
            normalize_task_create_payload(
                {
                    "url": "https://example.com/products/desk-pro",
                    "review_mode": "count",
                    "review_limit": 0,
                }
            )

        self.assertEqual(context.exception.field, "review_limit")

    def test_rejects_review_limit_outside_count_mode(self) -> None:
        with self.assertRaises(TaskRequestValidationError) as context:
            normalize_task_create_payload(
                {
                    "url": "https://example.com/products/desk-pro",
                    "review_mode": "all",
                    "review_limit": 20,
                }
            )

        self.assertEqual(context.exception.field, "review_limit")

    def test_rejects_invalid_url(self) -> None:
        with self.assertRaises(TaskRequestValidationError) as context:
            normalize_task_create_payload({"url": "not-a-url"})

        self.assertEqual(context.exception.field, "url")

    def test_build_running_task_keeps_request_payload(self) -> None:
        normalized = normalize_task_create_payload(
            {
                "url": "https://example.com/products/desk-pro",
                "crawl_target": "product_and_reviews",
                "strategy_level": "L3",
                "review_mode": "time",
                "review_since": "2026-01-01",
                "review_until": "2026-01-31",
                "debug_level": "standard",
            }
        )

        task, _events = build_running_task(
            normalized,
            task_id="task-0001",
            provider_mode="docker",
        )

        self.assertEqual(task["request"], normalized)

    def test_build_final_task_keeps_request_payload(self) -> None:
        normalized = normalize_task_create_payload(
            {
                "url": "https://example.com/products/desk-pro",
                "crawl_target": "product_and_reviews",
                "strategy_level": "auto",
                "review_mode": "count",
                "review_limit": 12,
            }
        )

        task, _events = build_task_from_scraper_response(
            normalized,
            task_id="task-0001",
            response={
                "success": True,
                "failure_type": None,
                "strategy_used": "browser_render",
                "review_system": "Judge.me",
                "elapsed_ms": 1200,
                "product_url": normalized["url"],
                "comments_count": 1,
                "comments": [{"author": "A", "date": "2026-01-01", "rating": 5, "content": "Nice"}],
                "diagnostics": {"stop_reason": "target_reached"},
            },
            provider_mode="docker",
        )

        self.assertEqual(task["request"], normalized)

    def test_build_provider_payload_includes_new_contract_fields(self) -> None:
        normalized = normalize_task_create_payload(
            {
                "url": "https://example.com/products/desk-pro",
                "crawl_target": "reviews_only",
                "strategy_level": "L4",
                "review_mode": "time",
                "review_since": "2026-01-01",
                "review_until": "2026-01-31",
                "debug_level": "verbose",
            }
        )

        payload = build_provider_request_payload(
            normalized,
            ProviderConfig(mode="docker"),
        )

        self.assertEqual(payload["product_url"], normalized["url"])
        self.assertEqual(payload["crawl_target"], "reviews_only")
        self.assertEqual(payload["strategy_level"], "L4")
        self.assertEqual(payload["review_mode"], "time")
        self.assertEqual(payload["review_since"], "2026-01-01")
        self.assertEqual(payload["review_until"], "2026-01-31")
        self.assertEqual(payload["debug_level"], "verbose")
        self.assertTrue(payload["accept_rating_only"])
        self.assertTrue(payload["include_diagnostics"])
        self.assertEqual(payload["timeout_seconds"], 45.0)
        self.assertTrue(payload["allow_browser_fallback"])


if __name__ == "__main__":
    unittest.main()
