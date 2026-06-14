# Phase 9 Real URL Smoke Check

Phase 9 unit and integration tests may use explicit dictionaries to verify
mapping, storage, and API error behavior. Phase 9 acceptance still requires a
real external product URL from a derived test-set file.

## Required Real URL Inputs

Use one of these derived-testset URLs:

- Fezibo row: `docs/testsets/active-testset-derived.md`, `sheng-jiang-zhuo-fezibo:1`
  `https://fezibo.de/products/fezibo-brasa-elektrisch-hoehenverstellbarer-schreibtisch?variant1=42598848364723&variant2=42692299423923`
- UREVO row: `docs/testsets/active-testset-derived.md`, `zou-bu-ji-urevo:1`
  `https://www.urevo.com/products/urevo-cyberpad-for-home-treadmill`

## Manual Smoke Procedure

1. Start Redis and clear the selected test database.
2. Start the real provider runtime:

```powershell
python -m scraper_runtime.server
```

3. Start the backend with provider auto-start disabled:

```powershell
$env:REVIEW_CRAWLER_REDIS_URL = "redis://127.0.0.1:6379/15"
$env:REVIEW_CRAWLER_DOCKER_API_BASE = "http://127.0.0.1:8765"
$env:REVIEW_CRAWLER_AUTO_START_DOCKER_API = "0"
python backend/server.py
```

4. Submit one real URL:

```powershell
$body = @{
  url = "https://fezibo.de/products/fezibo-brasa-elektrisch-hoehenverstellbarer-schreibtisch?variant1=42598848364723&variant2=42692299423923"
  crawl_target = "product_and_reviews"
  strategy_level = "auto"
  review_mode = "all"
  debug_level = "standard"
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8011/review-crawler/tasks" -ContentType "application/json" -Body $body
```

5. Poll the task detail, events, product, reviews, evidence, and raw-errors
   endpoints. A valid smoke result is either:

- `success_target_reached` or `success_available_exhausted` with real product
  fields and real stored reviews, or
- `partial_blocked` / `failed` with visible native provider error, raw error,
  failed node, and evidence. Failure is acceptable only when it exposes the real
  provider failure and does not claim fake success.

## 2026-06-13 Baseline Evidence

Phase 5 already recorded real backend runs for both URLs above in
`docs/testsets/phase5-real-url-validation.md`. Phase 9 reuses those URLs for
the smoke procedure and adds automated tests for deterministic mapping, Redis
round-trip behavior, API validation, missing-resource responses, and provider
unavailable failure visibility.

## 2026-06-13 Phase 9 Smoke Run

Runtime:

- Redis DB: `redis://127.0.0.1:6379/15`
- Provider: `python -m scraper_runtime.server`
- Backend env:
  - `REVIEW_CRAWLER_REDIS_URL=redis://127.0.0.1:6379/15`
  - `REVIEW_CRAWLER_DOCKER_API_BASE=http://127.0.0.1:8765`
  - `REVIEW_CRAWLER_AUTO_START_DOCKER_API=0`

Input URL from `docs/testsets/active-testset-derived.md`,
`sheng-jiang-zhuo-fezibo:1`:

```text
https://fezibo.de/products/fezibo-brasa-elektrisch-hoehenverstellbarer-schreibtisch?variant1=42598848364723&variant2=42692299423923
```

Observed backend result:

```json
{
  "task_id": "task-0001",
  "status": "success",
  "task_result_status": "success_available_exhausted",
  "primary_failure_type": null,
  "primary_failed_node_id": null,
  "product_title": "Brasa/Rustikal Braun / 140cm x 60cm",
  "product_brand": "FEZIBO",
  "product_missing_fields": "original_price,discount",
  "reviews_returned_count": 5,
  "reviews_total_count": 59,
  "captured_count": 59,
  "events_count": 20,
  "raw_error_type": "provider_response",
  "raw_error_message": "",
  "failure_stop_reason": null,
  "first_node_status": "success"
}
```

The smoke run used the real provider runtime and a real product URL. The result
kept real product fields, persisted real reviews, exposed endpoint data for
task detail/events/product/reviews/evidence/raw-errors, and did not claim fake
success.

## 2026-06-13 Phase 9 Re-Verification

Runtime:

- Redis DB: `redis://127.0.0.1:6379/15`, cleared with `redis-cli -n 15 FLUSHDB`.
- Provider: `python -m scraper_runtime.server`.
- Backend env:
  - `REVIEW_CRAWLER_REDIS_URL=redis://127.0.0.1:6379/15`
  - `REVIEW_CRAWLER_DOCKER_API_BASE=http://127.0.0.1:8765`
  - `REVIEW_CRAWLER_AUTO_START_DOCKER_API=0`
  - `REVIEW_CRAWLER_ACTIVE_TESTSET_PATH=D:\桌面\6.12\爬虫\docs\testsets\active-testset-derived.md`

Input URL from `docs/testsets/active-testset-derived.md`,
`sheng-jiang-zhuo-fezibo:1`:

```text
https://fezibo.de/products/fezibo-brasa-elektrisch-hoehenverstellbarer-schreibtisch?variant1=42598848364723&variant2=42692299423923
```

Observed backend result:

```json
{
  "task_id": "task-0001",
  "status": "success",
  "task_result_status": "success_available_exhausted",
  "provider_mode": "docker",
  "strategy_used": "fezibo_review_api",
  "review_system": "Fezibo UGC",
  "product_title": "Brasa/Rustikal Braun / 140cm x 60cm",
  "product_brand": "FEZIBO",
  "reviews_returned_count": 5,
  "reviews_total_count": 59,
  "captured_count": 59,
  "deduped_count": 59,
  "available_exhausted": true,
  "full_crawl_reached": true,
  "stop_reason": "site_visible_reviews_exhausted",
  "pagination_attempts": 6,
  "pagination_successes": 6,
  "events_count": 20,
  "raw_error_count": 13,
  "first_review_id": "10124",
  "first_review_author": "Heike W",
  "first_review_source_api": "fezibo-ugc-list"
}
```

Automated verification run:

```powershell
python -m unittest backend.tests.test_phase9_mapping_contracts backend.tests.test_phase9_redis_storage backend.tests.test_phase9_api_integration
python -m unittest discover -s backend/tests -p "test*.py"
```

Results:

- Phase 9 focused tests: `Ran 10 tests ... OK`.
- Full backend test discovery: `Ran 83 tests ... OK`.
- Runtime hardcoded-path audit found only derived-testset source notes, UI/test
  fixture examples, and Windows path literals inside Phase 8 path-config tests;
  no runtime provider/testset hardcoded external path was found.
