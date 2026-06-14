from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib import request as urllib_request
from urllib.parse import parse_qs, urlparse
import json
import os
import sys
import threading
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scraper_runtime.real_extractor import _dedupe_variants
from scraper_runtime.server import ScraperRuntimeHandler


class QuietScraperRuntimeHandler(ScraperRuntimeHandler):
    def log_message(self, format: str, *args: object) -> None:  # pragma: no cover - test noise suppression
        return


class ProductVariantCleanupTests(unittest.TestCase):
    def test_dedupe_variants_filters_default_numeric_option_noise(self) -> None:
        variants = _dedupe_variants(
            [
                {"name": "Option", "value": "1"},
                {"name": "Option", "value": "20"},
                {"name": "Option 1", "value": "Eiche"},
                {"name": "Maße", "value": "160 x 80 cm"},
            ]
        )

        self.assertNotIn({"name": "Option", "value": "1"}, variants)
        self.assertNotIn({"name": "Option", "value": "20"}, variants)
        self.assertIn({"name": "Option 1", "value": "Eiche"}, variants)
        self.assertIn({"name": "Maße", "value": "160 x 80 cm"}, variants)


    def test_dedupe_variants_cleans_option_availability_notice_noise(self) -> None:
        variants = _dedupe_variants(
            [
                {"name": "Kombination nicht verfuegbar. Bitte angepasste Auswahl beachten Tischplatte", "value": "Eiche"},
                {"name": "Kombination nicht verfuegbar. Bitte angepasste Auswahl beachten Tischplatte", "value": "percent"},
                {"name": "Plattenform", "value": "rund"},
            ]
        )

        self.assertIn({"name": "Tischplatte", "value": "Eiche"}, variants)
        self.assertIn({"name": "Plattenform", "value": "rund"}, variants)
        self.assertNotIn(
            {"name": "Kombination nicht verfuegbar. Bitte angepasste Auswahl beachten Tischplatte", "value": "Eiche"},
            variants,
        )
        self.assertNotIn({"name": "Tischplatte", "value": "percent"}, variants)

    def test_dedupe_variants_filters_trailing_label_fragment_values(self) -> None:
        variants = _dedupe_variants(
            [
                {"name": "Plattenform", "value": "rund"},
                {"name": "Plattenform", "value": "rund Ohne Tischplatte:"},
                {"name": "Tischplatte", "value": "Limited: Midnight Black"},
            ]
        )

        self.assertIn({"name": "Plattenform", "value": "rund"}, variants)
        self.assertIn({"name": "Tischplatte", "value": "Limited: Midnight Black"}, variants)
        self.assertNotIn({"name": "Plattenform", "value": "rund Ohne Tischplatte:"}, variants)


class FeziboShapeHTTPHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, format: str, *args: object) -> None:  # pragma: no cover - test noise suppression
        return

    def _send_text(self, body: str, *, content_type: str = "text/html; charset=utf-8", status: int = 200) -> None:
        payload = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _send_json(self, payload: dict[str, object], *, status: int = 200) -> None:
        self._send_text(json.dumps(payload, ensure_ascii=False), content_type="application/json", status=status)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path.startswith("/products/"):
            self._send_text(_fezibo_product_html())
            return
        if parsed.path == "/ugc/products/review/de/list":
            params = parse_qs(parsed.query)
            product_id = params.get("productId", [""])[0]
            page = int(params.get("page", ["1"])[0])
            page_reviews = _fezibo_reviews_page(page) if product_id == "151" else []
            self._send_json(
                {
                    "code": 0,
                    "msg": "ok",
                    "data": {
                        "overview": {
                            "overallRatings": "4.88",
                            "ratingsCount": 12,
                            "oneStarRatingsCount": 0,
                            "twoStarRatingsCount": 0,
                            "threeStarRatingsCount": 1,
                            "fourStarRatingsCount": 2,
                            "fiveStarRatingsCount": 9,
                        },
                        "reviews": page_reviews,
                        "total": 12,
                    },
                    "time": "2026-06-12 17:58:06",
                }
            )
            return
        self._send_json({"detail": "not found"}, status=404)


class MixedShapeHTTPHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, format: str, *args: object) -> None:  # pragma: no cover - test noise suppression
        return

    def _send_text(self, body: str, *, content_type: str = "text/html; charset=utf-8", status: int = 200) -> None:
        payload = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _send_json(self, payload: dict[str, object], *, status: int = 200) -> None:
        self._send_text(json.dumps(payload, ensure_ascii=False), content_type="application/json", status=status)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path.startswith("/products/fezibo-brasa"):
            self._send_text(_fezibo_product_html())
            return
        if parsed.path.startswith("/products/desktronic-noisy"):
            self._send_text(_desktronic_noisy_product_html())
            return
        if parsed.path.startswith("/products/ergotopia-div-details"):
            self._send_text(_ergotopia_div_details_product_html())
            return
        if parsed.path.startswith("/products/urevo-cyberpad"):
            self._send_text(_loox_product_html())
            return
        if parsed.path.startswith("/products/cleverseat"):
            self._send_text(_judgeme_paginated_product_html())
            return
        if parsed.path.startswith("/products/the-shorty-in-poppy"):
            self._send_text(_judgeme_load_more_string_id_product_html())
            return
        if parsed.path == "/ugc/products/review/de/list":
            params = parse_qs(parsed.query)
            product_id = params.get("productId", [""])[0]
            page = int(params.get("page", ["1"])[0])
            page_reviews = _fezibo_reviews_page(page) if product_id == "151" else []
            self._send_json(
                {
                    "code": 0,
                    "msg": "ok",
                    "data": {
                        "overview": {
                            "overallRatings": "4.88",
                            "ratingsCount": 12,
                            "oneStarRatingsCount": 0,
                            "twoStarRatingsCount": 0,
                            "threeStarRatingsCount": 1,
                            "fourStarRatingsCount": 2,
                            "fiveStarRatingsCount": 9,
                        },
                        "reviews": page_reviews,
                        "total": 12,
                    },
                    "time": "2026-06-12 17:58:06",
                }
            )
            return
        if parsed.path == "/widget/ODC4W-aISR/reviews/9999704752412":
            params = parse_qs(parsed.query)
            page = int(params.get("page", ["1"])[0])
            if page == 1:
                self._send_text(_loox_reviews_page_one())
                return
            if page == 2:
                self._send_text(_loox_reviews_page_two())
                return
            self._send_text("<div>No continuation fetch in local test runtime</div>")
            return
        if parsed.path == "/reviews/reviews_for_widget":
            params = parse_qs(parsed.query)
            shop_domain = params.get("shop_domain", [""])[0]
            product_id = params.get("product_id", [""])[0]
            page = int(params.get("page", ["1"])[0])
            per_page = int(params.get("per_page", ["5"])[0])
            if shop_domain == "clouvou.myshopify.com" and product_id == "9412189716744":
                self._send_json(_judgeme_reviews_page(page, per_page))
                return
            if shop_domain == "mustard-made-eu.myshopify.com" and product_id == "7814398771426":
                if params.get("primary_language"):
                    self._send_json(_judgeme_empty_language_filtered_page(page, per_page))
                    return
                self._send_json(_judgeme_string_id_reviews_page(page, per_page))
                return
            self._send_json({"reviews": [], "total": 0}, status=404)
            return
        self._send_json({"detail": "not found"}, status=404)


class ScraperRuntimeRealExtractionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.site_server = ThreadingHTTPServer(("127.0.0.1", 0), MixedShapeHTTPHandler)
        self.site_thread = threading.Thread(target=self.site_server.serve_forever, daemon=True)
        self.site_thread.start()
        self.site_base = f"http://127.0.0.1:{self.site_server.server_address[1]}"

        self.runtime_server = ThreadingHTTPServer(("127.0.0.1", 0), QuietScraperRuntimeHandler)
        self.runtime_thread = threading.Thread(target=self.runtime_server.serve_forever, daemon=True)
        self.runtime_thread.start()
        self.runtime_base = f"http://127.0.0.1:{self.runtime_server.server_address[1]}"

        self.previous_api_base = os.environ.get("SCRAPER_RUNTIME_FEZIBO_API_BASE_DE")
        os.environ["SCRAPER_RUNTIME_FEZIBO_API_BASE_DE"] = self.site_base
        self.previous_loox_base = os.environ.get("SCRAPER_RUNTIME_LOOX_BASE_URL")
        os.environ["SCRAPER_RUNTIME_LOOX_BASE_URL"] = self.site_base
        self.previous_judgeme_base = os.environ.get("SCRAPER_RUNTIME_JUDGEME_API_BASE")
        os.environ["SCRAPER_RUNTIME_JUDGEME_API_BASE"] = self.site_base

    def tearDown(self) -> None:
        if self.previous_api_base is None:
            os.environ.pop("SCRAPER_RUNTIME_FEZIBO_API_BASE_DE", None)
        else:
            os.environ["SCRAPER_RUNTIME_FEZIBO_API_BASE_DE"] = self.previous_api_base
        if self.previous_loox_base is None:
            os.environ.pop("SCRAPER_RUNTIME_LOOX_BASE_URL", None)
        else:
            os.environ["SCRAPER_RUNTIME_LOOX_BASE_URL"] = self.previous_loox_base
        if self.previous_judgeme_base is None:
            os.environ.pop("SCRAPER_RUNTIME_JUDGEME_API_BASE", None)
        else:
            os.environ["SCRAPER_RUNTIME_JUDGEME_API_BASE"] = self.previous_judgeme_base

        self.runtime_server.shutdown()
        self.runtime_server.server_close()
        self.runtime_thread.join(timeout=5)

        self.site_server.shutdown()
        self.site_server.server_close()
        self.site_thread.join(timeout=5)

    def test_extract_reviews_uses_page_and_review_api_instead_of_static_fixture(self) -> None:
        payload = {
            "product_url": f"{self.site_base}/products/fezibo-brasa",
            "crawl_target": "product_and_reviews",
            "strategy_level": "L2",
            "review_mode": "count",
            "review_limit": 20,
        }

        response = self._post_json("/extract-reviews", payload)

        self.assertTrue(response["success"])
        self.assertEqual(response["review_system"], "Fezibo UGC")
        self.assertEqual(response["product"]["title"], "Brasa Test Product")
        self.assertEqual(response["product"]["brand"], "FEZIBO")
        self.assertEqual(response["product"]["review_count"], 12)
        self.assertEqual(response["product"]["product_id"], "151")
        self.assertEqual(response["comments_count"], 12)
        self.assertEqual(len(response["reviews"]), 12)
        self.assertEqual(response["reviews"][0]["raw_review_id"], "fezibo-10124")
        self.assertEqual(response["diagnostics"]["source_product_id"], "151")
        self.assertEqual(response["diagnostics"]["page_claimed_review_count"], 12)
        self.assertEqual(response["diagnostics"]["pagination_successes"], 2)
        self.assertEqual(response["diagnostics"]["stop_reason"], "site_visible_reviews_exhausted")
        self.assertNotEqual(response["product"]["title"], "Desk Pro Max")

    def test_extract_reviews_returns_buyer_facing_product_details(self) -> None:
        payload = {
            "product_url": f"{self.site_base}/products/fezibo-brasa",
            "crawl_target": "product_and_reviews",
            "strategy_level": "L2",
            "review_mode": "count",
            "review_limit": 1,
        }

        response = self._post_json("/extract-reviews", payload)

        self.assertTrue(response["success"])
        product = response["product"]
        self.assertEqual(product["description"], "Premium standing desk with bamboo, oak, and walnut desktop options.")
        self.assertEqual(product["color"], "White / Black")
        self.assertEqual(product["material"], "Powder-coated steel frame with laminate top")
        self.assertEqual(product["weight"], "28 kg")
        self.assertEqual(product["specs"]["Material"], "Powder-coated steel frame with laminate top")
        self.assertEqual(product["specs"]["Dimensions"], "120 x 60 x 75 cm")
        self.assertEqual(product["specs"]["Weight"], "28 kg")
        self.assertEqual(product["specs"]["Desktop materials"], "Oak / Walnut / Bamboo")
        self.assertEqual(product["dimensions"]["Overall"], "120 x 60 x 75 cm")
        self.assertEqual(product["dimensions"]["Width"], "120 cm")
        self.assertEqual(product["dimensions"]["Depth"], "60 cm")
        self.assertEqual(product["dimensions"]["Height"], "75 cm")
        self.assertIn({"name": "Frame color", "value": "White"}, product["variants"])
        self.assertIn({"name": "Desktop material", "value": "Oak"}, product["variants"])
        self.assertIn({"name": "Size", "value": "120 x 60 cm"}, product["variants"])
        self.assertIn("Quiet dual-motor height adjustment", product["features"])
        self.assertIn("Memory control panel", product["features"])
        self.assertNotIn("color", "".join(product["specs"].keys()).lower())
        self.assertIn("walnut desktop options", product["description"])

    def test_extract_reviews_prefers_shopify_product_json_for_product_details(self) -> None:
        payload = {
            "product_url": f"{self.site_base}/products/fezibo-brasa",
            "crawl_target": "product_and_reviews",
            "strategy_level": "L2",
            "review_mode": "count",
            "review_limit": 1,
        }

        response = self._post_json("/extract-reviews", payload)

        self.assertTrue(response["success"])
        product = response["product"]
        self.assertEqual(product["title"], "Brasa Test Product")
        self.assertEqual(product["description"], "Premium standing desk with bamboo, oak, and walnut desktop options.")
        self.assertEqual(product["color"], "White / Black")
        self.assertIn({"name": "Desktop material", "value": "Bamboo"}, product["variants"])
        self.assertIn({"name": "Desktop material", "value": "Walnut"}, product["variants"])
        self.assertIn({"name": "Size", "value": "140 x 70 cm"}, product["variants"])
        self.assertEqual(product["weight"], "28 kg")

    def test_extract_reviews_ignores_promo_noise_and_infers_material_from_variants(self) -> None:
        payload = {
            "product_url": f"{self.site_base}/products/desktronic-noisy",
            "crawl_target": "product_and_reviews",
            "strategy_level": "L2",
            "review_mode": "count",
            "review_limit": 1,
        }

        response = self._post_json("/extract-reviews", payload)

        self.assertTrue(response["success"])
        product = response["product"]
        self.assertEqual(
            product["description"],
            "Main product intro for the adjustable desk. Dual-motor system enables smooth height adjustment. USB-C ports keep devices charged.",
        )
        self.assertEqual(product["color"], "White / Black")
        self.assertEqual(product["material"], "Eiche / Walnuss / Bambus")
        self.assertIn("Quiet dual-motor height adjustment", product["features"])
        self.assertIn("Memory control panel", product["features"])
        self.assertIn("Dual-motor system enables smooth height adjustment", product["features"])
        self.assertIn("USB-C ports keep devices charged", product["features"])
        self.assertNotIn("Buy 2 save 10%", product["features"])
        self.assertNotIn("Komfort + Produktivität, jetzt für weniger", product["features"])
        self.assertNotIn("Menge", "".join(product["specs"].keys()))
        self.assertNotIn("Rabatt", "".join(product["specs"].keys()))
        self.assertEqual(product["specs"]["Dimensions"], "120 x 60 x 75 cm")
        self.assertEqual(product["specs"]["Weight"], "28 kg")

    def test_extract_reviews_reads_ergotopia_div_specs_and_custom_options(self) -> None:
        payload = {
            "product_url": f"{self.site_base}/products/ergotopia-div-details",
            "crawl_target": "product_and_reviews",
            "strategy_level": "L2",
            "review_mode": "count",
            "review_limit": 1,
        }

        response = self._post_json("/extract-reviews", payload)

        self.assertTrue(response["success"])
        product = response["product"]
        self.assertEqual(product["title"], "Desktopia Pro X")
        self.assertEqual(product["material"], "Pulverbeschichteter Stahl - sehr robust und langlebig")
        self.assertEqual(product["color"], "Schwarz / Grau / Weiß")
        self.assertEqual(product["specs"]["Material"], "Pulverbeschichteter Stahl - sehr robust und langlebig")
        self.assertEqual(product["specs"]["Farben"], "Schwarz Grau Weiß")
        self.assertEqual(product["specs"]["Hubgeschwindigkeit"], "38 mm pro Sekunde - schneller und flüssiger Positionswechsel")
        self.assertIn({"name": "Tischplatte", "value": "Eiche"}, product["variants"])
        self.assertIn({"name": "Plattenform", "value": "rund"}, product["variants"])
        self.assertIn({"name": "Gestell", "value": "Schwarz"}, product["variants"])
        self.assertIn({"name": "Maße", "value": "160 x 80 cm (B x T)"}, product["variants"])
        self.assertNotIn({"name": "Option", "value": "1"}, product["variants"])
        self.assertIn("Hubgeschwindigkeit: 38 mm pro Sekunde - schneller und flüssiger Positionswechsel", product["features"])

    def test_extract_reviews_follows_loox_load_more_until_count_target(self) -> None:
        payload = {
            "product_url": f"{self.site_base}/products/urevo-cyberpad-for-home-treadmill",
            "crawl_target": "product_and_reviews",
            "strategy_level": "L2",
            "review_mode": "count",
            "review_limit": 40,
        }

        response = self._post_json("/extract-reviews", payload)

        self.assertTrue(response["success"])
        self.assertEqual(response["task_result_status"], "success_target_reached")
        self.assertEqual(response["review_system"], "Loox")
        self.assertEqual(response["product"]["title"], "UREVO CyberPad")
        self.assertEqual(response["comments_count"], 40)
        self.assertEqual(len(response["reviews"]), 40)
        self.assertEqual(response["reviews"][0]["author"], "Mad S.")
        self.assertEqual(response["reviews"][0]["title"], "Love it")
        self.assertEqual(response["reviews"][0]["content"], "Fits under my desk and feels stable.")
        self.assertEqual(response["reviews"][-1]["raw_review_id"], "loox-40")
        self.assertEqual(response["diagnostics"]["page_claimed_review_count"], 84)
        self.assertEqual(response["diagnostics"]["review_count_hint"], 84)
        self.assertTrue(response["diagnostics"]["pagination_detected"])
        self.assertEqual(response["diagnostics"]["load_more_selector"], "#loadMore")
        self.assertEqual(response["diagnostics"]["pagination_successes"], 2)
        self.assertEqual(response["diagnostics"]["observed_page_numbers"], [1, 2])
        self.assertEqual(response["diagnostics"]["stop_reason"], "target_reached")
        self.assertFalse(response["diagnostics"]["available_exhausted"])

    def test_extract_reviews_classifies_loox_load_more_failure_after_first_page(self) -> None:
        payload = {
            "product_url": f"{self.site_base}/products/urevo-cyberpad-for-home-treadmill",
            "crawl_target": "product_and_reviews",
            "strategy_level": "L2",
            "review_mode": "all",
            "review_limit": 100,
        }

        response = self._post_json("/extract-reviews", payload)

        self.assertFalse(response["success"])
        self.assertEqual(response["failure_type"], "LOAD_MORE_FAILED")
        self.assertEqual(response["task_result_status"], "partial_blocked")
        self.assertEqual(response["comments_count"], 40)
        self.assertEqual(len(response["reviews"]), 40)
        self.assertEqual(response["diagnostics"]["pagination_successes"], 2)
        self.assertEqual(response["diagnostics"]["observed_page_numbers"], [1, 2, 3])
        self.assertIn("page=3", response["diagnostics"]["next_page_url"])
        self.assertEqual(response["diagnostics"]["stop_reason"], "load_more_failed")
        self.assertIn("No continuation", response["diagnostics"]["load_more_error"])
        self.assertEqual(response["raw_errors"]["exception_type"], "LoadMoreError")

    def test_extract_reviews_follows_judgeme_paginated_widget_api_until_count_target(self) -> None:
        payload = {
            "product_url": f"{self.site_base}/products/cleverseat",
            "crawl_target": "product_and_reviews",
            "strategy_level": "L2",
            "review_mode": "count",
            "review_limit": 12,
        }

        response = self._post_json("/extract-reviews", payload)

        self.assertTrue(response["success"])
        self.assertEqual(response["task_result_status"], "success_target_reached")
        self.assertEqual(response["review_system"], "Judge.me")
        self.assertEqual(response["comments_count"], 12)
        self.assertEqual(len(response["reviews"]), 12)
        self.assertEqual(response["reviews"][0]["raw_review_id"], "judgeme-html-jdgm-1")
        self.assertEqual(response["reviews"][-1]["raw_review_id"], "judgeme-html-jdgm-12")
        self.assertEqual(response["diagnostics"]["source_api"], "judgeme-widget-api")
        self.assertEqual(response["diagnostics"]["observed_page_numbers"], [1, 2, 3])
        self.assertEqual(response["diagnostics"]["pagination_successes"], 3)
        self.assertEqual(response["diagnostics"]["stop_reason"], "target_reached")
        self.assertIn("product_id", response["diagnostics"]["pagination_param_keys"])
        self.assertIn("primary_language", response["diagnostics"]["pagination_param_keys"])

    def test_extract_reviews_follows_judgeme_load_more_for_string_product_id(self) -> None:
        payload = {
            "product_url": f"{self.site_base}/products/the-shorty-in-poppy",
            "crawl_target": "product_and_reviews",
            "strategy_level": "L2",
            "review_mode": "count",
            "review_limit": 11,
        }

        response = self._post_json("/extract-reviews", payload)

        self.assertTrue(response["success"])
        self.assertEqual(response["task_result_status"], "success_target_reached")
        self.assertEqual(response["review_system"], "Judge.me")
        self.assertEqual(response["comments_count"], 11)
        self.assertEqual(len(response["reviews"]), 11)
        self.assertEqual(response["diagnostics"]["observed_page_numbers"], [1, 2, 3, 4])
        self.assertEqual(response["diagnostics"]["pagination_successes"], 4)
        self.assertEqual(response["diagnostics"]["stop_reason"], "target_reached")
        self.assertIn("product_id", response["diagnostics"]["pagination_param_keys"])
        self.assertEqual(response["diagnostics"]["source_product_id"], "7814398771426")

    def _post_json(self, path: str, payload: dict[str, object]) -> dict[str, object]:
        body = json.dumps(payload).encode("utf-8")
        request = urllib_request.Request(
            f"{self.runtime_base}{path}",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib_request.urlopen(request, timeout=10) as response:
            return json.loads(response.read().decode("utf-8"))


def _fezibo_product_html() -> str:
    jsonld = [
        {
            "@context": "https://schema.org/",
            "@type": "Product",
            "sku": "SKU-151",
            "inProductGroupWithID": 7039583322291,
            "name": "Brasa Test Product",
            "description": "Height adjustable desk test page.",
            "brand": {"@type": "Brand", "name": "FEZIBO"},
            "offers": {
                "@type": "Offer",
                "priceCurrency": "EUR",
                "price": 139.99,
                "availability": "https://schema.org/InStock",
            },
            "aggregateRating": {"@type": "AggregateRating", "ratingValue": "4.88", "reviewCount": 12},
        }
    ]
    remix_data = {
        "productData": {"renderData": {"productId": 7039583322291}},
        "globalVars": {
            "shopKey": "de",
            "D2cProductIdMap": {"7039583322291": "151"},
        },
    }
    return f"""
    <html lang="de">
      <head><script type="application/ld+json">{json.dumps(jsonld)}</script></head>
      <body>
        <input type="hidden" name="shopKey" value="de"/>
        <section class="product-options">
          <label for="desk-color">Color</label>
          <select id="desk-color" name="Color">
            <option value="">Choose color</option>
            <option>White</option>
            <option>Oak</option>
          </select>
          <button class="variant-option" data-option-name="Size" data-option-value="120 x 60 cm">120 x 60 cm</button>
        </section>
        <section class="product-details">
          <h2>Product Details</h2>
          <div class="product-description">
            <p>Height adjustable desk test page with laminate desktop options for daily work.</p>
          </div>
          <ul class="product-feature-list">
            <li>Quiet dual-motor height adjustment</li>
            <li>Memory control panel</li>
            <li>Anti-collision protection</li>
          </ul>
          <table class="specification-table">
            <tr><th>Material</th><td>Powder-coated steel frame with laminate top</td></tr>
            <tr><th>Dimensions</th><td>120 x 60 x 75 cm</td></tr>
            <tr><th>Weight</th><td>28 kg</td></tr>
            <tr><th>Desktop materials</th><td>Oak / Walnut / Bamboo</td></tr>
          </table>
          <dl class="technical-specs">
            <dt>Width</dt><dd>120 cm</dd>
            <dt>Depth</dt><dd>60 cm</dd>
            <dt>Height</dt><dd>75 cm</dd>
          </dl>
        </section>
        <script id="ProductJson-product-template" type="application/json">
        {json.dumps({
            "title": "Brasa Test Product",
            "description": "<p>Premium standing desk with bamboo, oak, and walnut desktop options.</p>",
            "weight": 28000,
            "options": [
                "Frame color",
                "Desktop material",
                "Size",
            ],
            "variants": [
                {"title": "White / Oak / 120 x 60 cm", "option1": "White", "option2": "Oak", "option3": "120 x 60 cm"},
                {"title": "Black / Walnut / 140 x 70 cm", "option1": "Black", "option2": "Walnut", "option3": "140 x 70 cm"},
                {"title": "White / Bamboo / 140 x 70 cm", "option1": "White", "option2": "Bamboo", "option3": "140 x 70 cm"},
            ],
        })}
        </script>
        <customer-reviews id="ReviewsWrapper"></customer-reviews>
        <script>__remixContext.r("routes/($locale).products.$handle", "data", {json.dumps(remix_data)});</script>
      </body>
    </html>
    """


def _fezibo_reviews_page(page: int) -> list[dict[str, object]]:
    all_reviews = [
        {
            "id": 10124 + index,
            "title": f"Review {index + 1}",
            "content": f"Real Fezibo review body {index + 1}",
            "rating": 5 if index != 3 else 4,
            "createdTime": f"2024-09-{15 - min(index, 14):02d} 19:23:52",
            "medias": [],
            "author": {"name": f"Reviewer {index + 1}"},
        }
        for index in range(12)
    ]
    start = (page - 1) * 10
    return all_reviews[start : start + 10]


def _loox_product_html() -> str:
    jsonld = {
        "@context": "https://schema.org/",
        "@type": "Product",
        "name": "UREVO CyberPad",
        "brand": {"@type": "Brand", "name": "UREVO"},
        "description": "Under desk treadmill test page.",
        "sku": "URTM026",
        "offers": {
            "@type": "Offer",
            "priceCurrency": "USD",
            "price": 299.99,
            "availability": "https://schema.org/InStock",
        },
        "aggregateRating": {"@type": "AggregateRating", "ratingValue": "4.90", "reviewCount": 84},
    }
    return f"""
    <html>
      <head>
        <script type="application/ld+json">{json.dumps(jsonld)}</script>
      </head>
      <body>
        <div id="looxReviews" data-product-id="9999704752412"></div>
        <div class="jdgm-widget">25 reviews</div>
        <script>
          window.__LOOX_PRODUCT__ = {{"product_id": 9999704752412}};
        </script>
        <script src="https://loox.io/widget/ODC4W-aISR/loox.1705546058763.js?shop=urevo-5183.myshopify.com"></script>
      </body>
    </html>
    """


def _judgeme_paginated_product_html() -> str:
    jsonld = {
        "@context": "https://schema.org/",
        "@type": "Product",
        "name": "CLOUVOU CleverSeat",
        "brand": {"@type": "Brand", "name": "CLOUVOU"},
        "description": "Ergonomic office chair with Judge.me paginated reviews.",
        "offers": {
            "@type": "Offer",
            "priceCurrency": "EUR",
            "price": 299.99,
            "availability": "https://schema.org/InStock",
        },
        "aggregateRating": {"@type": "AggregateRating", "ratingValue": "4.94", "reviewCount": 25},
    }
    first_page_reviews = "".join(_judgeme_review_html(index) for index in range(1, 9))
    return f"""
    <html lang="de">
      <head>
        <script type="application/ld+json">{json.dumps(jsonld)}</script>
        <script>Shopify.shop = "clouvou.myshopify.com";</script>
      </head>
      <body>
        <div class="jdgm-widget jdgm-review-widget" data-id="9412189716744">
          <div class="jdgm-rev-widg__reviews">{first_page_reviews}</div>
          <div class="jdgm-paginate" data-per-page="5" data-url="https://api.judge.me/reviews/reviews_for_widget">
            <a class="jdgm-paginate__page jdgm-curt" data-page="1" role="button">1</a>
            <a class="jdgm-paginate__page" data-page="2" role="button">2</a>
            <a class="jdgm-paginate__page" data-page="3" role="button">3</a>
            <a class="jdgm-paginate__page jdgm-paginate__next-page" data-page="2" rel="next" role="button"></a>
            <a class="jdgm-paginate__page jdgm-paginate__last-page" data-page="5" role="button"></a>
          </div>
        </div>
        <script class="jdgm-review-widget-data">
          jdgm.data = {{reviewWidget: {{9412189716744: {{"number_of_reviews": 25}}}}}};
        </script>
      </body>
    </html>
    """


def _judgeme_review_html(index: int) -> str:
    return f"""
    <div class="jdgm-rev jdgm-divider-top" data-verified-buyer="true" data-review-id="html-{index}">
      <div class="jdgm-rev__header">
        <span class="jdgm-rev__rating" data-score="5"></span>
        <span class="jdgm-rev__author">HTML Author {index}</span>
        <span class="jdgm-rev__timestamp" data-content="2026-06-{index:02d}"></span>
      </div>
      <b class="jdgm-rev__title">HTML title {index}</b>
      <div class="jdgm-rev__body"><p>HTML body {index}</p></div>
    </div>
    """


def _judgeme_reviews_page(page: int, per_page: int) -> dict[str, object]:
    reviews_html = []
    start = (page - 1) * per_page + 1
    for index in range(start, min(start + per_page, 26)):
        reviews_html.append(_judgeme_api_review_html(index))
    return {"html": '<div class="jdgm-rev-widg__reviews">' + "".join(reviews_html) + "</div>", "total_count": 25, "page": page}


def _judgeme_api_review_html(index: int) -> str:
    return f"""
    <div class="jdgm-rev jdgm-divider-top" data-verified-buyer="true" data-review-id="jdgm-{index}">
      <div class="jdgm-rev__header">
        <span class="jdgm-rev__rating" data-score="5"></span>
        <span class="jdgm-rev__author">Judge Author {index}</span>
        <span class="jdgm-rev__timestamp" data-content="2026-06-{index:02d}"></span>
      </div>
      <b class="jdgm-rev__title">Judge title {index}</b>
      <div class="jdgm-rev__body"><p>Judge body {index}</p></div>
    </div>
    """


def _judgeme_load_more_string_id_product_html() -> str:
    jsonld = {
        "@context": "https://schema.org/",
        "@type": "Product",
        "name": "The Shorty in Poppy",
        "brand": {"@type": "Brand", "name": "Mustard Made"},
        "description": "A short locker with Judge.me load more reviews.",
        "sku": "SH-PO",
        "offers": {
            "@type": "Offer",
            "priceCurrency": "EUR",
            "price": 199,
            "availability": "https://schema.org/InStock",
        },
        "aggregateRating": {"@type": "AggregateRating", "ratingValue": "4.8", "reviewCount": 11},
    }
    first_page_reviews = "".join(_judgeme_string_id_review_html(index) for index in range(1, 4))
    return f"""
    <html lang="de">
      <head>
        <script type="application/ld+json">{json.dumps(jsonld)}</script>
        <script>Shopify.shop = "mustard-made-eu.myshopify.com";</script>
        <script>ShopifyAnalytics = {{meta: {{product: {{id: 7814398771426}}}}}};</script>
      </head>
      <body>
        <div class="jdgm-widget jdgm-review-widget" data-id="SH-PO">
          <div class="jdgm-rev-widg__reviews">{first_page_reviews}</div>
          <div class="jdgm-paginate" data-per-page="3" data-url="https://api.judge.me/reviews/reviews_for_widget">
            <a class="jdgm-btn jdgm-btn--solid jdgm-paginate__load-more" data-page="2" role="button">Load More</a>
          </div>
        </div>
      </body>
    </html>
    """


def _judgeme_string_id_review_html(index: int) -> str:
    return f"""
    <div class="jdgm-rev jdgm-divider-top" data-verified-buyer="true" data-review-id="mustard-html-{index}">
      <div class="jdgm-rev__header">
        <span class="jdgm-rev__rating" data-score="5"></span>
        <span class="jdgm-rev__author">Mustard HTML Author {index}</span>
        <span class="jdgm-rev__timestamp" data-content="2026-06-{index:02d}"></span>
      </div>
      <b class="jdgm-rev__title">Mustard HTML title {index}</b>
      <div class="jdgm-rev__body"><p>Mustard HTML body {index}</p></div>
    </div>
    """


def _judgeme_string_id_reviews_page(page: int, per_page: int) -> dict[str, object]:
    reviews_html = []
    start = (page - 1) * per_page + 1
    for index in range(start, min(start + per_page, 12)):
        reviews_html.append(_judgeme_string_id_api_review_html(index))
    return {"html": '<div class="jdgm-rev-widg__reviews">' + "".join(reviews_html) + "</div>", "total_count": 11, "page": page}


def _judgeme_empty_language_filtered_page(page: int, per_page: int) -> dict[str, object]:
    return {
        "html": (
            '<div class="jdgm-rev-widg__reviews"></div>'
            f'<div class="jdgm-paginate" data-per-page="{per_page}" '
            'data-url="https://api.judge.me/reviews/reviews_for_widget" style="display: none;"></div>'
        ),
        "total_count": 0,
        "page": page,
    }


def _judgeme_string_id_api_review_html(index: int) -> str:
    return f"""
    <div class="jdgm-rev jdgm-divider-top" data-verified-buyer="true" data-review-id="mustard-{index}">
      <div class="jdgm-rev__header">
        <span class="jdgm-rev__rating" data-score="5"></span>
        <span class="jdgm-rev__author">Mustard Author {index}</span>
        <span class="jdgm-rev__timestamp" data-content="2026-06-{index:02d}"></span>
      </div>
      <b class="jdgm-rev__title">Mustard title {index}</b>
      <div class="jdgm-rev__body"><p>Mustard body {index}</p></div>
    </div>
    """


def _desktronic_noisy_product_html() -> str:
    jsonld = [
        {
            "@context": "https://schema.org/",
            "@type": "Product",
            "sku": "NOISY-151",
            "inProductGroupWithID": 7039583322291,
            "name": "Hohenverstellbarer Schreibtisch",
            "description": "Main product intro for the adjustable desk. Dual-motor system enables smooth height adjustment. USB-C ports keep devices charged.",
            "brand": {"@type": "Brand", "name": "Desktronic"},
            "offers": {
                "@type": "Offer",
                "priceCurrency": "EUR",
                "price": 299.99,
                "availability": "https://schema.org/InStock",
            },
            "aggregateRating": {"@type": "AggregateRating", "ratingValue": "4.88", "reviewCount": 12},
        }
    ]
    remix_data = {
        "productData": {"renderData": {"productId": 7039583322291}},
        "globalVars": {
            "shopKey": "de",
            "D2cProductIdMap": {"7039583322291": "151"},
        },
    }
    return f"""
    <html>
      <head>
        <meta name="description" content="Main product intro for the adjustable desk. Dual-motor system enables smooth height adjustment. USB-C ports keep devices charged." />
        <script type="application/ld+json">{json.dumps(jsonld)}</script>
        <script type="application/json">
        {json.dumps({
            "title": "Hohenverstellbarer Schreibtisch",
            "description": "<p>Main product intro for the adjustable desk. Dual-motor system enables smooth height adjustment. USB-C ports keep devices charged.</p>",
            "weight": 28000,
            "options": ["Gestellfarbe", "Tischplattenfarbe", "Tischplattengröße"],
            "variants": [
                {"title": "White / Eiche / 120 x 60 cm", "option1": "White", "option2": "Eiche", "option3": "120 x 60 cm"},
                {"title": "Black / Walnuss / 140 x 70 cm", "option1": "Black", "option2": "Walnuss", "option3": "140 x 70 cm"},
                {"title": "White / Bambus / 140 x 70 cm", "option1": "White", "option2": "Bambus", "option3": "140 x 70 cm"},
                {"title": "White / Weiß / 140 x 70 cm", "option1": "White", "option2": "Weiß", "option3": "140 x 70 cm"},
            ],
        })}
        </script>
      </head>
      <body>
        <input type="hidden" name="shopKey" value="de"/>
        <section class="product-description">
          <p>Main product intro for the adjustable desk. Dual-motor system enables smooth height adjustment. USB-C ports keep devices charged.</p>
        </section>
        <section class="product-feature-list">
          <ul>
            <li>Quiet dual-motor height adjustment</li>
            <li>Memory control panel</li>
          </ul>
        </section>
        <section class="selling-point-banner">
          <h3>Komfort + Produktivität, jetzt für weniger</h3>
        </section>
        <table class="specification-table">
          <tr><th>Dimensions</th><td>120 x 60 x 75 cm</td></tr>
          <tr><th>Weight</th><td>28 kg</td></tr>
        </table>
        <div class="description-list desktop">
          <ul>
            <li>Menge: 2</li>
            <li>Rabatt: 10%</li>
            <li>Buy 2 save 10%</li>
          </ul>
        </div>
        <div class="add-one__discounts">
          <ul>
            <li>Menge / Rabatt</li>
            <li>Gratis Versand</li>
          </ul>
        </div>
        <customer-reviews id="ReviewsWrapper"></customer-reviews>
        <script>__remixContext.r("routes/($locale).products.$handle", "data", {json.dumps(remix_data)});</script>
      </body>
    </html>
    """


def _ergotopia_div_details_product_html() -> str:
    jsonld = {
        "@context": "https://schema.org/",
        "@type": "Product",
        "name": "Desktopia Pro X",
        "brand": {"@type": "Brand", "name": "Ergotopia"},
        "description": "Höhenverstellbarer Schreibtisch mit Memory Funktion.",
        "sku": "RGOPRO-S-X-160-80-EI-C",
        "offers": {
            "@type": "Offer",
            "priceCurrency": "EUR",
            "price": 699,
            "availability": "https://schema.org/InStock",
        },
        "aggregateRating": {"@type": "AggregateRating", "ratingValue": "4.8", "reviewCount": 12},
    }
    return f"""
    <html>
      <head>
        <script type="application/ld+json">{json.dumps(jsonld)}</script>
        <script src="https://widget.reviews.io/product-reviews/store/desktronic.de/RGOPRO-S-X-160-80-EI-C"></script>
      </head>
      <body>
        <section class="product-main">
          <div class="option-wrp is-custom-select group-Farbe">
            <div>Tischplatte: Eiche</div>
            <img alt="Eiche" title="Eiche" />
            <img alt="Walnuss" title="Walnuss" />
          </div>
          <div class="option-wrp is-custom-select group-Plattenform">
            <div>Plattenform: rund</div>
            <img alt="rund" title="rund" />
            <img alt="eckig" title="eckig" />
          </div>
          <div class="option-wrp is-custom-select group-Gestell">
            <div>Gestell: Schwarz</div>
            <img alt="Weiß" title="Weiß" />
            <img alt="Grau" title="Grau" />
            <img alt="Schwarz" title="Schwarz" />
          </div>
          <div class="option-wrp is-custom-select group-Maße">
            <div>Maße: 160 x 80 cm (B x T)</div>
            <button>120 x 65 cm (B x T)</button>
            <button>160 x 80 cm (B x T)</button>
          </div>
        </section>
        <section class="product-specs-tabs-wrp">
          <h2>Technische Daten des Desktopia Pro X</h2>
          <div class="tw-flex tw-p-[20px] tw-bg-white">
            <div class="tw-w-1/3 tw-font-bold">Hubgeschwindigkeit</div>
            <div class="tw-w-2/3 description">38 mm pro Sekunde - schneller und flüssiger Positionswechsel</div>
          </div>
          <div class="tw-flex tw-p-[20px] tw-bg-lighter-gray">
            <div class="tw-w-1/3 tw-font-bold">Material</div>
            <div class="tw-w-2/3 description">Pulverbeschichteter Stahl - sehr robust und langlebig</div>
          </div>
          <div class="tw-flex tw-p-[20px] tw-bg-white">
            <div class="tw-w-1/3 tw-font-bold">Farben</div>
            <div class="tw-w-2/3 description">Schwarz<br>Grau<br>Weiß</div>
          </div>
        </section>
        <nav class="reviews-pagination">
          <button data-value="1">1</button>
          <button data-value="2">2</button>
        </nav>
      </body>
    </html>
    """


def _loox_reviews_page_one() -> str:
    return _loox_reviews_page(1)


def _loox_reviews_page_two() -> str:
    return _loox_reviews_page(2)


def _loox_reviews_page(page: int) -> str:
    items = []
    page_one_authors = [
        "Mad S.",
        "Grace A.",
        "Eric H.",
        "Robert T.",
        "Laura K.",
        "Michelle L.",
        "Tiffany W.",
        "Andrew P.",
        "Jason G.",
        "Sarah V.",
        "Kayla M.",
        "Dylan B.",
        "Emily T.",
        "Robert C.",
        "Heidi D.",
        "Tom N.",
        "Anthony B.",
        "Dena Z.",
        "Peter D.",
        "Lawrence M.",
    ]
    page_two_authors = [
        "Nicole R.",
        "Steven P.",
        "Rachel F.",
        "Julia S.",
        "Marcus W.",
        "Erin K.",
        "Victor L.",
        "Hannah J.",
        "Chris N.",
        "Paula D.",
        "Brian C.",
        "Angela M.",
        "Keith B.",
        "Megan Q.",
        "Rita H.",
        "Owen T.",
        "Nina A.",
        "Ivan Z.",
        "Tara Y.",
        "Simon E.",
    ]
    authors = page_one_authors if page == 1 else page_two_authors
    offset = (page - 1) * 20
    for index, author in enumerate(authors):
        review_number = offset + index + 1
        items.append(
            f"""
            <div class="review" data-review-id="loox-{review_number}">
              <div class="author">{author}</div>
              <div class="review-title">{'Love it' if review_number == 1 else f'Review title {review_number}'}</div>
              <div class="review-body">{'Fits under my desk and feels stable.' if review_number == 1 else f'Real Loox body {review_number}'}</div>
              <div class="rating" data-rating="5"></div>
              <time datetime="2026-05-{(index % 9) + 1:02d}">2026-05-{(index % 9) + 1:02d}</time>
            </div>
            """
        )
    next_page = page + 1
    next_button = (
        f'<button id="loadMore" data-url="h=1781048847280&total=84&limit=20&language=en&page={next_page}">Show more reviews</button>'
    )
    return f"""
    <div class="loox-reviews" data-total="84">
      <div class="reviews">{''.join(items)}</div>
      {next_button}
    </div>
    """


if __name__ == "__main__":
    unittest.main()
