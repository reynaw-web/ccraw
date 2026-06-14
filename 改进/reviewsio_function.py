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

    product = {
        "title": context.get("title", ""),
        "brand": context.get("brand", ""),
        "price": None,
        "currency": "",
        "availability": "",
        "rating": None,
        "review_count": total or 0,
        "sku": sku,
        "product_id": "",
        "variants": [],
        "specs": {},
        "description": "",
        "breadcrumbs": [],
    }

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
                "title": "jsonld",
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


