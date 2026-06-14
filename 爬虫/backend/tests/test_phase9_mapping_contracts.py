from __future__ import annotations

from pathlib import Path
import sys
import unittest


BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from task_contract import build_task_from_scraper_response, normalize_task_create_payload


class Phase9PureMappingContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.normalized = normalize_task_create_payload(
            {
                "url": "https://example.com/products/desk-pro",
                "crawl_target": "product_and_reviews",
                "strategy_level": "auto",
                "review_mode": "count",
                "review_limit": 5,
                "target_acceptance": "available_exhausted",
            }
        )

    def test_success_available_exhausted_mapping_is_deterministic(self) -> None:
        task, events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-phase9-success",
            response={
                "success": True,
                "task_result_status": "success_available_exhausted",
                "strategy_used": "real_review_api",
                "review_system": "RealReviewAPI",
                "elapsed_ms": 900,
                "product_url": self.normalized["url"],
                "product": {
                    "title": "Desk Pro",
                    "brand": "Example",
                    "price": "399.95",
                    "currency": "usd",
                    "availability": "in stock",
                    "sku": "DESK-PRO",
                    "description": "A standing desk.",
                    "breadcrumbs": ["Office", "Desks"],
                    "variants": [{"id": "black"}],
                    "specs": {"width": "120cm"},
                },
                "product_evidence": {
                    "field_sources": {"title": "jsonld", "price": "jsonld"},
                    "confidence": 0.91,
                },
                "reviews": [
                    {"author": "A", "date": "2026-01-01", "rating": 5, "content": "Works well", "raw_review_id": "r-1"},
                    {"author": "B", "date": "2026-01-02", "rating": 4, "content": "Stable", "raw_review_id": "r-2"},
                ],
                "comments_count": 2,
                "diagnostics": {
                    "available_exhausted": True,
                    "stop_reason": "site_visible_reviews_exhausted",
                    "page_claimed_review_count": 2,
                    "intercepted_api_urls": ["https://example.com/reviews"],
                    "product_id": "p-100",
                },
            },
            provider_mode="docker",
            created_at="2026-06-13T00:00:00Z",
        )

        self.assertEqual(task["status"], "success")
        self.assertEqual(task["task_result_status"], "success_available_exhausted")
        self.assertEqual(task["product"]["currency"], "USD")
        self.assertEqual(task["product"]["review_count"], 2)
        self.assertEqual(task["product_evidence"]["field_sources"]["title"], "jsonld")
        self.assertEqual(task["review_completeness"]["captured_count"], 2)
        self.assertTrue(task["review_completeness"]["available_exhausted"])
        self.assertTrue(task["review_completeness"]["full_crawl_reached"])
        self.assertEqual(task["request_fulfillment"]["task_result_status"], "success_available_exhausted")
        self.assertIsNone(task["failure_record"])
        self.assertEqual(events[-1]["type"], "task_completed")

    def test_phase10_task_response_exposes_strategy_object_for_frontend(self) -> None:
        task, _events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-phase10-strategy",
            response={
                "success": True,
                "task_result_status": "success_target_reached",
                "strategy_used": "real_review_api",
                "review_system": "RealReviewAPI",
                "elapsed_ms": 900,
                "product_url": self.normalized["url"],
                "product": {"title": "Desk Pro"},
                "reviews": [
                    {"author": "A", "date": "2026-01-01", "rating": 5, "content": "Works well", "raw_review_id": "r-1"},
                    {"author": "B", "date": "2026-01-02", "rating": 4, "content": "Stable", "raw_review_id": "r-2"},
                    {"author": "C", "date": "2026-01-03", "rating": 5, "content": "Good", "raw_review_id": "r-3"},
                    {"author": "D", "date": "2026-01-04", "rating": 5, "content": "Solid", "raw_review_id": "r-4"},
                    {"author": "E", "date": "2026-01-05", "rating": 4, "content": "Fine", "raw_review_id": "r-5"},
                ],
                "comments_count": 5,
                "diagnostics": {"stop_reason": "target_reached"},
            },
            provider_mode="docker",
            created_at="2026-06-13T00:00:00Z",
        )

        self.assertEqual(
            task["strategy"],
            {
                "strategy_level": "auto",
                "strategy_used": "real_review_api",
                "provider_mode": "docker",
                "crawl_target": "product_and_reviews",
                "review_mode": "count",
                "target_acceptance": "available_exhausted",
            },
        )

    def test_product_extraction_failure_maps_node_raw_error_and_failure_record(self) -> None:
        task, events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-phase9-product-failure",
            response={
                "success": False,
                "strategy_used": "real_dom_extraction",
                "review_system": "unknown",
                "elapsed_ms": 800,
                "product_url": self.normalized["url"],
                "product": {"brand": "Example"},
                "product_evidence": {"field_sources": {"brand": "jsonld"}, "missing_fields": ["title"]},
                "reviews": [],
                "comments_count": 0,
                "raw_errors": {
                    "exception_type": "ProductExtractionError",
                    "exception_message": "title was not found",
                    "provider_stage": "product_data_extraction",
                },
                "diagnostics": {"stop_reason": "product_data_extraction_failed"},
            },
            provider_mode="docker",
            created_at="2026-06-13T00:00:00Z",
        )

        self.assertEqual(task["status"], "failed")
        self.assertEqual(task["task_result_status"], "failed")
        self.assertEqual(task["primary_failure_type"], "PRODUCT_DATA_EXTRACTION_FAILED")
        self.assertEqual(task["primary_failed_node_id"], "product_data_extraction")
        self.assertIn("title", task["product_evidence"]["missing_required_fields"])
        self.assertIn("title", task["raw_errors"]["product_missing_required_fields"])
        self.assertEqual(task["failure_record"]["failure_type"], "PRODUCT_DATA_EXTRACTION_FAILED")
        product_node = next(node for node in task["nodes"] if node["node_id"] == "product_data_extraction")
        self.assertEqual(product_node["status"], "failed")
        self.assertEqual(product_node["failure"]["failure_type"], "PRODUCT_DATA_EXTRACTION_FAILED")
        self.assertEqual(events[-1]["type"], "task_failed")

    def test_review_continuation_failure_with_reviews_maps_partial_blocked(self) -> None:
        task, _events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-phase9-continuation-failure",
            response={
                "success": False,
                "failure_type": "PAGINATION_FAILED",
                "strategy_used": "real_review_api",
                "review_system": "Loox",
                "elapsed_ms": 1200,
                "product_url": self.normalized["url"],
                "product": {"title": "Desk Pro"},
                "reviews": [{"author": "A", "date": "2026-01-01", "rating": 5, "content": "Works", "raw_review_id": "r-1"}],
                "comments_count": 1,
                "raw_errors": {
                    "exception_type": "PaginationError",
                    "exception_message": "next page returned 500",
                    "provider_stage": "review_continuation",
                    "http_status": 500,
                },
                "diagnostics": {
                    "stop_reason": "pagination_failed",
                    "pagination_error": "next page returned 500",
                    "next_page_url": "https://example.com/reviews?page=2",
                    "pagination_param_keys": ["page"],
                },
            },
            provider_mode="docker",
            created_at="2026-06-13T00:00:00Z",
        )

        self.assertEqual(task["status"], "failed")
        self.assertEqual(task["task_result_status"], "partial_blocked")
        self.assertEqual(task["primary_failure_type"], "PAGINATION_FAILED")
        self.assertEqual(task["primary_failed_node_id"], "review_continuation")
        self.assertEqual(task["raw_errors"]["error_type"], "PaginationError")
        self.assertEqual(task["raw_errors"]["source"], "provider.review_continuation")
        self.assertEqual(task["failure_record"]["captured_count"], 1)
        self.assertFalse(task["review_completeness"]["full_crawl_reached"])
        continuation = next(node for node in task["nodes"] if node["node_id"] == "review_continuation")
        self.assertEqual(continuation["status"], "failed")
        self.assertEqual(continuation["diagnostics"]["pagination_error"], "next page returned 500")

    def test_phase10_3_full_crawl_requires_auditable_exhaustion_evidence(self) -> None:
        task, _events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-phase10-3-weak-full-crawl-evidence",
            response={
                "success": True,
                "task_result_status": "success_available_exhausted",
                "strategy_used": "real_review_api",
                "review_system": "UnknownReviewAPI",
                "elapsed_ms": 900,
                "product_url": self.normalized["url"],
                "product": {"title": "Desk Pro"},
                "reviews": [
                    {"author": "A", "date": "2026-01-01", "rating": 5, "content": "Works well", "raw_review_id": "r-1"},
                ],
                "comments_count": 1,
                "diagnostics": {
                    "available_exhausted": True,
                    "full_crawl_reached": True,
                    "stop_reason": "analysis_not_ready",
                },
            },
            provider_mode="docker",
            created_at="2026-06-13T00:00:00Z",
        )

        self.assertEqual(task["task_result_status"], "partial_blocked")
        self.assertFalse(task["review_completeness"]["available_exhausted"])
        self.assertFalse(task["review_completeness"]["full_crawl_reached"])
        self.assertEqual(task["review_completeness"]["stop_reason"], "insufficient_full_crawl_evidence")

    def test_partial_blocked_without_failure_maps_to_partial_success(self) -> None:
        task, events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-partial-success-with-data",
            response={
                "success": True,
                "task_result_status": "partial_blocked",
                "strategy_used": "reviewsio_api",
                "review_system": "Reviews.io",
                "elapsed_ms": 1200,
                "product_url": self.normalized["url"],
                "product": {
                    "title": "Desk Pro",
                    "description": "A standing desk.",
                    "sku": "DESK-PRO",
                    "specs": {"width": "120cm"},
                },
                "reviews": [
                    {"author": "A", "date": "2026-01-01", "rating": 5, "title": "Works well", "content": "", "raw_review_id": "r-1"},
                    {"author": "B", "date": "2026-01-02", "rating": 4, "title": "Stable", "content": "", "raw_review_id": "r-2"},
                ],
                "comments_count": 2,
                "diagnostics": {
                    "stop_reason": "insufficient_full_crawl_evidence",
                    "source_api": "reviewsio-api",
                    "total_reviews": 42,
                },
            },
            provider_mode="docker",
            created_at="2026-06-13T00:00:00Z",
        )

        self.assertEqual(task["task_result_status"], "partial_blocked")
        self.assertEqual(task["status"], "partial_success")
        self.assertIsNone(task["primary_failure_type"])
        self.assertEqual([node["node_id"] for node in task["nodes"] if node["status"] == "failed"], [])
        self.assertIsNone(task["failure_record"])
        self.assertEqual(events[-1]["type"], "task_completed")

    def test_invalid_task_request_validation_is_specific(self) -> None:
        with self.assertRaisesRegex(ValueError, "url must be a valid http"):
            normalize_task_create_payload({"url": "not-a-url"})

        with self.assertRaisesRegex(ValueError, "review_limit is only allowed"):
            normalize_task_create_payload(
                {
                    "url": "https://example.com/products/desk-pro",
                    "review_mode": "all",
                    "review_limit": 10,
                }
            )


if __name__ == "__main__":
    unittest.main()
