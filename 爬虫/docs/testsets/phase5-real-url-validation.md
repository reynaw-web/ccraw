# Phase 5 Real URL Validation

Phase 5 cannot be closed with fixture or local-only provider tests. This record
keeps the real external URL evidence required by the plan and README.

## 2026-06-13 Fezibo Backend API Run

- Source row: `docs/testsets/active-testset-derived.md`, `sheng-jiang-zhuo-fezibo:1`
- URL: `https://fezibo.de/products/fezibo-brasa-elektrisch-hoehenverstellbarer-schreibtisch?variant1=42598848364723&variant2=42692299423923`
- Command shape: started local `scraper_runtime.server`, started backend `ReviewCrawlerHandler` with `REVIEW_CRAWLER_AUTO_START_DOCKER_API=0`, created a backend task with `crawl_target=product_and_reviews`, `strategy_level=auto`, `review_mode=all`, then fetched task detail and events.
- HTTP evidence: task create `201`, task detail `200`, task events `200`.
- Provider evidence: `provider_mode=docker`, `strategy_used=fezibo_review_api`, `review_system=Fezibo UGC`.
- Result state: `status=success`, `task_result_status=success_available_exhausted`.
- Completeness evidence: `captured_count=59`, `deduped_count=59`, `deduped_reviews=59`, `duplicate_reviews_removed=0`, `page_claimed_reviews=59`, `stored_reviews_total=59`, `task_reviews_preview_count=59`.
- Full crawl evidence: `available_exhausted=true`, `full_crawl_reached=true`, `target_reached=true`, `stop_reason=site_visible_reviews_exhausted`, `pagination_attempts=6`, `pagination_successes=6`, `full_crawl_evidence.pagination_successes=6`.
- First stored review evidence: `review_id=10124`, `raw_review_id=fezibo-10124`, `author=Heike W`, `rating=4.0`, `title=Preis-Leistung Top`, `source_api=fezibo-ugc-list`.

Conclusion: this run is valid Phase 5 real external URL evidence for the
Fezibo bottom-of-page product review case. It does not mark other unrun rows as
passed.

## 2026-06-13 UREVO Backend API Run

- Source row: `docs/testsets/active-testset-derived.md`, `zou-bu-ji-urevo:1`
- URL: `https://www.urevo.com/products/urevo-cyberpad-for-home-treadmill`
- Command shape: started local `scraper_runtime.server`, started backend `ReviewCrawlerHandler` with `REVIEW_CRAWLER_AUTO_START_DOCKER_API=0`, created a backend task with `crawl_target=product_and_reviews`, `strategy_level=L2`, `review_mode=all`, then fetched task detail and events.
- HTTP evidence: task create `201`, task detail `200`, task events `200`.
- Provider evidence: `provider_mode=docker`, `strategy_used=loox_widget_html`, `review_system=Loox`.
- Result state: `status=failed`, `task_result_status=partial_blocked`, `primary_failure_type=INCOMPLETE_FULL_REVIEW_CRAWL`, `primary_failed_node_id=review_continuation`.
- Completeness evidence: `captured_count=20`, `deduped_count=20`, `deduped_reviews=20`, `duplicate_reviews_removed=0`, `page_claimed_reviews=84`, `declared_count=84`, `pagination_attempts=1`, `pagination_successes=1`, `stop_reason=incomplete_full_review_crawl`, `full_crawl_reached=false`.
- Continuation evidence: `load_more_selector=#loadMore`, `next_page_url=https://loox.io/widget/ODC4W-aISR/reviews/9999704752412?h=1781048847280&total=84&limit=20&language=en&page=2`, `pagination_param_keys=h/total/limit/language/page`.
- Task node evidence: `review_continuation.status=failed`, `review_continuation.failure.failure_type=INCOMPLETE_FULL_REVIEW_CRAWL`, `review_continuation.diagnostics.stop_reason=incomplete_full_review_crawl`.
- First stored review evidence: `raw_review_id=CCdAOo1zi5`, `author=Mad S.`, `date=2025-10-12`, `rating=5.0`, `content=Super quiet and stable. I can walk during Zoom meetings without anyone noticing. Perfect for working from home and staying active.`

Conclusion: this run is valid Phase 5 real external URL evidence for the
continuation-failure branch. It proves the backend keeps real product reviews,
maps the failure to `review_continuation`, and keeps `review_completeness`
honest instead of claiming full crawl success.
