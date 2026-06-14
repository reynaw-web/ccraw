from __future__ import annotations

from pathlib import Path
import sys
import unittest
from urllib.parse import parse_qs, urlparse


PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from unittest.mock import patch

from scraper_runtime.reviewsio_extractor import extract_reviewsio_context, fetch_reviewsio_reviews


class ReviewsIoExtractorTests(unittest.TestCase):
    def test_context_falls_back_to_product_url_slug_when_jsonld_name_is_missing(self) -> None:
        html = """
<html>
  <head>
    <script type="application/ld+json">
      {"@context":"https://schema.org","@type":"Product","sku":"White_Oak_SKU_1_SKU_6"}
    </script>
  </head>
  <body>
    <div data-widget-url="https://reviews.io/product-reviews/store/desktronic.de/White_Oak_SKU_1_SKU_6"></div>
  </body>
</html>
"""

        context = extract_reviewsio_context(
            html,
            product_url="https://desktronic.de/products/hohenverstellbarer-schreibtisch",
        )

        self.assertEqual(context["title"], "Hohenverstellbarer Schreibtisch")
        self.assertEqual(context["title_source"], "url_slug")

    def test_reviewsio_fetch_uses_numeric_id_when_review_id_field_is_missing(self) -> None:
        payload = {
            "reviews": {
                "data": [
                    {
                        "id": 101,
                        "review_id": "",
                        "reviewer": {"first_name": "Alice"},
                        "date_created": "2026-06-01T00:00:00.000000Z",
                        "rating": 5,
                        "title": "Great",
                        "comments": "First",
                    },
                    {
                        "id": 102,
                        "review_id": "",
                        "reviewer": {"first_name": "Bob"},
                        "date_created": "2026-06-02T00:00:00.000000Z",
                        "rating": 4,
                        "title": "Solid",
                        "comments": "Second",
                    },
                ]
            },
            "stats": {"count": 2},
        }

        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def read(self) -> bytes:
                import json

                return json.dumps(payload).encode("utf-8")

        with patch("scraper_runtime.reviewsio_extractor.urllib_request.urlopen", return_value=FakeResponse()):
            reviews, total = fetch_reviewsio_reviews("desktronic.de", "White_Oak_SKU_1_SKU_6", 10)

        self.assertEqual(total, 2)
        self.assertEqual(reviews[0]["raw_review_id"], "reviewsio-101")
        self.assertEqual(reviews[1]["raw_review_id"], "reviewsio-102")

    def test_reviewsio_fetch_does_not_create_placeholder_raw_id_when_id_is_absent(self) -> None:
        payload = {
            "reviews": {
                "data": [
                    {
                        "reviewer": {"first_name": "Alice"},
                        "date_created": "2026-06-01T00:00:00.000000Z",
                        "rating": 5,
                        "title": "Great",
                        "comments": "",
                    },
                    {
                        "reviewer": {"first_name": "Bob"},
                        "date_created": "2026-06-02T00:00:00.000000Z",
                        "rating": 4,
                        "title": "Solid",
                        "comments": "",
                    },
                ]
            },
            "stats": {"count": 2},
        }

        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def read(self) -> bytes:
                import json

                return json.dumps(payload).encode("utf-8")

        with patch("scraper_runtime.reviewsio_extractor.urllib_request.urlopen", return_value=FakeResponse()):
            reviews, total = fetch_reviewsio_reviews("desktronic.de", "White_Oak_SKU_1_SKU_6", 10)

        self.assertEqual(total, 2)
        self.assertEqual(reviews[0]["raw_review_id"], "")
        self.assertEqual(reviews[1]["raw_review_id"], "")

    def test_reviewsio_fetch_requests_target_page_size_and_maps_review_body(self) -> None:
        payload = {
            "reviews": {
                "current_page": 1,
                "data": [
                    {
                        "product_review_id": i,
                        "reviewer": {"first_name": f"User {i}"},
                        "date_created": "2026-06-01T00:00:00.000000Z",
                        "rating": 5,
                        "title": f"Title {i}",
                        "review": f"Body {i}",
                    }
                    for i in range(1, 21)
                ],
            },
            "stats": {"count": 2137},
        }
        requested_urls: list[str] = []

        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def read(self) -> bytes:
                import json

                return json.dumps(payload).encode("utf-8")

        def fake_urlopen(req, timeout=30):
            requested_urls.append(req.full_url)
            return FakeResponse()

        with patch("scraper_runtime.reviewsio_extractor.urllib_request.urlopen", side_effect=fake_urlopen):
            reviews, total = fetch_reviewsio_reviews("desktronic.de", "White_Oak_SKU_1_SKU_6", 20)

        query = parse_qs(urlparse(requested_urls[0]).query)
        self.assertEqual(query["per_page"], ["20"])
        self.assertEqual(query["page"], ["1"])
        self.assertEqual(total, 2137)
        self.assertEqual(len(reviews), 20)
        self.assertEqual(reviews[0]["content"], "Body 1")
        self.assertIn("per_page=20", reviews[0]["source_url"])


if __name__ == "__main__":
    unittest.main()
