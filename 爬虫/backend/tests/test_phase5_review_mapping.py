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


class Phase5ReviewMappingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = RedisTaskRepository(REDIS_URL)
        self.repo.client.flushdb()
        self.normalized = normalize_task_create_payload(
            {
                "url": "https://example.com/products/desk-pro",
                "crawl_target": "product_and_reviews",
                "strategy_level": "L2",
                "review_mode": "count",
                "review_limit": 5,
            }
        )

    def _response_base(self) -> dict[str, object]:
        return {
            "success": True,
            "strategy_used": "api",
            "review_system": "custom",
            "elapsed_ms": 500,
            "product_url": self.normalized["url"],
            "product": {"title": "Desk Pro"},
        }

    def test_phase5_standardizes_review_fields_and_filters_non_product_reviews(self) -> None:
        response = {
            **self._response_base(),
            "reviews": [
                {
                    "id": "provider-1",
                    "raw_id": "raw-1",
                    "author": "  Alice  ",
                    "rating": "5",
                    "title": "  Great desk ",
                    "content": " <p>Very sturdy.</p> ",
                    "date": "Jun 1, 2026",
                    "variant": {"color": "Oak"},
                    "verified_purchase": "true",
                    "helpful_count": "7",
                    "media_urls": ["https://cdn.example.com/review-1.jpg"],
                    "image_bytes": "must-not-be-kept",
                    "source": "api",
                    "source_url": self.normalized["url"],
                    "source_api": "reviews-v1",
                    "source_dom": ".review[data-id='provider-1']",
                    "is_product_review": True,
                },
                {
                    "id": "brand-1",
                    "author": "Brand fan",
                    "rating": 5,
                    "content": "Great company overall",
                    "review_scope": "brand",
                    "is_product_review": False,
                    "source_url": "https://example.com/reviews",
                },
            ],
            "comments_count": 2,
            "diagnostics": {"stop_reason": "analysis_not_ready"},
        }

        task, events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-phase5-fields",
            response=response,
            provider_mode="docker",
        )
        self.repo.persist_task_bundle(task, events)
        restored = self.repo.get_task("task-phase5-fields")

        self.assertEqual(len(restored["reviews"]), 1)
        review = restored["reviews"][0]
        self.assertEqual(review["review_id"], "provider-1")
        self.assertEqual(review["raw_review_id"], "raw-1")
        self.assertEqual(review["author"], "Alice")
        self.assertEqual(review["rating"], 5.0)
        self.assertEqual(review["title"], "Great desk")
        self.assertEqual(review["content"], "Very sturdy.")
        self.assertEqual(review["date_raw"], "Jun 1, 2026")
        self.assertEqual(review["date_normalized"], "2026-06-01")
        self.assertEqual(review["date"], "2026-06-01")
        self.assertEqual(review["variant"], {"color": "Oak"})
        self.assertTrue(review["verified_purchase"])
        self.assertEqual(review["helpful_count"], 7)
        self.assertEqual(review["media_urls"], ["https://cdn.example.com/review-1.jpg"])
        self.assertEqual(review["media_count"], 1)
        self.assertTrue(review["is_product_review"])
        self.assertEqual(review["product_url"], self.normalized["url"])
        self.assertEqual(review["source_url"], self.normalized["url"])
        self.assertEqual(review["source_api"], "reviews-v1")
        self.assertEqual(review["source_dom"], ".review[data-id='provider-1']")
        self.assertNotIn("image_bytes", review)
        self.assertEqual(restored["review_completeness"]["captured_count"], 1)

    def test_phase5_dedupes_without_fabricating_review_ids(self) -> None:
        response = {
            **self._response_base(),
            "reviews": [
                {
                    "author": "Alice",
                    "date": "2026-06-01",
                    "rating": 5,
                    "content": "<p>Great desk</p>",
                    "source_api": "jsonld",
                    "source_url": self.normalized["url"],
                },
                {
                    "author": "Alice",
                    "date": "2026-06-01",
                    "rating": "5",
                    "content": " Review:   Great   desk ",
                    "source_api": "reviews-api",
                    "source_url": self.normalized["url"],
                },
                {
                    "author": "Bob",
                    "date": "2026-06-02",
                    "rating": 4,
                    "content": "",
                    "is_rating_only": True,
                    "source_api": "ratings-api",
                    "source_url": self.normalized["url"],
                    "source_dom": ".rating[data-offset='2']",
                },
                {
                    "author": "Bob",
                    "date": "2026-06-02",
                    "rating": 4,
                    "content": "",
                    "is_rating_only": True,
                    "source_api": "ratings-api",
                    "source_url": self.normalized["url"],
                    "source_dom": ".rating[data-offset='2']",
                },
            ],
            "comments_count": 4,
            "diagnostics": {"stop_reason": "analysis_not_ready"},
        }

        task, events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-phase5-dedupe",
            response=response,
            provider_mode="docker",
        )
        self.repo.persist_task_bundle(task, events)
        restored = self.repo.get_task("task-phase5-dedupe")

        self.assertEqual(len(restored["reviews"]), 2)
        self.assertIsNone(restored["reviews"][0]["review_id"])
        self.assertIsNone(restored["reviews"][0]["raw_review_id"])
        self.assertEqual(restored["reviews"][0]["normalized_content"], "great desk")
        self.assertTrue(restored["reviews"][1]["is_rating_only"])
        self.assertEqual(restored["review_completeness"]["captured_count"], 2)
        self.assertEqual(restored["review_completeness"]["deduped_count"], 2)
        self.assertEqual(restored["review_completeness"]["deduped_reviews"], 2)

    def test_phase5_dedupes_rating_only_reviews_by_title_when_ids_are_missing(self) -> None:
        response = {
            **self._response_base(),
            "reviews": [
                {
                    "author": "Alice",
                    "date": "2026-06-01",
                    "rating": 5,
                    "title": "Great desk",
                    "content": "",
                    "source_api": "reviewsio-api",
                    "source_url": "https://api.reviews.io/product/review?store=example&sku=DESK",
                },
                {
                    "author": "Bob",
                    "date": "2026-06-02",
                    "rating": 4,
                    "title": "Solid table",
                    "content": "",
                    "source_api": "reviewsio-api",
                    "source_url": "https://api.reviews.io/product/review?store=example&sku=DESK",
                },
            ],
            "comments_count": 2,
            "diagnostics": {"stop_reason": "analysis_not_ready"},
        }

        task, events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-phase5-rating-title-dedupe",
            response=response,
            provider_mode="docker",
        )
        self.repo.persist_task_bundle(task, events)
        restored = self.repo.get_task("task-phase5-rating-title-dedupe")

        self.assertEqual(len(restored["reviews"]), 2)
        self.assertEqual(restored["reviews"][0]["title"], "Great desk")
        self.assertEqual(restored["reviews"][1]["title"], "Solid table")
        self.assertEqual(restored["review_completeness"]["deduped_count"], 2)

    def test_phase5_unknown_completeness_does_not_default_to_full_crawl(self) -> None:
        response = {
            **self._response_base(),
            "reviews": [{"author": "A", "date": "2026-06-01", "rating": 5, "content": "Nice"}],
            "comments_count": 1,
            "diagnostics": {"stop_reason": "analysis_not_ready"},
        }

        task, _events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-phase5-unknown-completeness",
            response=response,
            provider_mode="docker",
        )

        completeness = task["review_completeness"]
        self.assertFalse(completeness["target_reached"])
        self.assertFalse(completeness["available_exhausted"])
        self.assertFalse(completeness["full_crawl_reached"])
        self.assertIsNone(completeness["declared_count"])
        self.assertEqual(completeness["captured_count"], 1)
        self.assertEqual(completeness["task_result_status"], "partial_blocked")

    def test_phase5_persists_pagination_completeness_signals(self) -> None:
        response = {
            **self._response_base(),
            "reviews": [
                {"author": "A", "date": "2026-06-01", "rating": 5, "content": "Nice"},
                {"author": "B", "date": "2026-06-02", "rating": 4, "content": "Solid"},
            ],
            "comments_count": 2,
            "diagnostics": {
                "stop_reason": "site_visible_reviews_exhausted",
                "page_claimed_review_count": 2,
                "pagination_detected": True,
                "pagination_attempts": 3,
                "pagination_successes": 2,
                "observed_page_numbers": [1, 2],
            },
        }

        task, events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-phase5-pagination-signals",
            response=response,
            provider_mode="docker",
        )
        self.repo.persist_task_bundle(task, events)
        restored = self.repo.get_task("task-phase5-pagination-signals")

        completeness = restored["review_completeness"]
        self.assertEqual(completeness["page_claimed_reviews"], 2)
        self.assertEqual(completeness["pagination_attempts"], 3)
        self.assertEqual(completeness["pagination_successes"], 2)
        self.assertEqual(completeness["full_crawl_evidence"]["pagination_successes"], 2)

    def test_phase5_time_mode_requires_boundary_or_exhaustion_evidence(self) -> None:
        normalized = normalize_task_create_payload(
            {
                "url": "https://example.com/products/desk-pro",
                "crawl_target": "product_and_reviews",
                "strategy_level": "L2",
                "review_mode": "time",
                "review_since": "2026-01-01",
            }
        )
        response = {
            **self._response_base(),
            "reviews": [{"author": "A", "date": "2026-06-01", "rating": 5, "content": "Nice"}],
            "comments_count": 1,
            "diagnostics": {"stop_reason": "analysis_not_ready"},
        }

        task, _events = build_task_from_scraper_response(
            normalized,
            task_id="task-phase5-time-unknown-completeness",
            response=response,
            provider_mode="docker",
        )

        completeness = task["review_completeness"]
        self.assertFalse(completeness["target_reached"])
        self.assertFalse(completeness["available_exhausted"])
        self.assertFalse(completeness["full_crawl_reached"])
        self.assertEqual(completeness["task_result_status"], "partial_blocked")

    def test_phase5_continuation_failure_is_partial_and_keeps_review_diagnostics(self) -> None:
        response = {
            **self._response_base(),
            "success": False,
            "failure_type": "PAGINATION_FAILED",
            "reviews": [
                {"author": "A", "date": "2026-06-01", "rating": 5, "content": "Nice"},
                {"author": "B", "date": "2026-06-02", "rating": 4, "content": "Solid"},
            ],
            "comments_count": 2,
            "raw_error_type": "PaginationError",
            "raw_error_message": "next page returned 500",
            "diagnostics": {
                "stop_reason": "pagination_failed",
                "pagination_detected": True,
                "observed_page_numbers": [1],
                "next_page_url": "https://example.com/products/desk-pro?page=2",
                "pagination_error": "next page returned 500",
            },
        }

        task, events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-phase5-pagination-failure",
            response=response,
            provider_mode="docker",
        )
        self.repo.persist_task_bundle(task, events)
        restored = self.repo.get_task("task-phase5-pagination-failure")
        continuation_node = next(node for node in restored["nodes"] if node["node_id"] == "review_continuation")

        self.assertEqual(restored["status"], "failed")
        self.assertEqual(restored["task_result_status"], "partial_blocked")
        self.assertEqual(restored["primary_failure_type"], "PAGINATION_FAILED")
        self.assertEqual(restored["primary_failed_node_id"], "review_continuation")
        self.assertEqual(len(restored["reviews"]), 2)
        self.assertFalse(restored["review_completeness"]["full_crawl_reached"])
        self.assertEqual(restored["review_completeness"]["stop_reason"], "pagination_failed")
        self.assertEqual(continuation_node["status"], "failed")
        self.assertEqual(continuation_node["failure"]["failure_type"], "PAGINATION_FAILED")
        self.assertEqual(continuation_node["diagnostics"]["pagination_error"], "next page returned 500")

    def test_phase5_incomplete_full_crawl_maps_to_review_continuation_partial_blocked(self) -> None:
        response = {
            **self._response_base(),
            "success": False,
            "failure_type": "INCOMPLETE_FULL_REVIEW_CRAWL",
            "task_result_status": "partial_blocked",
            "review_system": "Loox",
            "reviews": [
                {"author": "Mad S.", "date": "2026-10-12", "rating": 5, "content": "Quiet and stable."},
                {"author": "Grace A.", "date": "2026-09-24", "rating": 5, "content": "Really like it."},
            ],
            "comments_count": 2,
            "raw_errors": {
                "exception_type": "IncompleteFullReviewCrawl",
                "exception_message": "Loox continuation is visible but not fully implemented for this provider yet",
            },
            "diagnostics": {
                "stop_reason": "incomplete_full_review_crawl",
                "pagination_detected": True,
                "pagination_attempts": 1,
                "pagination_successes": 1,
                "page_claimed_review_count": 84,
                "load_more_selector": "#loadMore",
                "next_page_url": "https://loox.io/widget/ODC4W-aISR/reviews/9999704752412?h=1781048847280&total=84&limit=20&language=en&page=2",
            },
        }

        task, events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-phase5-incomplete-full-crawl",
            response=response,
            provider_mode="docker",
        )
        self.repo.persist_task_bundle(task, events)
        restored = self.repo.get_task("task-phase5-incomplete-full-crawl")
        continuation_node = next(node for node in restored["nodes"] if node["node_id"] == "review_continuation")

        self.assertEqual(restored["status"], "failed")
        self.assertEqual(restored["task_result_status"], "partial_blocked")
        self.assertEqual(restored["primary_failure_type"], "INCOMPLETE_FULL_REVIEW_CRAWL")
        self.assertEqual(restored["primary_failed_node_id"], "review_continuation")
        self.assertEqual(len(restored["reviews"]), 2)
        self.assertEqual(restored["review_completeness"]["captured_count"], 2)
        self.assertEqual(restored["review_completeness"]["page_claimed_reviews"], 84)
        self.assertFalse(restored["review_completeness"]["full_crawl_reached"])
        self.assertEqual(restored["review_completeness"]["stop_reason"], "incomplete_full_review_crawl")
        self.assertEqual(continuation_node["status"], "failed")
        self.assertEqual(continuation_node["failure"]["failure_type"], "INCOMPLETE_FULL_REVIEW_CRAWL")
        self.assertEqual(continuation_node["diagnostics"]["load_more_selector"], "#loadMore")
        self.assertIn("page=2", continuation_node["diagnostics"]["next_page_url"])


if __name__ == "__main__":
    unittest.main()
