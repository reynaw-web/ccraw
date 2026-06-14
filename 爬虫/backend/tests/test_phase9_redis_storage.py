from __future__ import annotations

from pathlib import Path
import json
import os
import sys
import unittest


BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from storage import FAILED_TASK_TTL_SECONDS, RUNNING_TASK_TTL_SECONDS, SUCCESS_TASK_TTL_SECONDS, RedisTaskRepository
from task_contract import build_running_task, build_task_from_scraper_response, normalize_task_create_payload


REDIS_URL = os.getenv("PHASE9_STORAGE_TEST_REDIS_URL", "redis://127.0.0.1:6379/10")


class Phase9RedisStorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = RedisTaskRepository(REDIS_URL)
        self.repo.client.flushdb()
        self.normalized = normalize_task_create_payload(
            {
                "url": "https://example.com/products/desk-pro",
                "crawl_target": "product_and_reviews",
                "strategy_level": "auto",
                "review_mode": "count",
                "review_limit": 3,
            }
        )

    def tearDown(self) -> None:
        self.repo.client.flushdb()

    def test_task_product_reviews_raw_error_failure_and_strategy_round_trip(self) -> None:
        task, events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-phase9-storage",
            response={
                "success": False,
                "failure_type": "LOAD_MORE_FAILED",
                "strategy_used": "button_load_more",
                "review_system": "Judge.me",
                "elapsed_ms": 1300,
                "product_url": self.normalized["url"],
                "product": {
                    "title": "Desk Pro",
                    "brand": "Example",
                    "price": 499,
                    "currency": "EUR",
                    "availability": "in_stock",
                    "sku": "DESK-PRO",
                },
                "product_evidence": {"field_sources": {"title": "jsonld"}, "confidence": 0.85},
                "reviews": [
                    {"author": "A", "date": "2026-01-01", "rating": 5, "content": "Nice", "raw_review_id": "r-1"},
                    {
                        "author": "B",
                        "date": "2026-01-02",
                        "rating": 4,
                        "content": "",
                        "is_rating_only": True,
                        "source_api": "reviews-api",
                        "source_url": self.normalized["url"],
                    },
                ],
                "comments_count": 2,
                "raw_errors": {
                    "exception_type": "LoadMoreError",
                    "exception_message": "load more button disappeared",
                    "provider_stage": "review_continuation",
                },
                "diagnostics": {
                    "stop_reason": "load_more_failed",
                    "load_more_selector": "#load-more",
                    "load_more_error": "button disappeared",
                    "intercepted_api_urls": ["https://example.com/reviews"],
                },
            },
            provider_mode="docker",
        )

        self.repo.persist_task_bundle(task, events)
        restored = self.repo.get_task("task-phase9-storage")
        reviews_page = self.repo.get_reviews("task-phase9-storage", cursor=0, limit=10)
        raw_hash = self.repo.client.hgetall("task:task-phase9-storage")

        self.assertEqual(restored["strategy_used"], "button_load_more")
        self.assertEqual(
            restored["strategy"],
            {
                "strategy_level": "auto",
                "strategy_used": "button_load_more",
                "provider_mode": "docker",
                "crawl_target": "product_and_reviews",
                "review_mode": "count",
                "target_acceptance": "available_exhausted",
            },
        )
        self.assertEqual(restored["request"]["strategy_level"], "auto")
        self.assertEqual(restored["product"]["title"], "Desk Pro")
        self.assertEqual(restored["product_evidence"]["confidence"], 0.85)
        self.assertEqual(restored["failure_record"]["failure_type"], "LOAD_MORE_FAILED")
        self.assertEqual(restored["raw_errors"]["error_type"], "LoadMoreError")
        self.assertEqual(restored["status"], "failed")
        self.assertEqual(restored["task_result_status"], "partial_blocked")
        self.assertEqual(reviews_page["total"], 2)
        self.assertTrue(reviews_page["reviews"][1]["is_rating_only"])
        self.assertEqual(raw_hash["strategy_level"], "auto")
        self.assertEqual(raw_hash["strategy_used"], "button_load_more")
        self.assertEqual(json.loads(raw_hash["strategy_json"])["provider_mode"], "docker")

    def test_legacy_partial_blocked_with_reviews_reads_as_partial_success(self) -> None:
        task, events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-phase9-legacy-partial-success",
            response={
                "success": True,
                "task_result_status": "partial_blocked",
                "strategy_used": "reviewsio_api",
                "review_system": "Reviews.io",
                "elapsed_ms": 900,
                "product_url": self.normalized["url"],
                "product": {"title": "Desk Pro", "color": "black"},
                "reviews": [
                    {"author": "A", "date": "2026-01-01", "rating": 5, "content": "Nice"},
                    {"author": "B", "date": "2026-01-02", "rating": 4, "content": "Solid"},
                ],
                "comments_count": 2,
                "diagnostics": {"stop_reason": "insufficient_full_crawl_evidence", "total_reviews": 1641},
            },
            provider_mode="docker",
        )
        self.repo.persist_task_bundle(task, events)
        self.repo.client.execute_command("HSET", "task:task-phase9-legacy-partial-success", "status", "failed")

        restored = self.repo.get_task("task-phase9-legacy-partial-success")
        listed = self.repo.list_tasks(limit=1)[0]
        site = self.repo.get_site(task["site_id"])

        self.assertEqual(restored["status"], "partial_success")
        self.assertEqual(restored["task_result_status"], "partial_blocked")
        self.assertIsNone(restored["primary_failure_type"])
        self.assertEqual(listed["status"], "partial_success")
        self.assertEqual(site["latest_status"], "partial_success")
        self.assertEqual(site["task_counts"]["partial_success"], 1)
        self.assertNotIn("success", site["task_counts"])

    def test_running_and_terminal_ttl_policy_switches_by_status(self) -> None:
        running_task, running_events = build_running_task(self.normalized, task_id="task-phase9-running", provider_mode="docker")
        self.repo.persist_task_bundle(running_task, running_events)

        success_task, success_events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-phase9-success",
            response={
                "success": True,
                "task_result_status": "success_target_reached",
                "strategy_used": "api",
                "review_system": "custom",
                "elapsed_ms": 300,
                "product_url": self.normalized["url"],
                "reviews": [{"author": "A", "date": "2026-01-01", "rating": 5, "content": "Nice"}] * 3,
                "comments_count": 3,
                "diagnostics": {"stop_reason": "target_reached"},
            },
            provider_mode="docker",
        )
        self.repo.persist_task_bundle(success_task, success_events)

        failed_task, failed_events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-phase9-failed",
            response={
                "success": False,
                "failure_type": "DOCKER_PROVIDER_UNAVAILABLE",
                "strategy_used": "docker_provider_unavailable",
                "review_system": "unknown",
                "elapsed_ms": 0,
                "product_url": self.normalized["url"],
                "reviews": [],
                "comments_count": 0,
                "raw_errors": {"exception_type": "RuntimeError", "exception_message": "provider offline"},
                "diagnostics": {"stop_reason": "provider_error"},
            },
            provider_mode="docker",
        )
        self.repo.persist_task_bundle(failed_task, failed_events)

        self.assertLessEqual(self.repo.client.ttl("task:task-phase9-running"), RUNNING_TASK_TTL_SECONDS)
        self.assertGreaterEqual(self.repo.client.ttl("task:task-phase9-running"), RUNNING_TASK_TTL_SECONDS - 60)
        self.assertLessEqual(self.repo.client.ttl("task:task-phase9-success"), SUCCESS_TASK_TTL_SECONDS)
        self.assertGreaterEqual(self.repo.client.ttl("task:task-phase9-success"), SUCCESS_TASK_TTL_SECONDS - 60)
        self.assertLessEqual(self.repo.client.ttl("task:task-phase9-failed"), FAILED_TASK_TTL_SECONDS)
        self.assertGreaterEqual(self.repo.client.ttl("task:task-phase9-failed"), FAILED_TASK_TTL_SECONDS - 60)

    def test_unavailable_redis_exposes_native_error_without_fallback_repository(self) -> None:
        repo = RedisTaskRepository("redis://127.0.0.1:6399/10")
        task, events = build_running_task(self.normalized, task_id="task-phase9-redis-offline", provider_mode="docker")

        with self.assertRaises(OSError):
            repo.persist_task_bundle(task, events)

    def test_persist_task_bundle_round_trips_with_official_redis_client(self) -> None:
        task, events = build_running_task(self.normalized, task_id="task-phase9-official-redis", provider_mode="docker")
        task["status"] = "success"
        task["task_result_status"] = "success_target_reached"
        task["completeness"]["captured_reviews"] = 1
        task["request_fulfillment"]["captured_count"] = 1
        task["reviews"] = [{"author": "A", "date": "2026-01-01", "rating": 5, "content": "Nice"}]
        task["comments"] = task["reviews"]
        task["comments_preview"] = task["reviews"]

        self.repo.persist_task_bundle(task, events)
        restored = self.repo.get_task("task-phase9-official-redis")

        self.assertIsNotNone(restored)
        self.assertEqual(restored["status"], "success")
        self.assertEqual(restored["task_result_status"], "success_target_reached")
        self.assertEqual(restored["completeness"]["captured_reviews"], 1)
        self.assertEqual(restored["reviews"][0]["author"], "A")


if __name__ == "__main__":
    unittest.main()
