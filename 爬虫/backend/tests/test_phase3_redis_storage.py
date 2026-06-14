from __future__ import annotations

import os
from pathlib import Path
import json
import sys
import unittest


BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from storage import RedisTaskRepository
from provider import ProviderConfig
from server import TaskStore
from task_contract import build_running_task, build_task_from_scraper_response, normalize_task_create_payload


REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/15")


class RedisStoragePhase3Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = RedisTaskRepository(REDIS_URL)
        self.repo.client.flushdb()
        self.normalized = normalize_task_create_payload(
            {
                "url": "https://example.com/products/desk-pro",
                "crawl_target": "product_and_reviews",
                "strategy_level": "auto",
                "review_mode": "count",
                "review_limit": 10,
            }
        )

    def test_running_task_writes_task_hash_indexes_and_ttl(self) -> None:
        task, events = build_running_task(self.normalized, task_id="task-0001", provider_mode="docker")

        self.repo.persist_task_bundle(task, events)

        task_hash = self.repo.client.hgetall("task:task-0001")
        self.assertEqual(task_hash["status"], "running")
        self.assertEqual(json.loads(task_hash["request_json"])["review_limit"], 10)
        self.assertTrue(self.repo.client.zscore("recent:tasks", "task-0001"))
        self.assertTrue(self.repo.client.zscore(f"site:{task['site_id']}:tasks", "task-0001"))
        self.assertGreaterEqual(self.repo.client.ttl("task:task-0001"), 23 * 60 * 60)

    def test_final_task_rebuilds_product_evidence_failure_and_events(self) -> None:
        task, events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-0002",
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
                "reviews": [
                    {"author": "A", "date": "2026-01-01", "rating": 5, "content": "Nice", "raw_review_id": "r-1"},
                    {"author": "B", "date": "2026-01-02", "rating": 4, "content": "Solid", "raw_review_id": "r-2"},
                ],
                "comments_count": 2,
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
                "diagnostics": {"stop_reason": "scroll_not_triggered"},
            },
            provider_mode="docker",
        )

        self.repo.persist_task_bundle(task, events)
        restored = self.repo.get_task("task-0002")

        self.assertEqual(self.repo.client.hget("task:task-0002:product", "title"), "Desk Pro")
        self.assertIn("sku", json.loads(self.repo.client.hget("task:task-0002:evidence", "missing_fields")))
        self.assertEqual(self.repo.client.hget("task:task-0002:failure", "failure_type"), "SCROLL_TRIGGER_MISSING")
        self.assertEqual(len(self.repo.client.lrange("task:task-0002:reviews", 0, -1)), 2)
        self.assertGreater(len(self.repo.client.xrange("task:task-0002:events")), 0)
        self.assertEqual(restored["product"]["title"], "Desk Pro")
        self.assertIn("sku", restored["product_evidence"]["missing_fields"])
        self.assertEqual(restored["failure_record"]["failure_type"], "SCROLL_TRIGGER_MISSING")

    def test_reviews_are_deduped_rating_only_and_cursor_limited(self) -> None:
        task, events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-0003",
            response={
                "success": True,
                "strategy_used": "api",
                "review_system": "custom",
                "elapsed_ms": 500,
                "product_url": self.normalized["url"],
                "reviews": [
                    {
                        "author": "A",
                        "date": "2026-01-01",
                        "rating": 5,
                        "content": "",
                        "is_rating_only": True,
                        "source_url": "https://example.com/products/desk-pro",
                        "source_page": 1,
                        "source_api": "reviews-api",
                        "raw_review_id": "r-1",
                    },
                    {
                        "author": "A",
                        "date": "2026-01-01",
                        "rating": 5,
                        "content": "",
                        "is_rating_only": True,
                        "source_url": "https://example.com/products/desk-pro",
                        "source_page": 1,
                        "source_api": "jsonld",
                        "raw_review_id": "r-1",
                    },
                    {
                        "author": "B",
                        "date": "2026-01-02",
                        "rating": 4,
                        "content": "Solid",
                        "source_api": "reviews-api",
                        "raw_review_id": "r-2",
                    },
                ],
                "comments_count": 3,
                "diagnostics": {"stop_reason": "target_reached"},
            },
            provider_mode="docker",
        )

        self.repo.persist_task_bundle(task, events)

        restored = self.repo.get_task("task-0003")
        first_page = self.repo.get_reviews("task-0003", cursor=0, limit=1)
        second_page = self.repo.get_reviews("task-0003", cursor=1, limit=10)

        self.assertEqual(len(restored["reviews"]), 2)
        self.assertEqual(restored["review_completeness"]["captured_count"], 2)
        self.assertEqual(restored["review_completeness"]["deduped_count"], 2)
        self.assertEqual(restored["review_completeness"]["duplicate_reviews_removed"], 1)
        self.assertTrue(restored["reviews"][0]["is_rating_only"])
        self.assertEqual(restored["reviews"][0]["source_api"], "reviews-api")
        self.assertEqual(first_page["next_cursor"], 1)
        self.assertEqual(first_page["reviews"][0]["raw_review_id"], "r-1")
        self.assertIsNone(second_page["next_cursor"])
        self.assertEqual(second_page["reviews"][0]["raw_review_id"], "r-2")

    def test_status_site_indexes_and_terminal_ttl_are_readable(self) -> None:
        task, events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-0004",
            response={
                "success": True,
                "strategy_used": "api",
                "review_system": "custom",
                "elapsed_ms": 500,
                "product_url": self.normalized["url"],
                "reviews": [{"author": "A", "date": "2026-01-01", "rating": 5, "content": "Nice"}] * 10,
                "comments_count": 10,
                "diagnostics": {"stop_reason": "target_reached"},
            },
            provider_mode="docker",
        )

        self.repo.persist_task_bundle(task, events)

        self.assertIn("task-0004", [item["task_id"] for item in self.repo.list_tasks(limit=5)])
        self.assertIn("task-0004", [item["task_id"] for item in self.repo.list_tasks(site_id=task["site_id"], limit=5)])
        self.assertIn("task-0004", [item["task_id"] for item in self.repo.list_tasks(status=task["task_result_status"], limit=5)])
        self.assertGreaterEqual(self.repo.client.ttl("task:task-0004"), 29 * 24 * 60 * 60)

    def test_task_store_starts_with_empty_redis_and_no_task_event_read_cache(self) -> None:
        self.repo.client.flushdb()

        store = TaskStore(
            ProviderConfig(
                mode="docker",
                auto_start_docker_api=False,
            )
        )

        self.assertEqual(store.repository.count_tasks(), 0)
        self.assertFalse(hasattr(store, "_tasks"))
        self.assertFalse(hasattr(store, "_events"))

    def test_bad_redis_configuration_exposes_connection_error(self) -> None:
        with self.assertRaises(OSError):
            TaskStore(
                ProviderConfig(
                    mode="docker",
                    auto_start_docker_api=False,
                ),
                redis_url="redis://127.0.0.1:6399/15",
            )


if __name__ == "__main__":
    unittest.main()
