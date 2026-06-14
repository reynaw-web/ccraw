from __future__ import annotations

from pathlib import Path
import sys
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scraper_runtime.fixtures import build_extract_reviews_response


class ScraperRuntimeFixtureTests(unittest.TestCase):
    def test_success_fixture_includes_phase4_product_evidence_shape(self) -> None:
        response = build_extract_reviews_response({"product_url": "https://example.com/products/desk-pro"})

        self.assertTrue(response["success"])
        self.assertEqual(response["product"]["title"].strip(), "Desk Pro Max")
        self.assertEqual(response["product_evidence"]["field_sources"]["title"], "jsonld")
        self.assertEqual(len(response["product_evidence"]["selector_hits"]), 30)
        self.assertEqual(response["product"]["material"], "Solid oak")
        self.assertEqual(response["product_evidence"]["ocr_backlog_fields"], ["assembly"])
        self.assertEqual(len(response["reviews"]), 10)

    def test_failure_fixture_includes_missing_title_and_raw_error(self) -> None:
        response = build_extract_reviews_response({"product_url": "https://example.com/products/missing-title"})

        self.assertEqual(response["failure_type"], "PRODUCT_DATA_EXTRACTION_FAILED")
        self.assertIn("title", response["product_evidence"]["missing_required_fields"])
        self.assertEqual(response["raw_errors"]["exception_type"], "ProductExtractionError")

    def test_continuation_failure_fixture_keeps_initial_reviews(self) -> None:
        response = build_extract_reviews_response({"product_url": "https://example.com/products/pagination-failure"})

        self.assertFalse(response["success"])
        self.assertEqual(response["failure_type"], "PAGINATION_FAILED")
        self.assertEqual(len(response["reviews"]), 2)
        self.assertEqual(response["raw_error_type"], "PaginationError")
        self.assertEqual(response["diagnostics"]["stop_reason"], "pagination_failed")
        self.assertEqual(response["diagnostics"]["pagination_error"], "next page returned 500")


if __name__ == "__main__":
    unittest.main()
