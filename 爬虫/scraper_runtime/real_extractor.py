from __future__ import annotations

from html import unescape
from time import monotonic
from typing import Any
from urllib import error, parse, request as urllib_request
import json
import os
import re


FEZIBO_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Safari/537.36"
)


class RealExtractionError(RuntimeError):
    def __init__(self, failure_type: str, message: str, *, raw_errors: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.failure_type = failure_type
        self.raw_errors = raw_errors or {}


def extract_reviews(payload: dict[str, Any]) -> dict[str, Any]:
    started = monotonic()
    product_url = str(payload.get("product_url") or payload.get("url") or "").strip()
    if not product_url:
        raise RealExtractionError(
            "CONFIG_EXTRACTION_FAILED",
            "product_url is required",
            raw_errors={"exception_type": "ConfigExtractionError", "exception_message": "product_url is required"},
        )

    html = _http_get_text(product_url)

    # Try Judge.me first
    judgeme_context = _merge_product_detail_context(_extract_judgeme_context(html, product_url=product_url), html, product_url)
    if _judgeme_context_ready(judgeme_context):
        return _extract_judgeme_reviews(payload, product_url=product_url, context=judgeme_context, started=started)

    # Try Yotpo
    from scraper_runtime.yotpo_extractor import extract_yotpo_context, yotpo_context_ready
    yotpo_context = _merge_product_detail_context(extract_yotpo_context(html, product_url=product_url), html, product_url)
    if yotpo_context_ready(yotpo_context):
        return _extract_yotpo_reviews(payload, product_url=product_url, context=yotpo_context, started=started)

    # Try Reviews.io
    from scraper_runtime.reviewsio_extractor import extract_reviewsio_context, reviewsio_context_ready
    reviewsio_context = _merge_product_detail_context(extract_reviewsio_context(html, product_url=product_url), html, product_url)
    if reviewsio_context_ready(reviewsio_context):
        return _extract_reviewsio_reviews(payload, product_url=product_url, context=reviewsio_context, started=started)

    loox_context = _merge_product_detail_context(_extract_loox_context(html, product_url=product_url), html, product_url)
    if _loox_context_ready(loox_context):
        return _extract_loox_reviews(payload, product_url=product_url, context=loox_context, started=started)

    # Try Ikea (custom system)
    from scraper_runtime.ikea_extractor import extract_ikea_context, ikea_context_ready
    ikea_context = _merge_product_detail_context(extract_ikea_context(html, product_url=product_url), html, product_url)
    if ikea_context_ready(ikea_context):
        return _extract_ikea_reviews(payload, product_url=product_url, context=ikea_context, started=started)

    context = _merge_product_detail_context(_extract_fezibo_context(html, product_url=product_url), html, product_url)
    if _fezibo_context_ready(context):
        return _extract_fezibo_reviews(payload, product_url=product_url, context=context, started=started)

    # 增强错误信息：收集更多诊断数据
    detected_systems = []
    if judgeme_context.get("shop_domain"):
        detected_systems.append("Judge.me (partial)")
    if loox_context.get("widget_key"):
        detected_systems.append("Loox (partial)")
    if context.get("shop_key"):
        detected_systems.append("Fezibo (partial)")

    # 尝试检测其他常见评论系统
    if "judgeme" in html.lower() or "judge.me" in html.lower():
        if "Judge.me (partial)" not in detected_systems:
            detected_systems.append("Judge.me (detected in HTML)")
    if "yotpo" in html.lower():
        detected_systems.append("Yotpo (detected in HTML)")
    if "reviews.io" in html.lower() or "reviewsio" in html.lower():
        detected_systems.append("Reviews.io (detected in HTML)")
    if "stamped.io" in html.lower() or "stampedio" in html.lower():
        detected_systems.append("Stamped.io (detected in HTML)")
    if "okendo" in html.lower():
        detected_systems.append("Okendo (detected in HTML)")
    if "trustpilot" in html.lower():
        detected_systems.append("Trustpilot (detected in HTML)")
    if "reviews-widget" in html.lower() or "product-reviews" in html.lower():
        if not detected_systems:  # 只在没有其他系统时添加
            detected_systems.append("Generic review widget")

    raise RealExtractionError(
        "CONFIG_EXTRACTION_FAILED",
        "unsupported review system or missing provider configuration on page",
        raw_errors={
            "exception_type": "ConfigExtractionError",
            "exception_message": "unsupported review system or missing provider configuration on page",
            "detected_systems": detected_systems,
            "judgeme_context": {
                "shop_domain": judgeme_context.get("shop_domain"),
                "product_id": judgeme_context.get("product_id"),
                "api_token": judgeme_context.get("api_token"),
            },
            "loox_context": {
                "widget_key": loox_context.get("widget_key"),
                "product_id": loox_context.get("product_id"),
                "loox_hash": loox_context.get("loox_hash"),
            },
            "fezibo_context": {
                "shop_key": context.get("shop_key"),
                "product_group_id": context.get("product_group_id"),
                "has_product_id_map": bool(context.get("d2c_product_id_map")),
            },
            "page_url": product_url,
            "html_length": len(html),
            "html_snippet": html[:1000] if len(html) > 0 else "",
        },
    )


def _extract_yotpo_reviews(
    payload: dict[str, Any],
    *,
    product_url: str,
    context: dict[str, Any],
    started: float,
) -> dict[str, Any]:
    from scraper_runtime.yotpo_extractor import fetch_yotpo_reviews

    review_limit = int(payload.get("review_limit") or 50)
    app_key = context.get("app_key")
    product_id = context.get("product_id")

    reviews, total = fetch_yotpo_reviews(app_key, product_id, review_limit)

    elapsed_ms = int((monotonic() - started) * 1000)

    product = _build_product(context, product_id=str(product_id or ""), review_count=total or 0)

    task_result_status = "success_available_exhausted"
    if len(reviews) >= review_limit:
        task_result_status = "success_target_reached"

    return {
        "success": True,
        "strategy_used": "yotpo_api",
        "review_system": "Yotpo",
        "elapsed_ms": elapsed_ms,
        "product_url": product_url,
        "product": product,
        "product_evidence": {
            "field_sources": {
                "title": "jsonld",
                "review_count": "yotpo_api",
                "product_id": "yotpo_context",
            },
            "product_url": product_url,
            "confidence": 0.95,
        },
        "reviews": reviews,
        "comments_count": len(reviews),
        "task_result_status": task_result_status,
        "diagnostics": {
            "review_system": "Yotpo",
            "app_key": app_key,
            "product_id": product_id,
            "total_reviews": total,
            "source_api": "yotpo-api",
            "extraction_method": "api",
        },
    }


def _extract_reviewsio_reviews(
    payload: dict[str, Any],
    *,
    product_url: str,
    context: dict[str, Any],
    started: float,
) -> dict[str, Any]:
    from scraper_runtime.reviewsio_extractor import fetch_reviewsio_reviews

    review_limit = int(payload.get("review_limit") or 50)
    store = context.get("store")
    sku = context.get("sku")

    reviews, total = fetch_reviewsio_reviews(store, sku, review_limit)

    elapsed_ms = int((monotonic() - started) * 1000)
    title_source = context.get("title_source") or "jsonld"

    product = _build_product(context, product_id="", review_count=total or 0)
    if sku:
        product["sku"] = sku

    task_result_status = "success_available_exhausted"
    if len(reviews) >= review_limit:
        task_result_status = "success_target_reached"

    return {
        "success": True,
        "strategy_used": "reviewsio_api",
        "review_system": "Reviews.io",
        "elapsed_ms": elapsed_ms,
        "product_url": product_url,
        "product": product,
        "product_evidence": {
            "field_sources": {
                "title": title_source,
                "review_count": "reviewsio_api",
                "sku": "reviewsio_context",
            },
            "product_url": product_url,
            "confidence": 0.95,
        },
        "reviews": reviews,
        "comments_count": len(reviews),
        "task_result_status": task_result_status,
        "diagnostics": {
            "review_system": "Reviews.io",
            "store": store,
            "sku": sku,
            "total_reviews": total,
            "source_api": "reviewsio-api",
            "extraction_method": "api",
        },
    }


def _extract_fezibo_reviews(
    payload: dict[str, Any],
    *,
    product_url: str,
    context: dict[str, Any],
    started: float,
) -> dict[str, Any]:
    product_id_map = context.get("d2c_product_id_map") or {}

    product_group_id = _first_non_empty(
        context.get("product_group_id"),
        context.get("shopify_product_id"),
        context.get("render_product_id"),
    )
    if product_group_id in (None, ""):
        raise RealExtractionError(
            "PRODUCT_ID_MISSING",
            "unable to locate product id map on page",
            raw_errors={
                "exception_type": "ProductIdExtractionError",
                "exception_message": "missing product id in page context",
                "context_keys": list(context.keys()),
                "product_id_map": product_id_map,
                "attempted_fields": ["product_group_id", "shopify_product_id", "render_product_id"],
                "page_url": product_url,
            },
        )

    d2c_product_id = product_id_map.get(str(product_group_id))
    if d2c_product_id in (None, ""):
        raise RealExtractionError(
            "PRODUCT_ID_MAPPING_FAILED",
            f"unable to map product id {product_group_id}",
            raw_errors={
                "exception_type": "ProductIdMappingError",
                "exception_message": f"missing D2cProductIdMap entry for {product_group_id}",
                "product_group_id": str(product_group_id),
                "available_mappings": list(product_id_map.keys())[:10] if product_id_map else [],
                "product_id_map_size": len(product_id_map) if product_id_map else 0,
                "page_url": product_url,
            },
        )

    shop_key = str(context.get("shop_key") or "de").strip() or "de"
    api_base = _fezibo_api_base(shop_key)
    page_size = _review_page_size(payload)
    review_mode = str(payload.get("review_mode") or "count").strip() or "count"
    review_limit = _review_limit(payload)
    if review_mode == "all":
        review_limit = 10_000

    reviews, diagnostics, api_total = _fetch_reviews(
        api_base=api_base,
        shop_key=shop_key,
        product_id=str(d2c_product_id),
        page_size=page_size,
        review_limit=review_limit,
        product_url=product_url,
    )

    product = _build_product(context, product_id=str(d2c_product_id), review_count=api_total or len(reviews))
    product_evidence = _build_product_evidence(context, product, product_url=product_url, api_total=api_total)
    elapsed_ms = int((monotonic() - started) * 1000)

    if not reviews and api_total == 0:
        return {
            "success": False,
            "failure_type": "NO_PRODUCT_REVIEWS_AVAILABLE",
            "strategy_used": "fezibo_review_api",
            "review_system": "Fezibo UGC",
            "elapsed_ms": elapsed_ms,
            "product_url": product_url,
            "product": product,
            "product_evidence": product_evidence,
            "reviews": [],
            "comments_count": 0,
            "raw_errors": {
                "exception_type": "NoProductReviewsError",
                "exception_message": "no product reviews available",
            },
            "diagnostics": {
                **diagnostics,
                "field_sources": product_evidence.get("field_sources_preview") or [],
                "jsonld": context.get("jsonld") or {},
                "jsonld_review_count": api_total if api_total is not None else len(reviews),
                "jsonld_reviews_detected": bool(api_total if api_total is not None else len(reviews)),
                "embedded_review_data_detected": True,
                "stop_reason": "page_has_no_reviews",
                "source_product_id": str(d2c_product_id),
                "source_shopify_product_id": str(product_group_id),
                "shop_key": shop_key,
                "config_source": "remix_context",
                "config_fields": ["shopKey", "D2cProductIdMap"],
                "page_claimed_review_count": 0,
                "review_count_hint": 0,
            },
        }

    target = _review_limit(payload) if review_mode == "count" else len(reviews)
    target_reached = review_mode == "count" and len(reviews) >= target
    available_exhausted = diagnostics["stop_reason"] == "site_visible_reviews_exhausted"

    return {
        "success": True,
        "strategy_used": "fezibo_review_api",
        "review_system": "Fezibo UGC",
        "elapsed_ms": elapsed_ms,
        "product_url": product_url,
        "product": product,
        "product_evidence": product_evidence,
        "reviews": reviews,
        "comments_count": len(reviews),
        "task_result_status": "success_target_reached" if target_reached else "success_available_exhausted",
        "diagnostics": {
            **diagnostics,
            "field_sources": product_evidence.get("field_sources_preview") or [],
            "jsonld": context.get("jsonld") or {},
            "jsonld_review_count": api_total if api_total is not None else len(reviews),
            "jsonld_reviews_detected": bool(api_total if api_total is not None else len(reviews)),
            "embedded_review_data_detected": True,
            "source_product_id": str(d2c_product_id),
            "source_shopify_product_id": str(product_group_id),
            "shop_key": shop_key,
            "config_source": "remix_context",
            "config_fields": ["shopKey", "D2cProductIdMap"],
            "page_claimed_review_count": api_total if api_total is not None else len(reviews),
            "review_count_hint": api_total if api_total is not None else len(reviews),
            "available_exhausted": available_exhausted,
            "full_crawl_reached": available_exhausted,
        },
    }


def _extract_judgeme_reviews(
    payload: dict[str, Any],
    *,
    product_url: str,
    context: dict[str, Any],
    started: float,
) -> dict[str, Any]:
    shop_domain = context.get("shop_domain")
    product_id = context.get("product_id")
    primary_language = context.get("primary_language")

    page_size = _review_page_size(payload)
    widget_page_size = _coerce_int(context.get("judgeme_per_page"))
    if widget_page_size:
        page_size = widget_page_size
    review_mode = str(payload.get("review_mode") or "count").strip() or "count"
    review_limit = _review_limit(payload)
    if review_mode == "all":
        review_limit = 10_000

    reviews = []
    diagnostics = {}
    total_count = 0
    api_failed = False
    api_returned_zero = False

    # 只有当同时有shop_domain和product_id时才尝试API
    if shop_domain and product_id:
        try:
            reviews, diagnostics, total_count = _fetch_judgeme_reviews(
                shop_domain=shop_domain,
                product_id=product_id,
                shop_url=context.get("shop_url"),
                primary_language=primary_language,
                page_size=page_size,
                review_limit=review_limit,
                product_url=product_url,
            )
            # 检查API是否返回了0条评论（可能是因为API权限问题）
            if not reviews and diagnostics.get("extraction_method") != "html_fallback":
                api_returned_zero = True
        except Exception as e:
            # API失败，标记以便fallback到HTML
            api_failed = True
            print(f"[Judge.me] API failed: {e}, will try HTML fallback")

    # 如果API失败、返回0条、或者根本没有product_id，尝试HTML解析
    should_try_html = (
        api_failed or
        api_returned_zero or
        not product_id or
        (diagnostics.get("extraction_method") == "html_fallback")  # API内部已经尝试过HTML
    )

    # 避免重复HTML解析（如果API内部已经尝试过）
    if should_try_html and diagnostics.get("extraction_method") != "html_fallback":
        print(f"[Judge.me] Trying HTML fallback for {product_url[:50]}...")
        from scraper_runtime.judgeme_html_parser import (
            extract_judgeme_reviews_from_html,
            extract_total_review_count_from_html,
        )

        page_html = _http_get_text(product_url)
        html_reviews = extract_judgeme_reviews_from_html(page_html, product_url)

        if html_reviews:
            print(f"[Judge.me] HTML fallback found {len(html_reviews)} reviews")
            reviews = html_reviews[:review_limit]
            html_total = extract_total_review_count_from_html(page_html)
            if html_total is not None:
                total_count = html_total
            else:
                total_count = len(html_reviews)

            diagnostics = {
                "review_system": "Judge.me",
                "pagination_detected": False,
                "pagination_attempts": 1,
                "pagination_successes": 1,
                "pagination_depth_observed": 1,
                "observed_page_numbers": [1],
                "pagination_param_keys": ["html_parse"],
                "intercepted_api_urls": [product_url],
                "intercepted_review_response_count": 1,
                "page_claimed_review_count": total_count,
                "review_count_hint": total_count,
                "stop_reason": "target_reached" if len(reviews) >= review_limit else "site_visible_reviews_exhausted",
                "source_api": "judgeme-html-parsed",
                "extraction_method": "html_fallback",
                "api_failed": api_failed,
                "api_returned_zero": api_returned_zero,
            }
        else:
            print(f"[Judge.me] HTML fallback found no reviews")

    product = _build_product(context, product_id=str(product_id) if product_id else "", review_count=total_count or len(reviews))
    product_evidence = _build_product_evidence(context, product, product_url=product_url, api_total=total_count)
    elapsed_ms = int((monotonic() - started) * 1000)

    if not reviews and total_count == 0:
        return {
            "success": False,
            "failure_type": "NO_PRODUCT_REVIEWS_AVAILABLE",
            "strategy_used": "judgeme_api",
            "review_system": "Judge.me",
            "elapsed_ms": elapsed_ms,
            "product_url": product_url,
            "product": product,
            "product_evidence": product_evidence,
            "reviews": [],
            "comments_count": 0,
            "raw_errors": {
                "exception_type": "NoProductReviewsError",
                "exception_message": "no product reviews available on Judge.me",
            },
            "diagnostics": {
                **diagnostics,
                "stop_reason": "page_has_no_reviews",
                "source_product_id": str(product_id) if product_id else "",
                "shop_domain": shop_domain,
            },
        }

    target = _review_limit(payload) if review_mode == "count" else len(reviews)
    target_reached = review_mode == "count" and len(reviews) >= target
    available_exhausted = diagnostics.get("stop_reason") == "site_visible_reviews_exhausted"

    return {
        "success": True,
        "strategy_used": "judgeme_api",
        "review_system": "Judge.me",
        "elapsed_ms": elapsed_ms,
        "product_url": product_url,
        "product": product,
        "product_evidence": product_evidence,
        "reviews": reviews,
        "comments_count": len(reviews),
        "task_result_status": "success_target_reached" if target_reached else "success_available_exhausted",
        "diagnostics": {
            **diagnostics,
            "stop_reason": "target_reached" if target_reached else "site_visible_reviews_exhausted",
            "available_exhausted": available_exhausted,
            "full_crawl_reached": available_exhausted,
            "source_product_id": str(product_id) if product_id else "",
            "shop_domain": shop_domain,
        },
    }


def _extract_loox_reviews(
    payload: dict[str, Any],
    *,
    product_url: str,
    context: dict[str, Any],
    started: float,
) -> dict[str, Any]:
    widget_key = str(context.get("widget_key") or "").strip()
    product_id = str(context.get("product_id") or "").strip()
    loox_hash = str(context.get("loox_hash") or int(monotonic() * 1000)).strip()
    page_size = max(_review_page_size(payload), 20)
    review_mode = str(payload.get("review_mode") or "count").strip() or "count"
    review_limit = _review_limit(payload)
    if review_mode == "all":
        review_limit = 10_000
    reviews, continuation, continuation_error = _fetch_loox_reviews(
        widget_key=widget_key,
        product_id=product_id,
        loox_hash=loox_hash,
        page_size=page_size,
        review_limit=review_limit,
        product_url=product_url,
    )
    total_reviews = _coerce_int(
        _first_non_empty(
            continuation.get("page_claimed_review_count"),
            context.get("review_count_hint"),
            len(reviews),
        )
    )
    total_reviews = total_reviews if total_reviews is not None else len(reviews)
    product = _build_product(context, product_id=product_id, review_count=total_reviews)
    product_evidence = _build_loox_product_evidence(
        context,
        product,
        product_url=product_url,
        total_reviews=total_reviews,
    )
    elapsed_ms = int((monotonic() - started) * 1000)
    common_diagnostics = {
        "review_system": "Loox",
        "pagination_detected": bool(continuation.get("pagination_detected")),
        "pagination_attempts": continuation.get("pagination_attempts"),
        "pagination_successes": continuation.get("pagination_successes"),
        "pagination_depth_observed": continuation.get("pagination_depth_observed"),
        "observed_page_numbers": continuation.get("observed_page_numbers"),
        "observed_limits": continuation.get("observed_limits"),
        "pagination_param_keys": continuation.get("pagination_param_keys") or ["h", "limit", "default_tab"],
        "pagination_param_samples": continuation.get("pagination_param_samples") or [{"h": loox_hash, "limit": page_size}],
        "intercepted_api_urls": continuation.get("intercepted_api_urls") or [],
        "intercepted_review_response_count": continuation.get("intercepted_review_response_count"),
        "page_claimed_review_count": total_reviews,
        "review_count_hint": total_reviews,
        "source_api": "loox_widget_reviews_html",
        "review_container_selector": "#looxReviews",
        "config_source": "loox_widget",
        "config_fields": ["widget_key", "product_id", "loox_hash"],
        "widget_key": widget_key,
        "shop_domain": context.get("shop_domain"),
        "loox_hash": loox_hash,
        "field_sources": product_evidence.get("field_sources_preview") or [],
        **continuation,
    }

    if not reviews and total_reviews == 0:
        return {
            "success": False,
            "failure_type": "NO_PRODUCT_REVIEWS_AVAILABLE",
            "strategy_used": "loox_widget_html",
            "review_system": "Loox",
            "elapsed_ms": elapsed_ms,
            "product_url": product_url,
            "product": product,
            "product_evidence": product_evidence,
            "reviews": [],
            "comments_count": 0,
            "raw_errors": {
                "exception_type": "NoProductReviewsError",
                "exception_message": "no product reviews available",
            },
            "diagnostics": {
                **common_diagnostics,
                "stop_reason": "page_has_no_reviews",
                "available_exhausted": True,
                "full_crawl_reached": True,
            },
        }

    if continuation_error is not None:
        return {
            "success": False,
            "failure_type": "LOAD_MORE_FAILED",
            "task_result_status": "partial_blocked",
            "strategy_used": "loox_widget_html",
            "review_system": "Loox",
            "elapsed_ms": elapsed_ms,
            "product_url": product_url,
            "product": product,
            "product_evidence": product_evidence,
            "reviews": reviews,
            "comments_count": len(reviews),
            "raw_errors": {
                "exception_type": "LoadMoreError",
                "exception_message": continuation_error,
            },
            "diagnostics": {
                **common_diagnostics,
                "stop_reason": "load_more_failed",
                "load_more_error": continuation_error,
                "available_exhausted": False,
                "full_crawl_reached": False,
            },
        }

    target = _review_limit(payload) if review_mode == "count" else len(reviews)
    target_reached = review_mode == "count" and len(reviews) >= target
    available_exhausted = not continuation.get("next_page_url") or len(reviews) >= total_reviews
    return {
        "success": True,
        "strategy_used": "loox_widget_html",
        "review_system": "Loox",
        "elapsed_ms": elapsed_ms,
        "product_url": product_url,
        "product": product,
        "product_evidence": product_evidence,
        "reviews": reviews,
        "comments_count": len(reviews),
        "task_result_status": "success_target_reached" if target_reached else "success_available_exhausted",
        "diagnostics": {
            **common_diagnostics,
            "stop_reason": "target_reached" if target_reached else "site_visible_reviews_exhausted",
            "available_exhausted": available_exhausted,
            "full_crawl_reached": available_exhausted,
        },
    }


def _extract_ikea_reviews(
    payload: dict[str, Any],
    *,
    product_url: str,
    context: dict[str, Any],
    started: float,
) -> dict[str, Any]:
    """提取Ikea评论（使用Playwright渲染后的HTML）"""
    from scraper_runtime.ikea_extractor import extract_ikea_reviews_from_html, extract_ikea_review_count

    review_limit = int(payload.get("review_limit") or 50)

    # Ikea需要Playwright渲染（已在_http_get_text中处理）
    html = _http_get_text(product_url)

    reviews = extract_ikea_reviews_from_html(html, product_url)
    total_count = extract_ikea_review_count(html)

    if total_count is None:
        total_count = len(reviews)

    # 限制返回的评论数
    reviews = reviews[:review_limit]

    product = _build_product(context, product_id=context.get("product_id", ""), review_count=total_count)
    product_evidence = _build_product_evidence(context, product, product_url=product_url, api_total=total_count)
    elapsed_ms = int((monotonic() - started) * 1000)

    if not reviews and total_count == 0:
        return {
            "success": False,
            "failure_type": "NO_PRODUCT_REVIEWS_AVAILABLE",
            "strategy_used": "ikea_html",
            "review_system": "Ikea",
            "elapsed_ms": elapsed_ms,
            "product_url": product_url,
            "product": product,
            "product_evidence": product_evidence,
            "reviews": [],
            "comments_count": 0,
            "raw_errors": {
                "exception_type": "NoProductReviewsError",
                "exception_message": "no product reviews available",
            },
            "diagnostics": {
                "review_system": "Ikea",
                "stop_reason": "page_has_no_reviews",
                "extraction_method": "html_with_playwright",
            },
        }

    return {
        "success": True,
        "strategy_used": "ikea_html",
        "review_system": "Ikea",
        "elapsed_ms": elapsed_ms,
        "product_url": product_url,
        "product": product,
        "product_evidence": product_evidence,
        "reviews": reviews,
        "comments_count": len(reviews),
        "task_result_status": "success_target_reached" if len(reviews) >= review_limit else "success_available_exhausted",
        "diagnostics": {
            "review_system": "Ikea",
            "total_reviews": total_count,
            "extraction_method": "html_with_playwright",
            "source_api": "ikea-html-parsed",
            "stop_reason": "target_reached" if len(reviews) >= review_limit else "site_visible_reviews_exhausted",
        },
    }


def _build_product(context: dict[str, Any], *, product_id: str, review_count: int) -> dict[str, Any]:
    jsonld = context.get("jsonld") or {}
    offers = jsonld.get("offers") if isinstance(jsonld.get("offers"), dict) else {}
    brand = jsonld.get("brand")
    if isinstance(brand, dict):
        brand = brand.get("name")
    aggregate_rating = jsonld.get("aggregateRating") if isinstance(jsonld.get("aggregateRating"), dict) else {}
    specs = _clean_mapping(context.get("specs"))
    dimensions = _clean_mapping(context.get("dimensions"))
    variants = context.get("variants") if isinstance(context.get("variants"), list) else []
    features = _clean_string_list(context.get("features"))
    return {
        "title": _first_non_empty(jsonld.get("name"), context.get("title")) or "",
        "brand": _first_non_empty(brand, context.get("brand")) or "",
        "price": _coerce_float(_first_non_empty(offers.get("price"), context.get("price"))),
        "currency": _first_non_empty(offers.get("priceCurrency"), context.get("currency")) or "",
        "availability": _first_non_empty(offers.get("availability"), context.get("availability")) or "",
        "rating": _coerce_float(_first_non_empty(aggregate_rating.get("ratingValue"), context.get("rating"))),
        "review_count": review_count,
        "sku": _first_non_empty(jsonld.get("sku"), context.get("sku")) or "",
        "product_id": product_id,
        "variants": variants,
        "specs": specs,
        "features": features,
        "description": _first_non_empty(context.get("description"), jsonld.get("description")) or "",
        "breadcrumbs": context.get("breadcrumbs") if isinstance(context.get("breadcrumbs"), list) else [],
        "color": _first_non_empty(context.get("color"), _spec_value(specs, "color", "colour", "farbe")),
        "material": _first_non_empty(context.get("material"), _spec_value(specs, "material", "materials", "materialien")),
        "dimensions": dimensions,
        "weight": _first_non_empty(context.get("weight"), _spec_value(specs, "weight", "gewicht")),
        "category": _first_non_empty(context.get("category"), _extract_category_from_breadcrumbs(context.get("breadcrumbs"))),
        "canonical_url": context.get("canonical_url") or "",
    }


def _build_product_evidence(
    context: dict[str, Any],
    product: dict[str, Any],
    *,
    product_url: str,
    api_total: int | None,
) -> dict[str, Any]:
    field_sources = [
        {"field": "title", "source": "jsonld", "value": product.get("title")},
        {"field": "brand", "source": "jsonld", "value": product.get("brand")},
        {"field": "price", "source": "jsonld", "value": product.get("price")},
        {"field": "currency", "source": "jsonld", "value": product.get("currency")},
        {"field": "availability", "source": "jsonld", "value": product.get("availability")},
        {"field": "rating", "source": "jsonld.aggregateRating", "value": product.get("rating")},
        {"field": "review_count", "source": "ugc_api.total", "value": api_total},
        {"field": "sku", "source": "jsonld", "value": product.get("sku")},
        {"field": "product_id", "source": "D2cProductIdMap", "value": product.get("product_id")},
        {"field": "description", "source": "jsonld", "value": product.get("description")},
        {"field": "variants", "source": "product_options", "value": product.get("variants")},
        {"field": "specs", "source": "product_detail_dom", "value": product.get("specs")},
        {"field": "color", "source": "product_options_or_specs", "value": product.get("color")},
        {"field": "material", "source": "product_specs", "value": product.get("material")},
        {"field": "dimensions", "source": "product_specs", "value": product.get("dimensions")},
        {"field": "weight", "source": "product_specs", "value": product.get("weight")},
    ]
    return {
        "field_sources": {item["field"]: item["source"] for item in field_sources},
        "missing_fields": [],
        "missing_required_fields": [],
        "product_detail_image_only": False,
        "product_url": product_url,
        "confidence": 0.96,
        "has_product_images": False,
        "raw_product_fields": {},
        "jsonld": context.get("jsonld") or {},
        "hydration_data": {
            "shop_key": context.get("shop_key"),
            "d2c_product_id_map": context.get("d2c_product_id_map") or {},
        },
        "api_response": {
            "total": api_total,
        },
        "field_sources_preview": field_sources,
    }


def _build_loox_product_evidence(
    context: dict[str, Any],
    product: dict[str, Any],
    *,
    product_url: str,
    total_reviews: int,
) -> dict[str, Any]:
    field_sources = [
        {"field": "title", "source": "jsonld", "value": product.get("title")},
        {"field": "brand", "source": "jsonld", "value": product.get("brand")},
        {"field": "price", "source": "jsonld", "value": product.get("price")},
        {"field": "currency", "source": "jsonld", "value": product.get("currency")},
        {"field": "availability", "source": "jsonld", "value": product.get("availability")},
        {"field": "rating", "source": "jsonld.aggregateRating", "value": product.get("rating")},
        {"field": "review_count", "source": "loox_widget", "value": total_reviews},
        {"field": "sku", "source": "jsonld", "value": product.get("sku")},
        {"field": "product_id", "source": "looxReviews.data-product-id", "value": product.get("product_id")},
        {"field": "description", "source": "jsonld", "value": product.get("description")},
        {"field": "variants", "source": "product_options", "value": product.get("variants")},
        {"field": "specs", "source": "product_detail_dom", "value": product.get("specs")},
        {"field": "color", "source": "product_options_or_specs", "value": product.get("color")},
        {"field": "material", "source": "product_specs", "value": product.get("material")},
        {"field": "dimensions", "source": "product_specs", "value": product.get("dimensions")},
        {"field": "weight", "source": "product_specs", "value": product.get("weight")},
    ]
    return {
        "field_sources": {item["field"]: item["source"] for item in field_sources},
        "missing_fields": [],
        "missing_required_fields": [],
        "product_detail_image_only": False,
        "product_url": product_url,
        "confidence": 0.94,
        "has_product_images": False,
        "raw_product_fields": {},
        "jsonld": context.get("jsonld") or {},
        "hydration_data": {
            "widget_key": context.get("widget_key"),
            "product_id": context.get("product_id"),
            "loox_hash": context.get("loox_hash"),
            "shop_domain": context.get("shop_domain"),
        },
        "api_response": {
            "total": total_reviews,
        },
        "field_sources_preview": field_sources,
    }


def _merge_product_detail_context(context: dict[str, Any], html: str, product_url: str) -> dict[str, Any]:
    details = _extract_product_detail_context(html, product_url=product_url)
    merged = dict(context or {})

    for key in ("jsonld", "canonical_url", "category", "color", "material", "weight"):
        if merged.get(key) in (None, "", [], {}):
            merged[key] = details.get(key)

    detail_description = _clean_detail_text(details.get("description"))
    merged_description = _clean_detail_text(merged.get("description"))
    if detail_description and (not merged_description or len(detail_description) > len(merged_description)):
        merged["description"] = detail_description

    for key in ("specs", "dimensions"):
        combined = _clean_mapping(details.get(key))
        combined.update(_clean_mapping(merged.get(key)))
        merged[key] = combined

    merged["variants"] = _dedupe_variants(
        (details.get("variants") if isinstance(details.get("variants"), list) else [])
        + (merged.get("variants") if isinstance(merged.get("variants"), list) else [])
    )
    merged["features"] = _dedupe_strings(
        _clean_string_list(details.get("features")) + _clean_string_list(merged.get("features"))
    )

    if not isinstance(merged.get("breadcrumbs"), list) or not merged.get("breadcrumbs"):
        merged["breadcrumbs"] = details.get("breadcrumbs") or []

    return merged


def _extract_product_detail_context(html: str, *, product_url: str = "") -> dict[str, Any]:
    jsonld = _extract_product_jsonld(html)
    shopify_product = _extract_shopify_product_json(html)
    detail_html = _strip_product_detail_noise(html)
    shopify_option_variants = _extract_shopify_product_option_variants(shopify_product)
    specs: dict[str, Any] = {}
    specs.update(_extract_jsonld_specs(jsonld))
    specs.update(_extract_shopify_specs(shopify_product))
    specs.update(_extract_table_specs(detail_html))
    specs.update(_extract_definition_specs(detail_html))
    specs.update(_extract_div_specs(detail_html))
    specs.update(_extract_list_specs(detail_html))

    variants = _dedupe_variants(
        _extract_jsonld_variants(jsonld)
        + shopify_option_variants
        + _extract_select_variants(detail_html)
        + _extract_data_option_variants(detail_html)
        + _extract_custom_option_variants(detail_html)
        + _extract_shopify_product_variants(detail_html)
    )
    dimensions = _dimensions_from_jsonld(jsonld)
    dimensions.update(_dimensions_from_specs(specs))
    breadcrumbs = _extract_breadcrumbs(html)
    category = _first_non_empty(jsonld.get("category"), _extract_category_from_breadcrumbs(breadcrumbs))
    canonical_url = _first_non_empty(
        _extract_meta_content(html, "canonical"),
        _extract_meta_content(html, "og:url"),
        product_url,
    )
    description = _first_non_empty(
        _extract_shopify_description(shopify_product),
        _extract_product_description_from_dom(detail_html),
        jsonld.get("description"),
        _extract_meta_content(html, "description"),
        _extract_meta_content(html, "og:description"),
    )
    features = _dedupe_strings(
        _extract_product_features(detail_html)
        + _extract_feature_sentences_from_description(description)
        + _extract_feature_rows_from_specs(specs)
    )[:12]

    return {
        "jsonld": jsonld,
        "description": description,
        "canonical_url": canonical_url,
        "category": category,
        "breadcrumbs": breadcrumbs,
        "variants": variants,
        "specs": specs,
        "features": features,
        "dimensions": dimensions,
        "color": _first_non_empty(
            _format_multi_option_value(_spec_value(specs, "color", "colour", "farbe", "farben")),
            _variant_values_for_names(shopify_option_variants, ("frame color", "gestellfarbe"), limit=2),
            _variant_values_for_names(variants, ("frame color", "gestellfarbe", "gestell"), limit=3),
            _variant_values_for_names(
                shopify_option_variants,
                ("color", "colour", "farbe"),
                exclude_names=("desktop", "tischplatte", "material", "wood", "holz"),
                limit=2,
            ),
            jsonld.get("color"),
            _variant_values_for_names(
                variants,
                ("color", "colour", "farbe"),
                exclude_names=("desktop", "tischplatte", "material", "wood", "holz"),
                limit=2,
            ),
        ),
        "material": _first_non_empty(
            _format_jsonld_quantity(jsonld.get("material")),
            _spec_value(specs, "material", "materials", "materialien"),
            _variant_values_for_names(
                shopify_option_variants,
                ("desktop material", "material", "materials", "tischplattenmaterial", "tischplattenfarbe", "wood", "holz"),
                exclude_names=("frame", "gestell", "size", "groesse", "größe"),
                limit=8,
                value_filter=_looks_like_material_option_value,
            ),
            _variant_values_for_names(
                variants,
                ("desktop material", "material", "materials", "tischplattenmaterial", "tischplattenfarbe", "wood", "holz"),
                exclude_names=("frame", "gestell", "size", "groesse", "größe"),
                limit=8,
                value_filter=_looks_like_material_option_value,
            ),
        ),
        "weight": _first_non_empty(
            _extract_shopify_weight(shopify_product),
            _format_jsonld_quantity(jsonld.get("weight")),
            _spec_value(specs, "weight", "gewicht"),
        ),
    }


def _extract_jsonld_specs(jsonld: dict[str, Any]) -> dict[str, Any]:
    specs: dict[str, Any] = {}
    properties = jsonld.get("additionalProperty")
    if isinstance(properties, dict):
        properties = [properties]
    if isinstance(properties, list):
        for item in properties:
            if not isinstance(item, dict):
                continue
            key = _clean_detail_text(_first_non_empty(item.get("name"), item.get("propertyID"), item.get("identifier")))
            value = _format_jsonld_quantity(_first_non_empty(item.get("value"), item.get("description")))
            if key and value:
                specs[key] = value
    for jsonld_key, label in (
        ("color", "Color"),
        ("material", "Material"),
        ("width", "Width"),
        ("depth", "Depth"),
        ("height", "Height"),
        ("weight", "Weight"),
        ("size", "Size"),
    ):
        value = _format_jsonld_quantity(jsonld.get(jsonld_key))
        if value and label not in specs:
            specs[label] = value
    return specs


def _extract_jsonld_variants(jsonld: dict[str, Any]) -> list[dict[str, str]]:
    variants: list[dict[str, str]] = []
    for key, label in (("color", "Color"), ("size", "Size"), ("material", "Material")):
        value = _format_jsonld_quantity(jsonld.get(key))
        if value:
            for item in _split_option_values(value):
                variants.append({"name": label, "value": item})
    return variants


def _extract_table_specs(html: str) -> dict[str, str]:
    specs: dict[str, str] = {}
    for row_match in re.finditer(r"<tr\b[^>]*>([\s\S]*?)</tr>", html, flags=re.IGNORECASE):
        row_html = row_match.group(1)
        cells = re.findall(r"<(?:th|td)\b[^>]*>([\s\S]*?)</(?:th|td)>", row_html, flags=re.IGNORECASE)
        if len(cells) < 2:
            continue
        key = _clean_spec_key(cells[0])
        value = _clean_detail_text(" ".join(_strip_html(cell) for cell in cells[1:]))
        if _valid_detail_pair(key, value):
            specs[key] = value
    return specs


def _extract_definition_specs(html: str) -> dict[str, str]:
    specs: dict[str, str] = {}
    pattern = re.compile(
        r"<dt\b[^>]*>([\s\S]*?)</dt>\s*<dd\b[^>]*>([\s\S]*?)</dd>",
        flags=re.IGNORECASE,
    )
    for match in pattern.finditer(html):
        key = _clean_spec_key(match.group(1))
        value = _clean_detail_text(match.group(2))
        if _valid_detail_pair(key, value):
            specs[key] = value
    return specs


def _extract_div_specs(html: str) -> dict[str, str]:
    specs: dict[str, str] = {}
    cell_pattern = re.compile(
        r"<div\b[^>]*class=[\"'][^\"']*(?:tw-w-1/3|w-1/3|font-bold)[^\"']*[\"'][^>]*>([\s\S]*?)</div>\s*"
        r"<div\b[^>]*class=[\"'][^\"']*(?:tw-w-2/3|w-2/3|description)[^\"']*[\"'][^>]*>([\s\S]*?)</div>",
        flags=re.IGNORECASE,
    )
    for cell_match in cell_pattern.finditer(html):
        key = _clean_spec_key(cell_match.group(1))
        value = _clean_detail_text(cell_match.group(2))
        if _valid_detail_pair(key, value):
            specs[key] = value
    return specs


def _extract_list_specs(html: str) -> dict[str, str]:
    specs: dict[str, str] = {}
    for match in re.finditer(r"<li\b[^>]*>([\s\S]*?)</li>", html, flags=re.IGNORECASE):
        text = _clean_detail_text(match.group(1))
        if not text or ":" not in text:
            continue
        key, value = text.split(":", 1)
        key = _clean_spec_key(key)
        value = _clean_detail_text(value)
        if _valid_detail_pair(key, value):
            specs[key] = value
    return specs


def _extract_select_variants(html: str) -> list[dict[str, str]]:
    variants: list[dict[str, str]] = []
    for match in re.finditer(r"<select\b([^>]*)>([\s\S]*?)</select>", html, flags=re.IGNORECASE):
        attrs = _html_attrs(match.group(1))
        name = _clean_detail_text(
            _first_non_empty(
                attrs.get("name"),
                attrs.get("aria-label"),
                attrs.get("data-option-name"),
                _label_for_control(html, attrs.get("id") or ""),
                "Option",
            )
        )
        for option in re.finditer(r"<option\b([^>]*)>([\s\S]*?)</option>", match.group(2), flags=re.IGNORECASE):
            option_attrs = _html_attrs(option.group(1))
            if "disabled" in option_attrs:
                continue
            value = _clean_detail_text(_first_non_empty(option_attrs.get("value"), option.group(2)))
            text = _clean_detail_text(option.group(2))
            if not value:
                value = text
            if not value or _looks_like_placeholder_option(value):
                continue
            variants.append({"name": name, "value": text or value})
    return variants


def _extract_data_option_variants(html: str) -> list[dict[str, str]]:
    variants: list[dict[str, str]] = []
    pattern = re.compile(
        r"<(?P<tag>button|span|div|li|a|label)\b(?P<attrs>[^>]*)>(?P<body>[\s\S]*?)</(?P=tag)>",
        flags=re.IGNORECASE,
    )
    for match in pattern.finditer(html):
        attrs = _html_attrs(match.group("attrs"))
        if not any(key in attrs for key in ("data-option-name", "data-option-value", "data-value")):
            continue
        name = _clean_detail_text(_first_non_empty(attrs.get("data-option-name"), attrs.get("data-name"), attrs.get("aria-label"), "Option"))
        value = _clean_detail_text(_first_non_empty(attrs.get("data-option-value"), attrs.get("data-value"), attrs.get("value"), match.group("body")))
        if _valid_data_option_variant(name, value):
            variants.append({"name": name, "value": value})
    for match in re.finditer(r"<input\b([^>]*)>", html, flags=re.IGNORECASE):
        attrs = _html_attrs(match.group(1))
        if not any(key in attrs for key in ("data-option-name", "data-option-value", "data-value")):
            continue
        name = _clean_detail_text(_first_non_empty(attrs.get("data-option-name"), attrs.get("name"), attrs.get("aria-label"), "Option"))
        value = _clean_detail_text(_first_non_empty(attrs.get("data-option-value"), attrs.get("data-value"), attrs.get("value")))
        if _valid_data_option_variant(name, value):
            variants.append({"name": name, "value": value})
    return variants


def _valid_data_option_variant(name: str, value: str) -> bool:
    if not value or _looks_like_placeholder_option(value):
        return False
    if _normalize_detail_key(name) == "option" and re.fullmatch(r"\d{1,3}", _normalize_detail_key(value)):
        return False
    return True


def _extract_custom_option_variants(html: str) -> list[dict[str, str]]:
    variants: list[dict[str, str]] = []
    block_pattern = re.compile(
        r"<div\b(?P<attrs>[^>]*)class=[\"'][^\"']*\boption-wrp\b[^\"']*[\"'][^>]*>(?P<body>[\s\S]*?)(?=<div\b[^>]*class=[\"'][^\"']*\boption-wrp\b|</section>|</form>|<section\b|$)",
        flags=re.IGNORECASE,
    )
    for match in block_pattern.finditer(html):
        block = match.group(0)
        class_value = _html_attrs(match.group("attrs")).get("class", "")
        name = _extract_custom_option_name(class_value, block)
        if not name:
            continue
        for value in _custom_option_values(block, name):
            variants.append({"name": name, "value": value})
    return _dedupe_variants(variants)


def _extract_custom_option_name(class_value: str, block: str) -> str:
    name = _extract_first_match(class_value, r"(?:^|\s)group-([^\s\"']+)")
    if name:
        return _clean_detail_text(name)
    text = _clean_detail_text(block)
    if ":" in text:
        return _clean_detail_text(text.split(":", 1)[0])
    return ""


def _custom_option_values(block: str, option_name: str) -> list[str]:
    values: list[str] = []
    for attr_name in ("alt", "title", "aria-label", "data-option-value", "data-value"):
        for value in re.findall(attr_name + r"=[\"']([^\"']+)[\"']", block, flags=re.IGNORECASE):
            clean = _clean_custom_option_value(value)
            if clean and _valid_custom_option_value(clean, option_name):
                values.append(clean)

    text = _clean_detail_text(block)
    label_pattern = re.compile(re.escape(option_name) + r"\s*:\s*([^+]+?)(?=\s{2,}|Zurück|Weiter|$)", flags=re.IGNORECASE)
    label_match = label_pattern.search(text)
    if label_match:
        for value in _split_custom_option_text_values(label_match.group(1)):
            if _valid_custom_option_value(value, option_name):
                values.append(value)
    return _dedupe_strings(values)[:20]


def _split_custom_option_text_values(value: str) -> list[str]:
    clean = _clean_detail_text(value)
    if not clean:
        return []
    size_matches = re.findall(r"\d{2,3}\s*x\s*\d{2,3}\s*cm(?:\s*\([^)]+\))?", clean, flags=re.IGNORECASE)
    if size_matches:
        return [_clean_detail_text(item) for item in size_matches]
    parts = re.split(r"\s{2,}|/|\||,", clean)
    return [_clean_detail_text(part) for part in parts if _clean_detail_text(part)]


def _clean_custom_option_value(value: str) -> str:
    text = _clean_detail_text(value)
    text = re.sub(r"\s*-\s*[€$£]\s*\d+[^\s]*.*$", "", text)
    return text


def _valid_custom_option_value(value: str, option_name: str) -> bool:
    normalized = _normalize_detail_key(value)
    normalized_name = _normalize_detail_key(option_name)
    if not normalized or _looks_like_placeholder_option(value):
        return False
    if normalized_name == "option" and re.fullmatch(r"\d{1,3}", normalized):
        return False
    if normalized in {"info", "info orange", "info circle", "arrow prev", "arrow next", "plus", "quantity"}:
        return False
    if normalized in {"zurueck", "zuruck", "weiter", "vergleich", "dekor"}:
        return False
    if normalized_name in {"masse", "maße", "size", "groesse", "größe"}:
        return bool(re.search(r"\d{2,3}\s*x\s*\d{2,3}\s*cm", value, flags=re.IGNORECASE))
    return len(value) <= 80


def _extract_shopify_product_variants(html: str) -> list[dict[str, str]]:
    variants: list[dict[str, str]] = []
    for payload in _extract_json_script_payloads(html):
        option_names: list[str] = []
        options = payload.get("options") if isinstance(payload, dict) else None
        if isinstance(options, list):
            for index, option in enumerate(options):
                if isinstance(option, dict):
                    name = _clean_detail_text(option.get("name") or f"Option {index + 1}")
                    values = option.get("values") if isinstance(option.get("values"), list) else []
                    for value in values:
                        clean_value = _clean_detail_text(value)
                        if name and clean_value and not _looks_like_placeholder_option(clean_value):
                            variants.append({"name": name, "value": clean_value})
                    option_names.append(name or f"Option {index + 1}")
                else:
                    name = _clean_detail_text(option)
                    if name:
                        option_names.append(name)
        raw_variants = payload.get("variants") if isinstance(payload, dict) else None
        if isinstance(raw_variants, list):
            for raw_variant in raw_variants:
                if not isinstance(raw_variant, dict):
                    continue
                for index in range(1, 4):
                    value = _clean_detail_text(raw_variant.get(f"option{index}"))
                    if not value or _looks_like_placeholder_option(value):
                        continue
                    name = option_names[index - 1] if len(option_names) >= index and option_names[index - 1] else f"Option {index}"
                    variants.append({"name": name, "value": value})
                title = _clean_detail_text(raw_variant.get("title"))
                if title and "/" in title and not option_names:
                    for index, value in enumerate(_split_option_values(title), start=1):
                        variants.append({"name": f"Option {index}", "value": value})
    return variants


def _extract_shopify_product_json(html: str) -> dict[str, Any]:
    for payload in _extract_json_script_payloads(html):
        if payload.get("variants") or payload.get("options") or payload.get("options_with_values"):
            return payload
    return {}


def _strip_product_detail_noise(html: str) -> str:
    """Remove promo/upsell blocks before product detail extraction."""
    cleaned = html
    block_pattern = re.compile(
        r"<(?P<tag>section|div|ul|ol|table|dl|aside|form)\b(?P<attrs>[^>]*)>[\s\S]*?</(?P=tag)>",
        flags=re.IGNORECASE,
    )
    previous = None
    while previous != cleaned:
        previous = cleaned
        cleaned = block_pattern.sub(
            lambda match: " " if _is_product_detail_noise_attrs(match.group("attrs")) else match.group(0),
            cleaned,
        )
    return cleaned


def _is_product_detail_noise_attrs(attrs_html: str) -> bool:
    attrs = _html_attrs(attrs_html)
    marker = _normalize_detail_key(
        " ".join(
            str(attrs.get(key) or "")
            for key in ("class", "id", "data-section-type", "data-testid", "data-block-type")
        )
    )
    if not marker:
        return False
    noise_phrases = (
        "add one discounts",
        "add one",
        "description list desktop",
        "quantity discount",
        "quantity discounts",
        "discount",
        "discounts",
        "rabatt",
        "bundle",
        "upsell",
        "cross sell",
        "cart drawer",
        "sticky add",
        "complementary",
        "recommendation",
        "gift",
        "promo",
        "promotion",
        "shipping",
        "delivery",
        "payment",
        "trust badge",
    )
    return any(phrase in marker for phrase in noise_phrases)


def _extract_shopify_product_option_variants(payload: dict[str, Any]) -> list[dict[str, str]]:
    variants: list[dict[str, str]] = []
    options_with_values = payload.get("options_with_values")
    if isinstance(options_with_values, list):
        for item in options_with_values:
            if not isinstance(item, dict):
                continue
            name = _clean_detail_text(item.get("name"))
            values = item.get("values") if isinstance(item.get("values"), list) else []
            for value in values:
                clean_value = _clean_detail_text(value)
                if name and clean_value and not _looks_like_placeholder_option(clean_value):
                    variants.append({"name": name, "value": clean_value})
    if variants:
        return variants

    option_names = payload.get("options") if isinstance(payload.get("options"), list) else []
    raw_variants = payload.get("variants") if isinstance(payload.get("variants"), list) else []
    for raw_variant in raw_variants:
        if not isinstance(raw_variant, dict):
            continue
        for index, option_name in enumerate(option_names, start=1):
            name = _clean_detail_text(option_name)
            value = _clean_detail_text(raw_variant.get(f"option{index}"))
            if name and value and not _looks_like_placeholder_option(value):
                variants.append({"name": name, "value": value})
    return variants


def _extract_shopify_description(payload: dict[str, Any]) -> str:
    return _clean_detail_text(payload.get("description"))


def _extract_shopify_weight(payload: dict[str, Any]) -> str:
    raw_weight = payload.get("weight")
    weight_int = _coerce_int(raw_weight)
    if weight_int in (None, 0):
        return ""
    kilograms = weight_int / 1000
    if abs(kilograms - round(kilograms)) < 0.001:
        return f"{int(round(kilograms))} kg"
    return f"{kilograms:.1f} kg"


def _extract_shopify_specs(payload: dict[str, Any]) -> dict[str, str]:
    return {}


def _extract_json_script_payloads(html: str) -> list[dict[str, Any]]:
    payloads: list[dict[str, Any]] = []
    pattern = re.compile(
        r"<script\b(?P<attrs>[^>]*)>(?P<body>[\s\S]*?)</script>",
        flags=re.IGNORECASE,
    )
    for match in pattern.finditer(html):
        attrs = _html_attrs(match.group("attrs"))
        script_type = (attrs.get("type") or "").lower()
        script_id = (attrs.get("id") or "").lower()
        if script_type != "application/json" and "productjson" not in script_id and "product-json" not in script_id:
            continue
        payload = _parse_json_document(match.group("body"))
        if isinstance(payload, dict):
            payloads.append(payload)
    return payloads


def _extract_product_description_from_dom(html: str) -> str:
    patterns = [
        r"<(?:section|div)\b[^>]*(?:product-description|product__description|product-single__description|rte|description)[^>]*>([\s\S]*?)</(?:section|div)>",
        r"<(?:section|div)\b[^>]*(?:product-details|product__details)[^>]*>([\s\S]*?)</(?:section|div)>",
    ]
    for pattern in patterns:
        for match in re.finditer(pattern, html, flags=re.IGNORECASE):
            block = _remove_nested_blocks(match.group(1), ("script", "style", "table", "dl", "ul", "ol", "select", "button"))
            paragraphs = [
                _clean_detail_text(item)
                for item in re.findall(r"<p\b[^>]*>([\s\S]*?)</p>", block, flags=re.IGNORECASE)
            ]
            clean = " ".join(item for item in paragraphs if _valid_description_text(item))
            if clean:
                return clean[:1200]
            fallback = _clean_detail_text(block)
            if _valid_description_text(fallback):
                return fallback[:1200]
    return ""


def _extract_product_features(html: str) -> list[str]:
    features: list[str] = []
    block_patterns = [
        r"<(?:section|div|ul|ol)\b[^>]*(?:feature|benefit|highlight|selling-point|product-feature)[^>]*>([\s\S]*?)</(?:section|div|ul|ol)>",
        r"<(?:section|div)\b[^>]*(?:product-details|product__details|description)[^>]*>([\s\S]*?)</(?:section|div)>",
    ]
    for pattern in block_patterns:
        for match in re.finditer(pattern, html, flags=re.IGNORECASE):
            block = match.group(1)
            for item in re.findall(r"<li\b[^>]*>([\s\S]*?)</li>", block, flags=re.IGNORECASE):
                feature = _clean_detail_text(item)
                if _valid_feature_text(feature):
                    features.append(feature)
            for item in re.findall(r"<(?:h3|h4|strong)\b[^>]*>([\s\S]*?)</(?:h3|h4|strong)>", block, flags=re.IGNORECASE):
                feature = _clean_detail_text(item)
                if _valid_feature_text(feature):
                    features.append(feature)
    return _dedupe_strings(features)[:12]


def _extract_feature_sentences_from_description(description: Any) -> list[str]:
    text = _clean_detail_text(description)
    if not text:
        return []
    sentences = [
        _clean_detail_text(item).strip(".。")
        for item in re.split(r"(?<=[.!?。！？])\s+", text)
    ]
    features: list[str] = []
    for sentence in sentences:
        if not _valid_feature_text(sentence):
            continue
        if _looks_like_product_feature_sentence(sentence):
            features.append(sentence)
    return _dedupe_strings(features)[:8]


def _extract_feature_rows_from_specs(specs: dict[str, Any]) -> list[str]:
    features: list[str] = []
    feature_keys = (
        "motor",
        "stabil",
        "stabilitaet",
        "stabilitat",
        "belastbarkeit",
        "traglast",
        "geschwindigkeit",
        "hubgeschwindigkeit",
        "geraeusch",
        "gerausch",
        "geraeuschemission",
        "gerauschemission",
        "memory",
        "funktion",
        "zertifiziert",
        "garantie",
    )
    for key, value in specs.items():
        clean_key = _clean_detail_text(key)
        clean_value = _clean_detail_text(value)
        if not clean_key or not clean_value:
            continue
        normalized = _normalize_detail_key(clean_key)
        if not any(token in normalized for token in feature_keys):
            continue
        feature = f"{clean_key}: {clean_value}"
        if _valid_feature_text(feature):
            features.append(feature)
    return _dedupe_strings(features)[:8]


def _looks_like_product_feature_sentence(value: str) -> bool:
    normalized = _normalize_detail_key(value)
    if not normalized:
        return False
    feature_tokens = (
        "dual motor",
        "motor",
        "height adjustment",
        "hoehenverstellung",
        "hohenverstellung",
        "hoehenverstellungen",
        "hohenverstellungen",
        "sanfte",
        "leise",
        "stabil",
        "steel",
        "stahl",
        "rahmen",
        "speicher",
        "memory",
        "bedienfeld",
        "usb",
        "usb c",
        "anschluss",
        "anschluesse",
        "anschlusse",
        "vorgebohrt",
        "werkzeuge",
    )
    return any(token in normalized for token in feature_tokens)


def _format_multi_option_value(value: Any) -> str:
    text = _clean_detail_text(value)
    if not text:
        return ""
    if "/" in text or "|" in text:
        return text
    color_tokens = re.findall(
        r"\b(?:Schwarz|Grau|Weiß|Weiss|Eiche|Walnuss|Bambus|Olivgrün|Mitternachtsblau|Rosa|White|Black|Grey|Gray|Oak|Walnut|Bamboo)\b",
        text,
        flags=re.IGNORECASE,
    )
    if len(color_tokens) >= 2:
        cleaned: list[str] = []
        for token in color_tokens:
            normalized = _normalize_detail_key(token)
            if normalized and normalized not in {_normalize_detail_key(item) for item in cleaned}:
                cleaned.append(_clean_detail_text(token))
        return " / ".join(cleaned)
    return text


def _dimensions_from_jsonld(jsonld: dict[str, Any]) -> dict[str, str]:
    dimensions: dict[str, str] = {}
    for source_key, label in (("width", "Width"), ("depth", "Depth"), ("height", "Height")):
        value = _format_jsonld_quantity(jsonld.get(source_key))
        if value:
            dimensions[label] = value
    return dimensions


def _dimensions_from_specs(specs: dict[str, Any]) -> dict[str, str]:
    dimensions: dict[str, str] = {}
    for key, value in specs.items():
        clean_value = _clean_detail_text(value)
        if not clean_value:
            continue
        normalized = _normalize_detail_key(key)
        if any(token in normalized for token in ("dimension", "dimensions", "abmessung", "masse", "maße", "size", "overall")):
            dimensions.setdefault("Overall", clean_value)
        elif any(token in normalized for token in ("width", "breite")):
            dimensions.setdefault("Width", clean_value)
        elif any(token in normalized for token in ("depth", "tiefe")):
            dimensions.setdefault("Depth", clean_value)
        elif any(token in normalized for token in ("height", "hoehe", "höhe")):
            dimensions.setdefault("Height", clean_value)
        elif any(token in normalized for token in ("length", "laenge", "länge")):
            dimensions.setdefault("Length", clean_value)
    return dimensions


def _extract_breadcrumbs(html: str) -> list[str]:
    breadcrumbs: list[str] = []
    for doc in _extract_jsonld_documents(html):
        candidates = []
        if isinstance(doc, dict) and str(doc.get("@type")).lower() == "breadcrumblist":
            candidates = doc.get("itemListElement") if isinstance(doc.get("itemListElement"), list) else []
        elif isinstance(doc, dict) and isinstance(doc.get("@graph"), list):
            candidates = [
                item
                for item in doc.get("@graph") or []
                if isinstance(item, dict) and str(item.get("@type")).lower() == "breadcrumblist"
            ]
            if candidates:
                nested = candidates[0].get("itemListElement")
                candidates = nested if isinstance(nested, list) else []
        for item in candidates:
            if not isinstance(item, dict):
                continue
            name = item.get("name")
            nested_item = item.get("item")
            if not name and isinstance(nested_item, dict):
                name = nested_item.get("name")
            clean = _clean_detail_text(name)
            if clean:
                breadcrumbs.append(clean)
        if breadcrumbs:
            return breadcrumbs

    nav_match = re.search(r"<nav\b[^>]*(?:breadcrumb|breadcrumbs)[^>]*>([\s\S]*?)</nav>", html, flags=re.IGNORECASE)
    if nav_match:
        return [
            _clean_detail_text(item)
            for item in re.findall(r"<a\b[^>]*>([\s\S]*?)</a>", nav_match.group(1), flags=re.IGNORECASE)
            if _clean_detail_text(item)
        ]
    return []


def _extract_jsonld_documents(html: str) -> list[Any]:
    documents: list[Any] = []
    blocks = re.findall(
        r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html,
        flags=re.IGNORECASE | re.DOTALL,
    )
    for block in blocks:
        candidate = _parse_json_document(block)
        if isinstance(candidate, list):
            documents.extend(candidate)
        elif candidate is not None:
            documents.append(candidate)
    return documents


def _extract_meta_content(html: str, name: str) -> str | None:
    if name == "canonical":
        return _extract_first_match(
            html,
            r'<link[^>]*rel=["\'][^"\']*\bcanonical\b[^"\']*["\'][^>]*href=["\']([^"\']+)["\']',
        )
    patterns = [
        rf'<meta[^>]*(?:name|property)=["\']{re.escape(name)}["\'][^>]*content=["\']([^"\']+)["\']',
        rf'<meta[^>]*content=["\']([^"\']+)["\'][^>]*(?:name|property)=["\']{re.escape(name)}["\']',
    ]
    return _first_non_empty(*(_extract_first_match(html, pattern) for pattern in patterns))


def _format_jsonld_quantity(value: Any) -> str:
    if value in (None, "", [], {}):
        return ""
    if isinstance(value, dict):
        raw_value = _first_non_empty(value.get("value"), value.get("name"), value.get("text"), value.get("@value"))
        unit = _first_non_empty(value.get("unitText"), value.get("unitCode"))
        if raw_value not in (None, "") and unit not in (None, ""):
            return _clean_detail_text(f"{raw_value} {unit}")
        return _clean_detail_text(raw_value)
    if isinstance(value, list):
        parts = [_format_jsonld_quantity(item) for item in value]
        return " / ".join(part for part in parts if part)
    return _clean_detail_text(value)


def _html_attrs(attrs_html: str) -> dict[str, str]:
    attrs: dict[str, str] = {}
    for match in re.finditer(
        r"([:\w-]+)(?:\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s\"'>/]+)))?",
        attrs_html,
        flags=re.IGNORECASE,
    ):
        key = match.group(1).lower()
        value = _first_non_empty(match.group(2), match.group(3), match.group(4), "")
        attrs[key] = _clean_detail_text(value)
    return attrs


def _label_for_control(html: str, control_id: str) -> str:
    if not control_id:
        return ""
    label = _extract_first_match(
        html,
        rf"<label\b[^>]*for=[\"']{re.escape(control_id)}[\"'][^>]*>([\s\S]*?)</label>",
    )
    return _clean_detail_text(label)


def _spec_value(specs: dict[str, Any], *keys: str) -> str:
    normalized_keys = {_normalize_detail_key(key) for key in keys}
    for key, value in specs.items():
        normalized = _normalize_detail_key(key)
        if normalized in normalized_keys or any(target in normalized for target in normalized_keys):
            return _clean_detail_text(value)
    return ""


def _variant_values(variants: list[dict[str, str]], *names: str) -> str:
    normalized_names = {_normalize_detail_key(name) for name in names}
    values: list[str] = []
    for variant in variants:
        name = _normalize_detail_key(variant.get("name"))
        if name in normalized_names or any(target in name for target in normalized_names):
            value = _clean_detail_text(variant.get("value"))
            if value and value not in values:
                values.append(value)
    return " / ".join(values)


def _variant_values_limited(variants: list[dict[str, str]], limit: int, *names: str) -> str:
    values = _variant_values(variants, *names).split(" / ")
    cleaned = [value for value in values if value]
    if limit > 0:
        cleaned = cleaned[:limit]
    return " / ".join(cleaned)


def _variant_values_for_names(
    variants: list[dict[str, str]],
    include_names: tuple[str, ...],
    *,
    exclude_names: tuple[str, ...] = (),
    limit: int = 0,
    value_filter: Any | None = None,
) -> str:
    normalized_includes = [_normalize_detail_key(name) for name in include_names]
    normalized_excludes = [_normalize_detail_key(name) for name in exclude_names]
    values: list[str] = []
    for variant in variants:
        name = _normalize_detail_key(variant.get("name"))
        if not name:
            continue
        if normalized_excludes and any(excluded and excluded in name for excluded in normalized_excludes):
            continue
        if not any(included and (included == name or included in name) for included in normalized_includes):
            continue
        value = _clean_detail_text(variant.get("value"))
        if value_filter and not value_filter(value):
            continue
        if value and value not in values:
            values.append(value)
        if limit > 0 and len(values) >= limit:
            break
    return " / ".join(values)


def _looks_like_material_option_value(value: str) -> bool:
    normalized = _normalize_detail_key(value)
    if not normalized:
        return False
    material_tokens = (
        "oak",
        "eiche",
        "walnut",
        "walnuss",
        "bamboo",
        "bambus",
        "wood",
        "holz",
        "birch",
        "buche",
        "beech",
        "maple",
        "ahorn",
        "ash",
        "esche",
        "pine",
        "kiefer",
        "rubberwood",
        "mango",
        "teak",
        "mahogany",
        "furnier",
        "veneer",
        "laminate",
        "laminat",
        "massiv",
        "solid",
        "steel",
        "stahl",
        "metal",
        "metall",
        "glass",
        "glas",
        "marble",
        "marmor",
        "leather",
        "leder",
        "fabric",
        "stoff",
    )
    return any(token in normalized for token in material_tokens)


def _extract_category_from_breadcrumbs(breadcrumbs: Any) -> str:
    if not isinstance(breadcrumbs, list):
        return ""
    cleaned = [_clean_detail_text(item) for item in breadcrumbs if _clean_detail_text(item)]
    if len(cleaned) >= 2:
        return cleaned[-2]
    return cleaned[-1] if cleaned else ""


def _clean_mapping(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    cleaned: dict[str, Any] = {}
    for key, item in value.items():
        clean_key = _clean_detail_text(key)
        if not clean_key:
            continue
        if isinstance(item, dict):
            nested = _clean_mapping(item)
            if nested:
                cleaned[clean_key] = nested
            continue
        clean_value = _clean_detail_text(item)
        if clean_value:
            cleaned[clean_key] = clean_value
    return cleaned


def _dedupe_variants(variants: list[Any]) -> list[dict[str, str]]:
    cleaned: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for item in variants:
        if not isinstance(item, dict):
            continue
        name = _clean_variant_name(item.get("name"))
        value = _clean_detail_text(item.get("value"))
        if not name or not value:
            continue
        if _is_variant_value_noise(value):
            continue
        if _is_default_numeric_option_noise(name, value):
            continue
        key = (name.lower(), value.lower())
        if key in seen:
            continue
        seen.add(key)
        cleaned.append({"name": name, "value": value})
    return cleaned


def _clean_variant_name(value: Any) -> str:
    name = _clean_detail_text(value)
    if not name:
        return ""
    notice_pattern = re.compile(
        r"(?i)^.*(?:kombination\s+nicht\s+verf(?:ue|ü)gbar|bitte\s+angepasste\s+auswahl\s+beachten)\s+"
    )
    cleaned = _clean_detail_text(notice_pattern.sub("", name))
    return cleaned or name


def _is_variant_value_noise(value: str) -> bool:
    normalized = _normalize_detail_key(value)
    if value.endswith(":") and any(
        label in normalized
        for label in (
            "tischplatte",
            "plattenform",
            "gestell",
            "masse",
            "maße",
            "farbe",
            "color",
            "size",
            "material",
        )
    ):
        return True
    return normalized in {
        "percent",
        "percentage",
        "sale",
        "discount",
        "icon percent",
        "info",
        "info circle",
        "arrow prev",
        "arrow next",
        "plus",
    }


def _clean_string_list(value: Any) -> list[str]:
    if isinstance(value, str):
        candidates = [value]
    elif isinstance(value, list):
        candidates = value
    else:
        return []
    cleaned: list[str] = []
    for item in candidates:
        text = _clean_detail_text(item)
        if text:
            cleaned.append(text)
    return _dedupe_strings(cleaned)


def _dedupe_strings(values: list[str]) -> list[str]:
    cleaned: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = _clean_detail_text(value)
        normalized = _normalize_detail_key(text)
        if not text or normalized in seen:
            continue
        seen.add(normalized)
        cleaned.append(text)
    return cleaned


def _split_option_values(value: str) -> list[str]:
    clean = _clean_detail_text(value)
    if not clean:
        return []
    parts = re.split(r"\s*(?:/|\||,|;)\s*", clean)
    return [part for part in parts if part]


def _looks_like_placeholder_option(value: str) -> bool:
    normalized = _normalize_detail_key(value)
    return normalized in {
        "",
        "choose",
        "choose option",
        "choose color",
        "select",
        "select option",
        "please select",
        "auswaehlen",
        "auswählen",
        "waehlen",
        "wählen",
    }


def _is_default_numeric_option_noise(name: str, value: str) -> bool:
    return _normalize_detail_key(name) == "option" and re.fullmatch(r"\d{1,3}", _normalize_detail_key(value)) is not None


def _valid_detail_pair(key: str, value: str) -> bool:
    if not key or not value:
        return False
    if len(key) > 80 or len(value) > 500:
        return False
    normalized = _normalize_detail_key(key)
    blocked = {
        "reviews",
        "review",
        "rating",
        "subtotal",
        "total",
        "cart",
        "quantity",
        "qty",
        "menge",
        "rabatt",
        "discount",
        "discounts",
        "coupon",
        "voucher",
    }
    if normalized in blocked:
        return False
    combined = f"{key} {value}".lower()
    normalized_combined = _normalize_detail_key(combined)
    if any(
        token in normalized_combined
        for token in (
            "buy 2",
            "save",
            "rabatt",
            "discount",
            "gratis versand",
            "free shipping",
            "shipping",
            "delivery",
            "add to cart",
            "warenkorb",
        )
    ):
        return False
    if any(token in combined for token in ("{", "}", "window.", "data-url=", "data-id=", "<script", "function(")):
        return False
    if re.search(r"#[0-9a-f]{3,8}\b", combined) and ("background" in combined or "color" in combined):
        return False
    return True


def _valid_description_text(value: str) -> bool:
    text = _clean_detail_text(value)
    if len(text) < 20:
        return False
    lowered = text.lower()
    return not any(token in lowered for token in ("{", "}", "window.", "data-url=", "add to cart", "warenkorb"))


def _valid_feature_text(value: str) -> bool:
    text = _clean_detail_text(value)
    if len(text) < 4 or len(text) > 180:
        return False
    lowered = text.lower()
    normalized = _normalize_detail_key(text)
    if any(token in lowered for token in ("{", "}", "window.", "data-url=", "reviews", "rating", "subtotal", "cart")):
        return False
    if any(
        token in normalized
        for token in (
            "menge",
            "rabatt",
            "buy 2",
            "save",
            "discount",
            "sale",
            "deal",
            "offer",
            "angebot",
            "jetzt fuer weniger",
            "jetzt fur weniger",
            "weniger",
            "guenstiger",
            "günstiger",
            "sparen",
            "komfort produktivitaet jetzt",
            "komfort produktivitat jetzt",
            "gratis versand",
            "free shipping",
            "shipping",
            "delivery",
            "add to cart",
            "warenkorb",
        )
    ):
        return False
    return True


def _clean_spec_key(value: Any) -> str:
    return _clean_detail_text(value).strip(":：")


def _clean_detail_text(value: Any) -> str:
    text = _strip_html(value)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _normalize_detail_key(value: Any) -> str:
    text = _clean_detail_text(value).lower()
    text = (
        text.replace("ä", "ae")
        .replace("ö", "oe")
        .replace("ü", "ue")
        .replace("ß", "ss")
    )
    text = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _fetch_reviews(
    *,
    api_base: str,
    shop_key: str,
    product_id: str,
    page_size: int,
    review_limit: int,
    product_url: str,
) -> tuple[list[dict[str, Any]], dict[str, Any], int | None]:
    reviews: list[dict[str, Any]] = []
    observed_pages: list[int] = []
    observed_limits: list[int] = []
    intercepted_urls: list[str] = []
    total: int | None = None
    page = 1
    page_fetches = 0
    pagination_successes = 0
    while len(reviews) < review_limit:
        url = f"{api_base.rstrip('/')}/ugc/products/review/{shop_key}/list?productId={parse.quote(product_id)}&page={page}&pageSize={page_size}"
        intercepted_urls.append(url)
        observed_pages.append(page)
        observed_limits.append(page_size)
        page_fetches += 1
        data = _http_get_json(url)
        payload = data.get("data") if isinstance(data.get("data"), dict) else data
        if not isinstance(payload, dict):
            payload = {}
        batch = payload.get("reviews") or data.get("reviews") or []
        if not isinstance(batch, list):
            batch = []
        current_total = _coerce_int(
            _first_non_empty(
                payload.get("total"),
                data.get("total"),
                (payload.get("overview") or {}).get("ratingsCount") if isinstance(payload.get("overview"), dict) else None,
            )
        )
        if total is None and current_total is not None:
            total = current_total
        if batch:
            pagination_successes += 1
        for item in batch:
            if len(reviews) >= review_limit:
                break
            reviews.append(_normalize_review(item, product_url=product_url))
        if not batch:
            break
        if total is not None and len(reviews) >= total:
            break
        if len(batch) < page_size:
            break
        page += 1

    stop_reason = "site_visible_reviews_exhausted"
    if len(reviews) >= review_limit:
        stop_reason = "target_reached"
    elif total is not None and len(reviews) < total and not reviews:
        stop_reason = "page_has_no_reviews"

    diagnostics = {
        "review_system": "Fezibo UGC",
        "pagination_detected": True,
        "pagination_attempts": page_fetches,
        "pagination_successes": pagination_successes,
        "pagination_depth_observed": len(observed_pages),
        "observed_page_numbers": observed_pages,
        "observed_limits": observed_limits,
        "pagination_param_keys": ["productId", "page", "pageSize"],
        "pagination_param_samples": [{"page": page, "pageSize": page_size} for page in observed_pages],
        "intercepted_api_urls": intercepted_urls,
        "intercepted_review_response_count": page_fetches,
        "page_claimed_review_count": total if total is not None else len(reviews),
        "review_count_hint": total if total is not None else len(reviews),
        "stop_reason": stop_reason,
        "source_api": "fezibo-ugc-list",
    }
    return reviews, diagnostics, total


def _fetch_judgeme_reviews(
    *,
    shop_domain: str,
    product_id: str,
    shop_url: str | None = None,
    primary_language: str | None = None,
    page_size: int,
    review_limit: int,
    product_url: str,
) -> tuple[list[dict[str, Any]], dict[str, Any], int | None]:
    reviews: list[dict[str, Any]] = []
    observed_pages: list[int] = []
    intercepted_urls: list[str] = []
    total: int | None = None
    page = 1
    page_fetches = 0
    pagination_successes = 0

    # 首先尝试API方式（保持原有逻辑）
    api_failed = False
    active_primary_language = primary_language
    language_filter_retry = False

    while len(reviews) < review_limit and not api_failed:
        query = {
            "url": shop_url or shop_domain,
            "shop_domain": shop_domain,
            "platform": "shopify",
            "page": str(page),
            "per_page": str(page_size),
            "product_id": str(product_id),
        }
        if active_primary_language:
            query["primary_language"] = active_primary_language
        url = f"{_judgeme_api_base_url().rstrip('/')}/reviews/reviews_for_widget?{parse.urlencode(query)}"
        intercepted_urls.append(url)
        observed_pages.append(page)
        page_fetches += 1

        try:
            response_text = _http_get_text(url)
            # Judge.me widget API returns JSONP, need to extract JSON
            if response_text.strip().startswith("window.jdgm"):
                # Extract JSON from JSONP callback
                match = re.search(r'\((\{.*\})\)', response_text, re.DOTALL)
                if match:
                    data = json.loads(match.group(1))
                else:
                    data = {}
            else:
                data = json.loads(response_text) if response_text else {}
        except Exception:
            api_failed = True
            break

        if not isinstance(data, dict):
            api_failed = True
            break

        # Extract reviews from widget response. Judge.me can return either
        # structured review objects or an HTML fragment for the requested page.
        batch = data.get("reviews") or []
        if not isinstance(batch, list):
            batch = []
        html_batch: list[dict[str, Any]] = []
        if not batch and isinstance(data.get("html"), str):
            from scraper_runtime.judgeme_html_parser import extract_judgeme_reviews_from_html

            html_batch = extract_judgeme_reviews_from_html(data.get("html") or "", product_url)

        # Extract total count
        current_total = _coerce_int(
            _first_non_empty(
                data.get("total"),
                data.get("total_reviews"),
                data.get("total_count"),
                data.get("rating", {}).get("count") if isinstance(data.get("rating"), dict) else None,
            )
        )
        if total is None and current_total is not None:
            total = current_total

        if batch or html_batch:
            pagination_successes += 1

        for item in batch:
            if len(reviews) >= review_limit:
                break
            reviews.append(_normalize_judgeme_review(item, product_url=product_url))

        for item in html_batch:
            if len(reviews) >= review_limit:
                break
            reviews.append(item)

        page_batch_count = len(batch) or len(html_batch)
        if not page_batch_count:
            if active_primary_language and page == 1 and current_total in (None, 0):
                active_primary_language = None
                language_filter_retry = True
                total = None
                if observed_pages:
                    observed_pages.pop()
                if intercepted_urls:
                    intercepted_urls.pop()
                page_fetches = max(0, page_fetches - 1)
                page = 1
                continue
            api_failed = True
            break
        if total is not None and len(reviews) >= total:
            break
        if page_batch_count < page_size:
            break
        page += 1

    # 如果API失败或没有返回评论，尝试HTML解析
    # 条件：API失败、或者第一页就没有评论、或者pagination_successes为0
    should_try_html = api_failed or (not reviews and page_fetches <= 1) or (pagination_successes == 0 and page_fetches > 0)

    if should_try_html:
        from scraper_runtime.judgeme_html_parser import (
            extract_judgeme_reviews_from_html,
            extract_total_review_count_from_html,
        )

        # 获取产品页面HTML
        page_html = _http_get_text(product_url)

        # 从HTML中提取评论
        html_reviews = extract_judgeme_reviews_from_html(page_html, product_url)

        if html_reviews:
            reviews = html_reviews[:review_limit]
            html_total = extract_total_review_count_from_html(page_html)
            if html_total is not None:
                total = html_total
            else:
                total = len(html_reviews)

            # 更新diagnostics以反映使用了HTML解析
            diagnostics = {
                "review_system": "Judge.me",
                "pagination_detected": False,
                "pagination_attempts": 1,
                "pagination_successes": 1,
                "pagination_depth_observed": 1,
                "observed_page_numbers": [1],
                "pagination_param_keys": ["html_parse"],
                "intercepted_api_urls": [product_url],
                "intercepted_review_response_count": 1,
                "page_claimed_review_count": total,
                "review_count_hint": total,
                "stop_reason": "target_reached" if len(reviews) >= review_limit else "site_visible_reviews_exhausted",
                "source_api": "judgeme-html-parsed",
                "extraction_method": "html_fallback",
                "api_failed": True,
                "language_filter_retry": language_filter_retry,
            }
            return reviews, diagnostics, total

    stop_reason = "site_visible_reviews_exhausted"
    if len(reviews) >= review_limit:
        stop_reason = "target_reached"
    elif total is not None and len(reviews) < total and not reviews:
        stop_reason = "page_has_no_reviews"

    diagnostics = {
        "review_system": "Judge.me",
        "pagination_detected": True,
        "pagination_attempts": page_fetches,
        "pagination_successes": pagination_successes,
        "pagination_depth_observed": len(observed_pages),
        "observed_page_numbers": observed_pages,
        "pagination_param_keys": ["url", "shop_domain", "platform", "page", "per_page", "product_id"]
        + (["primary_language"] if active_primary_language else []),
        "intercepted_api_urls": intercepted_urls,
        "intercepted_review_response_count": page_fetches,
        "page_claimed_review_count": total if total is not None else len(reviews),
        "review_count_hint": total if total is not None else len(reviews),
        "stop_reason": stop_reason,
        "source_api": "judgeme-widget-api",
        "extraction_method": "api",
        "language_filter_retry": language_filter_retry,
    }
    return reviews, diagnostics, total


def _normalize_review(item: dict[str, Any], *, product_url: str) -> dict[str, Any]:
    author = item.get("author")
    if isinstance(author, dict):
        author = author.get("name") or author.get("nickname") or author.get("displayName")
    medias = item.get("medias") or item.get("media") or item.get("images") or []
    if not isinstance(medias, list):
        medias = []
    return {
        "review_id": _first_non_empty(item.get("review_id"), item.get("id")),
        "raw_review_id": f"fezibo-{_first_non_empty(item.get('id'), item.get('review_id'))}",
        "author": _first_non_empty(author, item.get("authorName"), item.get("nickname")) or "",
        "date": _first_non_empty(item.get("createdTime"), item.get("date"), item.get("created_at")) or "",
        "rating": _coerce_float(_first_non_empty(item.get("rating"), item.get("score"))),
        "title": _first_non_empty(item.get("title"), item.get("headline")) or "",
        "content": _first_non_empty(item.get("content"), item.get("body"), item.get("text")) or "",
        "verified": item.get("verified"),
        "source": "api",
        "source_api": "fezibo-ugc-list",
        "source_url": product_url,
        "source_page": _first_non_empty(item.get("page"), item.get("pageNumber")),
        "is_product_review": True,
        "medias": medias,
    }


def _normalize_judgeme_review(item: dict[str, Any], *, product_url: str) -> dict[str, Any]:
    # Extract reviewer info
    reviewer = item.get("reviewer") or {}
    if not isinstance(reviewer, dict):
        reviewer = {}

    author_name = _first_non_empty(
        reviewer.get("name"),
        item.get("reviewer_name"),
        item.get("name"),
        item.get("author"),
    )

    # Extract pictures/videos
    pictures = item.get("pictures") or item.get("images") or []
    if not isinstance(pictures, list):
        pictures = []

    videos = item.get("videos") or []
    if not isinstance(videos, list):
        videos = []

    # Combine media
    medias = []
    for pic in pictures:
        if isinstance(pic, dict):
            medias.append(pic.get("url") or pic.get("urls", {}).get("original") or pic)
        else:
            medias.append(pic)

    for vid in videos:
        if isinstance(vid, dict):
            medias.append(vid.get("url") or vid.get("thumbnail_url") or vid)
        else:
            medias.append(vid)

    return {
        "review_id": _first_non_empty(item.get("id"), item.get("review_id")),
        "raw_review_id": f"judgeme-{_first_non_empty(item.get('id'), item.get('review_id'))}",
        "author": author_name or "",
        "date": _first_non_empty(
            item.get("created_at"),
            item.get("date"),
            item.get("updated_at"),
        ) or "",
        "rating": _coerce_float(_first_non_empty(item.get("rating"), item.get("score"))),
        "title": _first_non_empty(item.get("title"), item.get("headline")) or "",
        "content": _first_non_empty(item.get("body"), item.get("content"), item.get("text")) or "",
        "verified": item.get("verified") or item.get("verified_buyer"),
        "source": "api",
        "source_api": "judgeme-api",
        "source_url": product_url,
        "is_product_review": True,
        "medias": medias,
        "helpful_count": _coerce_int(item.get("helpful_count")),
        "shop_reply": item.get("shop_reply"),
    }


def _extract_fezibo_context(html: str, product_url: str = "") -> dict[str, Any]:
    jsonld = _extract_product_jsonld(html)
    shop_key = _extract_shop_key(html)

    # Use multi-strategy extraction with Fezibo-specific patterns first
    product_group_id = _first_non_empty(
        jsonld.get("inProductGroupWithID"),
        _extract_first_match(html, r'"productId"\s*:\s*(\d+)'),
        _extract_first_match(html, r'"renderData"\s*:\s*\{\s*"productId"\s*:\s*(\d+)'),
        _extract_product_id_multi_strategy(html, product_url=product_url),
    )

    d2c_map = _extract_json_object_after_key(html, "D2cProductIdMap")
    if not isinstance(d2c_map, dict):
        d2c_map = {}

    return {
        "title": jsonld.get("name"),
        "brand": _extract_brand(jsonld),
        "price": _extract_offer_value(jsonld, "price"),
        "currency": _extract_offer_value(jsonld, "priceCurrency"),
        "availability": _extract_offer_value(jsonld, "availability"),
        "rating": _extract_aggregate_value(jsonld, "ratingValue"),
        "sku": jsonld.get("sku"),
        "description": jsonld.get("description"),
        "jsonld": jsonld,
        "shop_key": shop_key,
        "product_group_id": product_group_id,
        "render_product_id": _extract_first_match(html, r'"renderData"\s*:\s*\{\s*"productId"\s*:\s*(\d+)'),
        "shopify_product_id": _extract_first_match(html, r'"productId"\s*:\s*(\d+)'),
        "d2c_product_id_map": {str(key): str(value) for key, value in d2c_map.items()},
    }


def _extract_loox_context(html: str, product_url: str = "") -> dict[str, Any]:
    jsonld = _extract_product_jsonld(html)
    aggregate = jsonld.get("aggregateRating") if isinstance(jsonld.get("aggregateRating"), dict) else {}

    # Use multi-strategy product ID extraction with Loox-specific fallbacks
    product_id = _first_non_empty(
        _extract_first_match(html, r'id=["\']looxReviews["\'][^>]*data-product-id=["\'](\d+)["\']'),
        _extract_first_match(html, r'data-product-id=["\'](\d+)["\'][^>]*id=["\']looxReviews["\']'),
        _extract_first_match(html, r"__LOOX_PRODUCT__\s*=\s*\{\s*\"product_id\"\s*:\s*(\d+)"),
        _extract_product_id_multi_strategy(html, product_url=product_url),
    )

    return {
        "title": jsonld.get("name"),
        "brand": _extract_brand(jsonld),
        "price": _extract_offer_value(jsonld, "price"),
        "currency": _extract_offer_value(jsonld, "priceCurrency"),
        "availability": _extract_offer_value(jsonld, "availability"),
        "rating": _extract_aggregate_value(jsonld, "ratingValue"),
        "sku": jsonld.get("sku"),
        "description": jsonld.get("description"),
        "jsonld": jsonld,
        "widget_key": _first_non_empty(
            _extract_first_match(html, r"https?://loox\.io/widget/([^/?\"'\s]+)/"),
            _extract_first_match(html, r"__LXC:\s*([^;>\s]+)"),
        ),
        "shop_domain": _first_non_empty(
            _extract_first_match(html, r"[?&]shop=([^\"'&\s]+)"),
            _extract_first_match(html, r"shop=([^\"'&\s]+)"),
        ),
        "loox_hash": _first_non_empty(
            _extract_first_match(html, r"loox_global_hash\s*=\s*['\"]([^'\"]+)['\"]"),
            _extract_first_match(html, r"__LXV:\s*([^;>\s]+)"),
        ),
        "product_id": product_id,
        "review_count_hint": _coerce_int(
            _first_non_empty(
                aggregate.get("reviewCount"),
                _extract_first_match(html, r"MetafieldLooxCount\s*=\s*(\d+)"),
            )
        ),
    }


def _loox_context_ready(context: dict[str, Any]) -> bool:
    return bool(context.get("widget_key") and context.get("product_id"))


def _fezibo_context_ready(context: dict[str, Any]) -> bool:
    product_id_map = context.get("d2c_product_id_map") or {}
    product_group_id = _first_non_empty(
        context.get("product_group_id"),
        context.get("shopify_product_id"),
        context.get("render_product_id"),
    )
    return bool(product_group_id not in (None, "") and product_id_map)


def _extract_judgeme_context(html: str, product_url: str = "") -> dict[str, Any]:
    jsonld = _extract_product_jsonld(html)

    # Use multi-strategy product ID extraction
    product_id = _extract_product_id_multi_strategy(html, product_url=product_url)

    # 检查Judge.me标记
    has_judgeme = bool(
        "judgeme" in html.lower() or
        "judge.me" in html.lower() or
        "jdgm-" in html  # Judge.me的CSS类名前缀
    )

    return {
        "title": jsonld.get("name"),
        "brand": _extract_brand(jsonld),
        "price": _extract_offer_value(jsonld, "price"),
        "currency": _extract_offer_value(jsonld, "priceCurrency"),
        "availability": _extract_offer_value(jsonld, "availability"),
        "rating": _extract_aggregate_value(jsonld, "ratingValue"),
        "sku": jsonld.get("sku"),
        "description": jsonld.get("description"),
        "jsonld": jsonld,
        "shop_domain": _first_non_empty(
            _extract_first_match(html, r'Shopify\.shop\s*=\s*["\']([^"\']+)["\']'),
            _extract_first_match(html, r'shop_domain["\']?\s*:\s*["\']([^"\']+)["\']'),
        ),
        "shop_url": _first_non_empty(
            _extract_first_match(html, r'Shopify\.shop\s*=\s*["\']([^"\']+)["\']'),
            _extract_first_match(html, r'shop_domain["\']?\s*:\s*["\']([^"\']+)["\']'),
        ),
        "primary_language": _extract_judgeme_primary_language(html),
        "judgeme_per_page": _extract_judgeme_per_page(html),
        "product_id": product_id,
        "api_token": _first_non_empty(
            _extract_first_match(html, r'jdgm.*api[_-]?token["\']?\s*:\s*["\']([^"\']+)["\']'),
        ),
        "has_judgeme_marker": has_judgeme,  # 新增
    }


def _judgeme_context_ready(context: dict[str, Any]) -> bool:
    # 检查是否有Judge.me的明确标记
    has_judgeme_marker = context.get("has_judgeme_marker", False)

    # 如果有Judge.me标记，只需要shop_domain即可（product_id可以从HTML解析）
    if has_judgeme_marker:
        return bool(context.get("shop_domain"))

    # 如果没有标记，则需要完整的配置
    has_basic = bool(context.get("shop_domain") and context.get("product_id"))
    if not has_basic:
        return False

    # 需要api_token作为额外证据
    return bool(context.get("api_token"))


def _extract_judgeme_primary_language(html: str) -> str:
    lang = _first_non_empty(
        _extract_first_match(html, r'<html[^>]*\blang=["\']([a-zA-Z-]+)["\']'),
        _extract_first_match(html, r'"primary_language"\s*:\s*"([^"]+)"'),
        _extract_first_match(html, r"'primary_language'\s*:\s*'([^']+)'"),
    )
    if not lang:
        return ""
    return str(lang).split("-", 1)[0].lower()


def _extract_judgeme_per_page(html: str) -> int | None:
    for value in re.findall(r'<div[^>]*class=["\'][^"\']*jdgm-paginate[^"\']*["\'][^>]*data-per-page=["\'](\d+)["\']', html, flags=re.IGNORECASE):
        per_page = _coerce_int(value)
        if per_page:
            return per_page
    return None


def _extract_product_jsonld(html: str) -> dict[str, Any]:
    blocks = re.findall(
        r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html,
        flags=re.IGNORECASE | re.DOTALL,
    )
    for block in blocks:
        candidate = _parse_json_document(block)
        if isinstance(candidate, list):
            for item in candidate:
                if _looks_like_product(item):
                    return item
        if _looks_like_product(candidate):
            return candidate
    return {}


def _looks_like_product(candidate: Any) -> bool:
    if not isinstance(candidate, dict):
        return False
    type_field = candidate.get("@type")
    if isinstance(type_field, list):
        return any(str(item).lower() == "product" for item in type_field)
    return str(type_field).lower() == "product"


def _extract_shop_key(html: str) -> str:
    for pattern in (
        r'name=["\']shopKey["\'][^>]*value=["\']([^"\']+)["\']',
        r'"shopKey"\s*:\s*"([^"]+)"',
        r"shopKey\s*=\s*['\"]([^'\"]+)['\"]",
    ):
        match = re.search(pattern, html, flags=re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return "de"


def _extract_json_object_after_key(html: str, key: str) -> dict[str, Any] | None:
    match = re.search(rf'"{re.escape(key)}"\s*:\s*\{{', html)
    if match is None:
        match = re.search(rf"{re.escape(key)}\s*[:=]\s*\{{", html)
    if match is None:
        return None
    brace_start = html.find("{", match.start())
    if brace_start < 0:
        return None
    body = _extract_balanced_braces(html, brace_start)
    if body is None:
        return None
    candidate = _parse_json_document(body)
    return candidate if isinstance(candidate, dict) else None


def _extract_balanced_braces(text: str, start: int) -> str | None:
    depth = 0
    quote: str | None = None
    escape = False
    for index in range(start, len(text)):
        char = text[index]
        if quote is not None:
            if escape:
                escape = False
                continue
            if char == "\\":
                escape = True
                continue
            if char == quote:
                quote = None
            continue
        if char in {"'", '"'}:
            quote = char
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    return None


def _parse_json_document(text: str) -> Any:
    stripped = unescape(text).strip().strip(";")
    try:
        return json.loads(stripped)
    except Exception:
        pass
    try:
        import ast

        return ast.literal_eval(stripped)
    except Exception:
        return None


def _extract_first_match(text: str, pattern: str) -> str | None:
    match = re.search(pattern, text, flags=re.IGNORECASE)
    if match:
        return match.group(1)
    return None


def _extract_product_id_multi_strategy(html: str, *, product_url: str = "") -> str | None:
    """
    Multi-strategy product ID extraction.

    Tries multiple strategies in order of reliability:
    1. Meta tags (most reliable)
    2. DOM attributes (data-product-id)
    3. JavaScript variables
    4. Structured data (JSON-LD)
    5. URL pattern extraction
    6. OpenGraph tags
    """
    strategies = [
        # Strategy 1: Meta tags
        lambda: _first_non_empty(
            _extract_first_match(html, r'<meta[^>]*property=["\']product:retailer_item_id["\'][^>]*content=["\'](\d+)["\']'),
            _extract_first_match(html, r'<meta[^>]*name=["\']product_id["\'][^>]*content=["\'](\d+)["\']'),
            _extract_first_match(html, r'<meta[^>]*property=["\']product:id["\'][^>]*content=["\'](\d+)["\']'),
        ),

        # Strategy 2: Common data attributes (most common in Shopify)
        lambda: _first_non_empty(
            # Judge.me specific (最高优先级) - 必须在最前面
            _extract_first_match(html, r'class=["\'][^"\']*jdgm-widget[^"\']*["\'][^>]*data-id=["\'](\d+)["\']'),
            _extract_first_match(html, r'<div[^>]*class=["\'][^"\']*jdgm[^"\']*["\'][^>]*data-id=["\'](\d+)["\']'),
            _extract_first_match(html, r'jdgm-widget[^>]*data-id=["\'](\d+)["\']'),
            _extract_first_match(html, r'jdgm[^>]*data-id=["\'](\d+)["\']'),
            # 通用data-product-id
            _extract_first_match(html, r'data-product-id=["\'](\d+)["\']'),
            _extract_first_match(html, r'data-productid=["\'](\d+)["\']'),
            _extract_first_match(html, r'data-pid=["\'](\d+)["\']'),
            # 最后才是通用data-id（优先级最低）
            _extract_first_match(html, r'data-id=["\'](\d+)["\']'),
        ),

        # Strategy 3: JavaScript variables (Shopify, WooCommerce, etc.)
        lambda: _first_non_empty(
            _extract_first_match(html, r'["\']productId["\']\s*:\s*["\']?(\d+)["\']?'),
            _extract_first_match(html, r'product_id["\']?\s*:\s*["\']?(\d+)["\']?'),
            _extract_first_match(html, r'window\.product\s*=\s*\{[^}]*["\']id["\']\s*:\s*["\']?(\d+)["\']?'),
            _extract_first_match(html, r'ShopifyAnalytics\s*=\s*\{[\s\S]*?["\']?product["\']?\s*:\s*\{[\s\S]*?["\']?id["\']?\s*:\s*["\']?(\d+)["\']?'),
            _extract_first_match(html, r'ShopifyAnalytics\.meta\.product\.id\s*=\s*(\d+)'),
            _extract_first_match(html, r'Shopify\.cdnHost[^;]*product[^;]*id["\']?\s*:\s*["\']?(\d+)["\']?'),
        ),

        # Strategy 4: JSON-LD structured data. On Shopify this may be a SKU, so keep it after numeric IDs.
        lambda: _extract_product_id_from_jsonld(html),

        # Strategy 5: URL pattern extraction
        lambda: _extract_product_id_from_url(product_url) if product_url else None,

        # Strategy 6: Form fields
        lambda: _first_non_empty(
            _extract_first_match(html, r'<input[^>]*name=["\']product_id["\'][^>]*value=["\'](\d+)["\']'),
            _extract_first_match(html, r'<input[^>]*name=["\']id["\'][^>]*value=["\'](\d+)["\']'),
        ),

        # Strategy 7: OpenGraph and other meta
        lambda: _first_non_empty(
            _extract_first_match(html, r'<meta[^>]*property=["\']og:product:item_id["\'][^>]*content=["\'](\d+)["\']'),
            _extract_first_match(html, r'<meta[^>]*property=["\']og:id["\'][^>]*content=["\'](\d+)["\']'),
        ),
    ]

    for strategy in strategies:
        try:
            product_id = strategy()
            if product_id not in (None, "", "0"):
                return str(product_id)
        except Exception:
            continue

    return None


def _extract_product_id_from_jsonld(html: str) -> str | None:
    """Extract product ID from JSON-LD structured data."""
    jsonld = _extract_product_jsonld(html)
    if not jsonld:
        return None

    # Try different JSON-LD fields
    return _first_non_empty(
        jsonld.get("productID"),
        jsonld.get("sku"),
        jsonld.get("identifier"),
        jsonld.get("mpn"),
        jsonld.get("gtin"),
        jsonld.get("gtin13"),
        jsonld.get("gtin8"),
    )


def _extract_product_id_from_url(url: str) -> str | None:
    """Extract product ID from URL patterns."""
    patterns = [
        r'/products?/(\d+)',           # /product/12345
        r'/p/(\d+)',                    # /p/12345
        r'/item/(\d+)',                 # /item/12345
        r'[?&]id=(\d+)',                # ?id=12345
        r'[?&]product_id=(\d+)',        # ?product_id=12345
        r'[?&]pid=(\d+)',               # ?pid=12345
        r'/(\d{5,})',                   # Any 5+ digit number in path
    ]

    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)

    return None


def _extract_brand(jsonld: dict[str, Any]) -> str | None:
    brand = jsonld.get("brand")
    if isinstance(brand, dict):
        return brand.get("name")
    if isinstance(brand, str):
        return brand
    return None


def _extract_offer_value(jsonld: dict[str, Any], key: str) -> Any:
    offers = jsonld.get("offers")
    if isinstance(offers, dict):
        return offers.get(key)
    return None


def _extract_aggregate_value(jsonld: dict[str, Any], key: str) -> Any:
    aggregate = jsonld.get("aggregateRating")
    if isinstance(aggregate, dict):
        return aggregate.get(key)
    return None


def _fetch_loox_reviews(
    *,
    widget_key: str,
    product_id: str,
    loox_hash: str,
    page_size: int,
    review_limit: int,
    product_url: str,
) -> tuple[list[dict[str, Any]], dict[str, Any], str | None]:
    base_path = f"{_loox_base_url().rstrip('/')}/widget/{widget_key}/reviews/{parse.quote(product_id)}"
    next_url: str | None = f"{base_path}?h={parse.quote(loox_hash)}&limit={page_size}&default_tab=automatic&page=1"
    reviews: list[dict[str, Any]] = []
    seen: set[str] = set()
    intercepted_urls: list[str] = []
    observed_pages: list[int] = []
    observed_limits: list[int] = []
    pagination_param_keys: list[str] = []
    pagination_param_samples: list[dict[str, Any]] = []
    total_reviews: int | None = None
    next_page_url: str | None = None
    load_more_selector: str | None = None
    pagination_attempts = 0
    pagination_successes = 0

    while next_url and len(reviews) < review_limit:
        pagination_attempts += 1
        intercepted_urls.append(next_url)
        parsed_query = parse.parse_qs(parse.urlparse(next_url).query, keep_blank_values=True)
        page_number = _coerce_int(_first_non_empty(*(parsed_query.get("page") or []))) or pagination_attempts
        observed_pages.append(page_number)
        observed_limit = _coerce_int(_first_non_empty(*(parsed_query.get("limit") or []))) or page_size
        observed_limits.append(observed_limit)
        pagination_param_keys = list(parsed_query.keys()) or pagination_param_keys
        pagination_param_samples.append({key: values[0] for key, values in parsed_query.items() if values})

        page_html = _http_get_text(next_url)
        page_reviews = _extract_loox_reviews_from_html(page_html, product_url=product_url)
        if not page_reviews:
            continuation = _extract_loox_continuation(page_html, widget_key=widget_key, product_id=product_id)
            continuation["pagination_detected"] = bool(next_url)
            continuation["pagination_attempts"] = pagination_attempts
            continuation["pagination_successes"] = pagination_successes
            continuation["pagination_depth_observed"] = len(observed_pages)
            continuation["observed_page_numbers"] = observed_pages
            continuation["observed_limits"] = observed_limits
            continuation["intercepted_api_urls"] = intercepted_urls
            continuation["intercepted_review_response_count"] = pagination_attempts
            continuation["pagination_param_keys"] = pagination_param_keys
            continuation["pagination_param_samples"] = pagination_param_samples
            continuation["next_page_url"] = next_url
            continuation["load_more_selector"] = load_more_selector
            return reviews, continuation, _strip_html(page_html) or "load more response contained no reviews"

        pagination_successes += 1
        for review in page_reviews:
            review_key = str(review.get("raw_review_id") or review.get("review_id") or "")
            if not review_key:
                review_key = json.dumps(review, ensure_ascii=False, sort_keys=True)
            if review_key in seen:
                continue
            seen.add(review_key)
            reviews.append(review)
            if len(reviews) >= review_limit:
                break

        continuation = _extract_loox_continuation(page_html, widget_key=widget_key, product_id=product_id)
        next_page_url = continuation.get("next_page_url")
        load_more_selector = continuation.get("load_more_selector") or load_more_selector
        total_reviews = _coerce_int(_first_non_empty(continuation.get("page_claimed_review_count"), total_reviews, len(reviews)))
        if not next_page_url or (total_reviews is not None and len(reviews) >= total_reviews):
            break
        next_url = str(next_page_url)

    diagnostics = {
        "next_page_url": next_page_url,
        "load_more_selector": load_more_selector,
        "pagination_detected": bool(len(intercepted_urls) > 1 or next_page_url),
        "pagination_attempts": pagination_attempts,
        "pagination_successes": pagination_successes,
        "pagination_depth_observed": len(observed_pages),
        "observed_page_numbers": observed_pages,
        "observed_limits": observed_limits,
        "pagination_param_keys": pagination_param_keys or ["h", "limit", "default_tab"],
        "pagination_param_samples": pagination_param_samples or [{"h": loox_hash, "limit": page_size}],
        "intercepted_api_urls": intercepted_urls,
        "intercepted_review_response_count": pagination_attempts,
        "page_claimed_review_count": total_reviews,
    }
    return reviews, diagnostics, None


def _extract_loox_reviews_from_html(page_html: str, *, product_url: str) -> list[dict[str, Any]]:
    reviews = _extract_loox_simple_reviews(page_html, product_url=product_url)
    if reviews:
        return reviews
    return _extract_loox_grid_reviews(page_html, product_url=product_url)


def _extract_loox_simple_reviews(page_html: str, *, product_url: str) -> list[dict[str, Any]]:
    pattern = re.compile(
        r'<div[^>]*class=["\'][^"\']*\breview\b[^"\']*["\'][^>]*data-review-id=["\']([^"\']+)["\'][^>]*>',
        flags=re.IGNORECASE,
    )
    blocks = _slice_html_blocks(page_html, pattern)
    reviews: list[dict[str, Any]] = []
    for review_id, block in blocks:
        author = _strip_html(_extract_first_match(block, r'<div[^>]*class=["\'][^"\']*author[^"\']*["\'][^>]*>([\s\S]*?)</div>'))
        title = _strip_html(_extract_first_match(block, r'<div[^>]*class=["\'][^"\']*review-title[^"\']*["\'][^>]*>([\s\S]*?)</div>'))
        content = _strip_html(
            _first_non_empty(
                _extract_first_match(block, r'<div[^>]*class=["\'][^"\']*review-body[^"\']*["\'][^>]*>([\s\S]*?)</div>'),
                _extract_first_match(block, r'<div[^>]*class=["\'][^"\']*(?:content|body|text)[^"\']*["\'][^>]*>([\s\S]*?)</div>'),
            )
        )
        rating = _coerce_float(_extract_first_match(block, r'data-rating=["\']([^"\']+)["\']'))
        date_value = _first_non_empty(
            _extract_first_match(block, r'<time[^>]*datetime=["\']([^"\']+)["\']'),
            _strip_html(_extract_first_match(block, r"<time[^>]*>([\s\S]*?)</time>")),
        )
        reviews.append(
            {
                "review_id": review_id,
                "raw_review_id": review_id,
                "author": author or "",
                "date": date_value or "",
                "rating": rating,
                "title": title or "",
                "content": content or "",
                "verified": bool(re.search(r"\bVerified\b", block, flags=re.IGNORECASE)),
                "source": "html",
                "source_api": "loox_widget_reviews_html",
                "source_url": product_url,
                "is_product_review": True,
            }
        )
    return reviews


def _extract_loox_grid_reviews(page_html: str, *, product_url: str) -> list[dict[str, Any]]:
    pattern = re.compile(
        r'<div[^>]*data-id=["\']([^"\']+)["\'][^>]*class=["\'][^"\']*grid-item-wrap[^"\']*["\'][^>]*>',
        flags=re.IGNORECASE,
    )
    blocks = _slice_html_blocks(page_html, pattern)
    reviews: list[dict[str, Any]] = []
    for review_id, block in blocks:
        title_block = _extract_first_match(block, r'<div[^>]*class=["\'][^"\']*block title[^"\']*["\'][^>]*>([\s\S]*?)</div>')
        author = _strip_html(title_block)
        author = re.sub(r"\bVerified\b", "", author or "", flags=re.IGNORECASE)
        author = re.sub(r"\s+", " ", author).strip()
        content = _strip_html(
            _first_non_empty(
                _extract_first_match(block, r'data-testid=["\'][^"\']*-text["\'][^>]*>([\s\S]*?)</div>'),
                _extract_first_match(block, r'<div[^>]*class=["\'][^"\']*pre-wrap[^"\']*main-text[^"\']*["\'][^>]*>([\s\S]*?)</div>'),
            )
        )
        rating = _coerce_float(_extract_first_match(block, r"aria-label=['\"]Rating icons:\s*([0-9.]+)\s*/\s*5"))
        if rating is None:
            stars_block = _extract_first_match(block, r'<div[^>]*class=["\'][^"\']*block stars[^"\']*["\'][^>]*>([\s\S]*?)</div>')
            rating = float(len(re.findall(r'data-lx-fill=["\']full["\']', stars_block or ""))) or None
        date_value = _epoch_ms_to_iso_date(_extract_first_match(block, r"data-time=['\"](\d{10,})['\"]"))
        reviews.append(
            {
                "review_id": review_id,
                "raw_review_id": review_id,
                "author": author or "",
                "date": date_value or "",
                "rating": rating,
                "title": "",
                "content": content or "",
                "verified": bool(re.search(r"\bVerified\b", title_block or "", flags=re.IGNORECASE)),
                "source": "html",
                "source_api": "loox_widget_reviews_html",
                "source_url": product_url,
                "is_product_review": True,
                "is_rating_only": not bool(content),
            }
        )
    return reviews


def _extract_loox_continuation(page_html: str, *, widget_key: str, product_id: str) -> dict[str, Any]:
    data_url = _extract_first_match(page_html, r'<button[^>]*id=["\']loadMore["\'][^>]*data-url=["\']([^"\']+)')
    next_page_url = None
    pagination_param_keys: list[str] = []
    pagination_param_samples: list[dict[str, Any]] = []
    page_claimed_review_count = _coerce_int(
        _first_non_empty(
            _extract_first_match(page_html, r'(?:^|[?&])total=(\d+)'),
            _extract_first_match(page_html, r'data-total=["\'](\d+)["\']'),
            _extract_first_match(page_html, r">\s*(\d+)\s+Reviews\s*<"),
        )
    )
    if data_url:
        clean_data_url = unescape(data_url).lstrip("?")
        next_page_url = (
            f"{_loox_base_url().rstrip('/')}/widget/{widget_key}/reviews/{parse.quote(product_id)}?{clean_data_url}"
        )
        parsed_query = parse.parse_qs(clean_data_url, keep_blank_values=True)
        pagination_param_keys = list(parsed_query.keys())
        pagination_param_samples = [{key: values[0] for key, values in parsed_query.items() if values}]
        total_from_query = _coerce_int(_first_non_empty(*(parsed_query.get("total") or [])))
        if total_from_query is not None:
            page_claimed_review_count = total_from_query
    return {
        "next_page_url": next_page_url,
        "load_more_selector": "#loadMore" if data_url else None,
        "pagination_param_keys": pagination_param_keys,
        "pagination_param_samples": pagination_param_samples,
        "page_claimed_review_count": page_claimed_review_count,
    }


def _fezibo_api_base(shop_key: str) -> str:
    env_key = f"SCRAPER_RUNTIME_FEZIBO_API_BASE_{shop_key.upper()}"
    return (os.environ.get(env_key) or f"https://api.fezibo.{shop_key}").strip()


def _loox_base_url() -> str:
    return (os.environ.get("SCRAPER_RUNTIME_LOOX_BASE_URL") or "https://loox.io").strip()


def _judgeme_api_base_url() -> str:
    return (os.environ.get("SCRAPER_RUNTIME_JUDGEME_API_BASE") or "https://api.judge.me").strip()


def _review_page_size(payload: dict[str, Any]) -> int:
    for key in ("review_page_size", "page_size", "limit"):
        value = payload.get(key)
        if value not in (None, ""):
            return max(1, int(value))
    return 10


def _review_limit(payload: dict[str, Any]) -> int:
    for key in ("review_limit", "max_reviews"):
        value = payload.get(key)
        if value not in (None, ""):
            return max(1, int(value))
    return 20


def _extract_product_handle_from_url(url: str) -> str:
    """Extract Shopify product handle from URL.

    Example: https://example.com/products/my-product-name -> my-product-name
    """
    match = re.search(r'/products/([^/?#]+)', url)
    if match:
        return match.group(1)
    return ""


def _http_get_text(url: str) -> str:
    # 需要Playwright渲染的domain（因为评论需要JS加载或点击）
    playwright_domains = [
        'ikea.com',
        'ergotopia.de',
        'westwing.de',
        'thuma.co',
        'sklum.com',
        'inwerk-bueromoebel.de',
        'tikamoon.de',
        'home24.de',
        'tylko.com',
        'sofanella.de',
        'futononline.de',
        'woodica.de',
        'grueneerde.com',
    ]

    # 检查是否需要Playwright
    if any(domain in url for domain in playwright_domains):
        try:
            from scraper_runtime.browser_renderer import render_page_with_playwright
            print(f"[Extractor] Using Playwright for {url.split('/')[2]}")
            html = render_page_with_playwright(url, wait_time=5000, timeout=30000, click_reviews=True)
            if html and len(html) > 10000:
                return html
        except Exception as e:
            print(f"[Extractor] Playwright failed, fallback to HTTP: {e}")

    # 标准HTTP获取
    req = urllib_request.Request(
        url,
        headers={
            "User-Agent": FEZIBO_USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
        },
        method="GET",
    )
    try:
        with urllib_request.urlopen(req, timeout=20) as response:
            return response.read().decode("utf-8", errors="replace")
    except error.HTTPError as exc:
        raise RealExtractionError(
            "TIMEOUT_OR_NETWORK_ERROR",
            f"page fetch failed with status {exc.code}",
            raw_errors={"exception_type": type(exc).__name__, "exception_message": str(exc), "http_status": exc.code},
        ) from exc
    except Exception as exc:
        raise RealExtractionError(
            "TIMEOUT_OR_NETWORK_ERROR",
            f"page fetch failed: {exc}",
            raw_errors={"exception_type": type(exc).__name__, "exception_message": str(exc)},
        ) from exc


def _http_get_json(url: str) -> dict[str, Any]:
    req = urllib_request.Request(
        url,
        headers={
            "User-Agent": FEZIBO_USER_AGENT,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
        },
        method="GET",
    )
    try:
        with urllib_request.urlopen(req, timeout=20) as response:
            raw = response.read().decode("utf-8", errors="replace")
            data = json.loads(raw)
            return data if isinstance(data, dict) else {"data": data}
    except error.HTTPError as exc:
        raise RealExtractionError(
            "API_CAPTURE_FAILED",
            f"review api failed with status {exc.code}",
            raw_errors={"exception_type": type(exc).__name__, "exception_message": str(exc), "http_status": exc.code},
        ) from exc
    except Exception as exc:
        raise RealExtractionError(
            "API_CAPTURE_FAILED",
            f"review api failed: {exc}",
            raw_errors={"exception_type": type(exc).__name__, "exception_message": str(exc)},
        ) from exc


def _first_non_empty(*values: Any) -> Any:
    for value in values:
        if value not in (None, "", [], {}):
            return value
    return None


def _coerce_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(str(value).strip())
    except Exception:
        return None


def _coerce_int(value: Any) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(float(str(value).strip()))
    except Exception:
        return None


def _strip_html(value: Any) -> str:
    if value in (None, ""):
        return ""
    text = re.sub(r"<[^>]+>", " ", unescape(str(value)))
    return re.sub(r"\s+", " ", text).strip()


def _remove_nested_blocks(html: str, tags: tuple[str, ...]) -> str:
    cleaned = html
    for tag in tags:
        cleaned = re.sub(
            rf"<{tag}\b[^>]*>[\s\S]*?</{tag}>",
            " ",
            cleaned,
            flags=re.IGNORECASE,
        )
    return cleaned


def _slice_html_blocks(page_html: str, pattern: re.Pattern[str]) -> list[tuple[str, str]]:
    matches = list(pattern.finditer(page_html))
    blocks: list[tuple[str, str]] = []
    for index, match in enumerate(matches):
        block_start = match.start()
        block_end = matches[index + 1].start() if index + 1 < len(matches) else len(page_html)
        blocks.append((match.group(1), page_html[block_start:block_end]))
    return blocks


def _epoch_ms_to_iso_date(value: str | None) -> str | None:
    milliseconds = _coerce_int(value)
    if milliseconds is None:
        return None
    try:
        from datetime import datetime, timezone

        return datetime.fromtimestamp(milliseconds / 1000, tz=timezone.utc).date().isoformat()
    except Exception:
        return None
