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


class Phase4ProductMappingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = RedisTaskRepository(REDIS_URL)
        self.repo.client.flushdb()
        self.normalized = normalize_task_create_payload(
            {
                "url": "https://example.com/products/desk-pro",
                "crawl_target": "product_and_reviews",
                "strategy_level": "L2",
                "review_mode": "count",
                "review_limit": 10,
            }
        )

    def test_phase4_standardizes_product_fields_and_product_evidence(self) -> None:
        task, _events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-phase4-001",
            response={
                "success": True,
                "strategy_used": "browser_render",
                "review_system": "Judge.me",
                "elapsed_ms": 900,
                "product_url": self.normalized["url"],
                "product": {
                    "title": "  Desk Pro Max  ",
                    "brand": " Example  ",
                    "price": "499.90",
                    "currency": " eur ",
                    "original_price": "599.90",
                    "discount": "17%",
                    "availability": " InStock ",
                    "rating": "4.8",
                    "review_count": "42",
                    "sku": "  DP-001 ",
                    "product_id": "  prod-001 ",
                    "variants": [{"name": "Color", "value": "Oak"}],
                    "specs": {"material": "Oak"},
                    "features": ["Quiet lift", "Memory control"],
                    "description": "  A sturdy desk. ",
                    "breadcrumbs": ["Home", "Desks"],
                    "image_urls": ["https://cdn.example.com/p1.jpg"],
                    "legacy_material": "oak-solid",
                },
                "product_evidence": {
                    "field_sources": {"title": "jsonld", "price": "dom", "sku": "hydration"},
                    "confidence": "0.86",
                    "jsonld": {"name": "Desk Pro Max", "offers": {"price": "499.90"}},
                    "hydration_data": {"product": {"id": "prod-001", "sku": "DP-001"}},
                    "selector_hits": [{"selector": ".product-title"} for _ in range(30)],
                    "api_response": {"items": [{"id": idx, "title": f"Desk {idx}"} for idx in range(25)]},
                },
                "reviews": [{"author": "A", "date": "2026-01-01", "rating": 5, "content": "Nice"}] * 10,
                "comments_count": 10,
                "diagnostics": {"stop_reason": "target_reached"},
            },
            provider_mode="docker",
        )

        self.assertEqual(task["product"]["title"], "Desk Pro Max")
        self.assertEqual(task["product"]["brand"], "Example")
        self.assertEqual(task["product"]["price"], 499.9)
        self.assertEqual(task["product"]["currency"], "EUR")
        self.assertEqual(task["product"]["original_price"], 599.9)
        self.assertEqual(task["product"]["discount"], 17.0)
        self.assertEqual(task["product"]["availability"], "instock")
        self.assertEqual(task["product"]["rating"], 4.8)
        self.assertEqual(task["product"]["review_count"], 42)
        self.assertEqual(task["product"]["sku"], "DP-001")
        self.assertEqual(task["product"]["product_id"], "prod-001")
        self.assertEqual(task["product"]["features"], ["Quiet lift", "Memory control"])
        self.assertNotIn("image_urls", task["product"])

        self.assertTrue(task["product_evidence"]["has_product_images"])
        self.assertEqual(task["product_evidence"]["confidence"], 0.86)
        self.assertIn("legacy_material", task["product_evidence"]["raw_product_fields"])
        self.assertIn("jsonld_summary", task["product_evidence"])

    def test_phase10_product_missing_fields_cover_first_round_contract(self) -> None:
        task, _events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-phase10-product-missing-fields",
            response={
                "success": True,
                "strategy_used": "browser_render",
                "review_system": "Judge.me",
                "elapsed_ms": 900,
                "product_url": self.normalized["url"],
                "product": {
                    "title": "Desk Pro Max",
                    "brand": "Example",
                    "price": "499.90",
                    "currency": "EUR",
                    "availability": "InStock",
                    "rating": "4.8",
                    "review_count": "42",
                    "sku": "DP-001",
                },
                "reviews": [{"author": "A", "date": "2026-01-01", "rating": 5, "content": "Nice"}],
                "comments_count": 1,
                "diagnostics": {"stop_reason": "site_visible_reviews_exhausted"},
            },
            provider_mode="docker",
        )

        self.assertEqual(task["product"]["variants"], [])
        self.assertEqual(task["product"]["specs"], {})
        self.assertEqual(task["product"]["features"], [])
        self.assertIsNone(task["product"]["description"])
        self.assertEqual(task["product"]["breadcrumbs"], [])
        self.assertIn("variants", task["product_evidence"]["missing_fields"])
        self.assertIn("specs", task["product_evidence"]["missing_fields"])
        self.assertIn("features", task["product_evidence"]["missing_fields"])
        self.assertIn("description", task["product_evidence"]["missing_fields"])
        self.assertIn("breadcrumbs", task["product_evidence"]["missing_fields"])
        self.assertIn("hydration_summary", task["product_evidence"])
        self.assertIn("selector_hits_summary", task["product_evidence"])
        self.assertIn("api_response_summary", task["product_evidence"])
        self.assertFalse(task["product_evidence"]["selector_hits_truncated"])
        self.assertFalse(task["product_evidence"]["api_response_truncated"])

    def test_phase10_2_product_enhancement_fields_evidence_and_image_ocr_backlog(self) -> None:
        task, events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-phase10-2-product-enhancement",
            response={
                "success": True,
                "strategy_used": "browser_render",
                "review_system": "Judge.me",
                "elapsed_ms": 900,
                "product_url": self.normalized["url"],
                "product": {
                    "title": "Desk Pro Max",
                    "brand": "Example",
                    "price": "499.90",
                    "currency": "EUR",
                    "availability": "InStock",
                    "rating": "4.8",
                    "review_count": "42",
                    "sku": "DP-001",
                    "color": "Oak",
                    "material": "Solid oak",
                    "dimensions": {"width": "140cm", "depth": "70cm"},
                    "weight": "32 kg",
                    "category": "Standing desks",
                    "canonical_url": "https://example.com/products/desk-pro",
                },
                "product_evidence": {
                    "field_sources": {"material": "spec_table", "dimensions": "detail_image"},
                    "product_detail_image_only": True,
                    "image_only_fields": ["dimensions", "assembly"],
                    "ocr_backlog_fields": ["dimensions", "assembly"],
                    "selector_hits": [{"selector": ".spec-table"}],
                },
                "reviews": [{"author": "A", "date": "2026-01-01", "rating": 5, "content": "Nice"}],
                "comments_count": 1,
                "diagnostics": {"stop_reason": "site_visible_reviews_exhausted"},
            },
            provider_mode="docker",
        )

        self.repo.persist_task_bundle(task, events)
        restored = self.repo.get_task("task-phase10-2-product-enhancement")

        self.assertEqual(restored["product"]["material"], "Solid oak")
        self.assertEqual(restored["product"]["dimensions"], {"width": "140cm", "depth": "70cm"})
        self.assertEqual(restored["product"]["weight"], "32 kg")
        self.assertEqual(restored["product"]["category"], "Standing desks")
        self.assertEqual(restored["product"]["canonical_url"], "https://example.com/products/desk-pro")
        self.assertNotIn("image_urls", restored["product"])
        self.assertTrue(restored["product_evidence"]["product_detail_image_only"])
        self.assertEqual(restored["product_evidence"]["image_only_fields"], ["dimensions", "assembly"])
        self.assertEqual(restored["product_evidence"]["ocr_backlog_fields"], ["dimensions", "assembly"])
        self.assertIn("assembly", restored["product_evidence"]["missing_fields"])
        self.assertEqual(restored["product_evidence"]["field_sources"]["dimensions"], "detail_image")

    def test_phase4_missing_title_forces_product_extraction_failure(self) -> None:
        task, _events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-phase4-002",
            response={
                "success": True,
                "failure_type": "LOW_REVIEW_COUNT",
                "strategy_used": "browser_render",
                "review_system": "Judge.me",
                "elapsed_ms": 1100,
                "product_url": self.normalized["url"],
                "product": {
                    "brand": "Example",
                    "price": 499,
                    "currency": "EUR",
                    "availability": "in_stock",
                },
                "reviews": [{"author": "A", "date": "2026-01-01", "rating": 5, "content": "Nice"}] * 3,
                "comments_count": 3,
                "diagnostics": {"stop_reason": "site_visible_reviews_exhausted"},
            },
            provider_mode="docker",
        )

        self.assertEqual(task["primary_failure_type"], "PRODUCT_DATA_EXTRACTION_FAILED")
        self.assertEqual(task["primary_failed_node_id"], "product_data_extraction")
        self.assertEqual(task["status"], "failed")
        self.assertEqual(task["task_result_status"], "failed")
        self.assertEqual(task["failure_record"]["failure_type"], "PRODUCT_DATA_EXTRACTION_FAILED")
        self.assertEqual(task["nodes"][4]["node_id"], "product_data_extraction")
        self.assertEqual(task["nodes"][4]["status"], "failed")
        self.assertIn("title", task["product_evidence"]["missing_required_fields"])
        self.assertIn("title", task["raw_errors"]["product_missing_required_fields"])
        self.assertEqual(task["product_evidence"]["failure_category"], "missing_required_fields")
        self.assertEqual(task["product_evidence"]["failure_fields"], ["title"])

    def test_phase4_product_fields_and_evidence_round_trip_via_storage(self) -> None:
        task, events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-phase4-003",
            response={
                "success": True,
                "task_result_status": "success_target_reached",
                "strategy_used": "browser_render",
                "review_system": "Judge.me",
                "elapsed_ms": 950,
                "product_url": self.normalized["url"],
                "product": {
                    "title": "Desk Pro Max",
                    "brand": "Example",
                    "price": "499.90",
                    "currency": "EUR",
                    "original_price": "599.90",
                    "discount": "17%",
                    "availability": "in_stock",
                    "rating": "4.8",
                    "review_count": "42",
                    "sku": "DP-001",
                    "product_id": "prod-001",
                },
                "product_evidence": {
                    "field_sources": {"title": "jsonld"},
                    "jsonld": {"name": "Desk Pro Max"},
                    "selector_hits": [{"selector": ".product-title"} for _ in range(30)],
                    "api_response": {"items": [{"id": idx} for idx in range(25)]},
                },
                "reviews": [{"author": "A", "date": "2026-01-01", "rating": 5, "content": "Nice"}] * 2,
                "comments_count": 2,
                "diagnostics": {"stop_reason": "target_reached"},
            },
            provider_mode="docker",
        )

        self.repo.persist_task_bundle(task, events)
        restored = self.repo.get_task("task-phase4-003")

        self.assertEqual(restored["product"]["original_price"], 599.9)
        self.assertEqual(restored["product"]["discount"], 17.0)
        self.assertEqual(restored["product"]["product_id"], "prod-001")
        self.assertIn("jsonld_summary", restored["product_evidence"])
        self.assertTrue(restored["product_evidence"]["selector_hits_truncated"])
        self.assertTrue(restored["product_evidence"]["api_response_truncated"])


if __name__ == "__main__":
    unittest.main()
