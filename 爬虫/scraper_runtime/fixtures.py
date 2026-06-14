from __future__ import annotations

from copy import deepcopy
from typing import Any


def build_extract_reviews_response(payload: dict[str, Any]) -> dict[str, Any]:
    url = str(payload.get("product_url") or payload.get("url") or "")
    if "missing-title" in url or "phase4-failure" in url:
        return _build_product_failure_response(url)
    if "pagination-failure" in url:
        return _build_pagination_failure_response(url)
    return _build_product_success_response(url)


def _build_product_success_response(url: str) -> dict[str, Any]:
    return {
        "success": True,
        "strategy_used": "browser_render",
        "review_system": "Judge.me",
        "elapsed_ms": 960,
        "product_url": url,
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
            "description": "  A sturdy desk. ",
            "breadcrumbs": ["Home", "Desks"],
            "color": "Oak",
            "material": "Solid oak",
            "dimensions": {"width": "140cm", "depth": "70cm"},
            "weight": "32 kg",
            "category": "Standing desks",
            "canonical_url": url,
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
            "image_only_fields": ["assembly"],
            "ocr_backlog_fields": ["assembly"],
        },
        "reviews": [
            {
                "raw_review_id": f"success-{index}",
                "author": f"Reviewer {index}",
                "date": f"2026-01-{index:02d}",
                "rating": 5 if index % 2 else 4,
                "content": f"Review {index} for Desk Pro Max",
            }
            for index in range(1, 11)
        ],
        "comments_count": 10,
        "diagnostics": {"stop_reason": "target_reached"},
    }


def _build_product_failure_response(url: str) -> dict[str, Any]:
    return {
        "success": False,
        "failure_type": "PRODUCT_DATA_EXTRACTION_FAILED",
        "strategy_used": "browser_render",
        "review_system": "Judge.me",
        "elapsed_ms": 1100,
        "product_url": url,
        "product": {
            "brand": "Example",
            "price": 499,
            "currency": "EUR",
            "availability": "in_stock",
        },
        "product_evidence": {
            "field_sources": {"brand": "dom"},
            "missing_fields": ["title"],
            "missing_required_fields": ["title"],
            "failure_category": "missing_required_fields",
            "failure_fields": ["title"],
            "confidence": 0.11,
            "jsonld": {"offers": {"price": "499.90"}},
            "hydration_data": {"product": {"id": "prod-001"}},
            "selector_hits": [{"selector": ".product-title"} for _ in range(20)],
            "api_response": {"items": [{"id": idx, "title": f"Desk {idx}"} for idx in range(15)]},
        },
        "raw_errors": {
            "exception_type": "ProductExtractionError",
            "exception_message": "missing required title",
        },
        "reviews": [
            {"author": "A", "date": "2026-01-01", "rating": 5, "content": "Nice"}
        ]
        * 3,
        "comments_count": 3,
        "diagnostics": {"stop_reason": "product_data_extraction_failed"},
    }


def _build_pagination_failure_response(url: str) -> dict[str, Any]:
    return {
        "success": False,
        "failure_type": "PAGINATION_FAILED",
        "strategy_used": "browser_render",
        "review_system": "Judge.me",
        "elapsed_ms": 1240,
        "product_url": url,
        "product": {
            "title": "Desk Pro Max",
            "brand": "Example",
            "price": "499.90",
            "currency": "EUR",
            "availability": "in_stock",
            "rating": "4.8",
            "review_count": "42",
            "sku": "DP-001",
        },
        "reviews": [
            {"author": "A", "date": "2026-01-01", "rating": 5, "content": "Nice"},
            {"author": "B", "date": "2026-01-02", "rating": 4, "content": "Solid"},
        ],
        "comments_count": 2,
        "raw_error_type": "PaginationError",
        "raw_error_message": "next page returned 500",
        "diagnostics": {
            "stop_reason": "pagination_failed",
            "pagination_detected": True,
            "observed_page_numbers": [1],
            "next_page_url": f"{url}?page=2",
            "pagination_error": "next page returned 500",
        },
    }
