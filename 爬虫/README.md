# Review Crawler Debug Standalone

This project is a standalone debug workbench for product-detail crawling and
product-review crawling.

The runtime goal is a real external-site loop:

- Input is a product-detail URL.
- Provider execution must fetch a real external product page and its real review
  source.
- Phase/checkpoint acceptance must use URLs from the main test set or derived
  test-set files.
- Repo fixtures are allowed only for explicit unit or contract tests. They are
  not valid evidence for provider, API, completeness, smoke-check, or phase
  acceptance.

## Structure

- `frontend/`: standalone Next.js debug frontend.
- `backend/server.py`: standalone HTTP backend.
- `backend/provider.py`: provider adapter.
- `backend/task_contract.py`: task nodes, failure catalog, and normalized task
  contract.
- `scraper_runtime/`: provider runtime. Its default `/extract-reviews` path is
  expected to fetch real external product/review data.
- `docs/testsets/`: derived indexes, boundary samples, and hard-site run lists
  from the read-only main test set.

## Run

### Frontend

```bash
npm --workspace frontend run dev
```

Default URL:

- `http://localhost:3011`

### Backend

```bash
python backend/server.py
```

Default URL:

- `http://127.0.0.1:8011`

### Provider Runtime

```bash
python -m scraper_runtime.server
```

Default URL:

- `http://127.0.0.1:8765`

Backend provider flow:

1. Validate provider runtime configuration.
2. Health-check the provider runtime.
3. Start `scraper-api` via Docker Compose when auto-start is enabled.
4. Call `POST /extract-reviews`.
5. Map the provider result into the backend task contract.

## Environment

- `REVIEW_CRAWLER_PROVIDER_MODE=docker`
- `REVIEW_CRAWLER_DOCKER_API_BASE=http://127.0.0.1:8765`
- `REVIEW_CRAWLER_SCRAPER_COMPOSE_FILE=/path/to/docker-compose.yml`
- `REVIEW_CRAWLER_SCRAPER_WORKING_DIR=/path/to/scraper-project`
- `REVIEW_CRAWLER_ACTIVE_TESTSET_PATH=/path/to/active-testset-derived.md`
- `REVIEW_CRAWLER_ARCHIVE_VALIDATED_TESTSET_PATH=/path/to/archive-testset.md`
- `REVIEW_CRAWLER_TIMEOUT_SECONDS=45`
- `REVIEW_CRAWLER_INCLUDE_DIAGNOSTICS=1`
- `REVIEW_CRAWLER_ALLOW_BROWSER_FALLBACK=1`
- `REVIEW_CRAWLER_AUTO_START_DOCKER_API=1`
- `LOG_LEVEL=INFO`

When running `python -m scraper_runtime.server` manually, set
`REVIEW_CRAWLER_AUTO_START_DOCKER_API=0` for the backend process.

If the active testset path is missing or invalid, `/review-crawler/testsets/active`
and `/review-crawler/testsets/active/run-next` return `configuration_error`
instead of manufacturing empty or fake testset data.

## Runtime Logging

The backend emits one JSON object per log line through Python standard
`logging`. Each line includes `ts`, `level`, `logger`, `event`, and `message`.
Request and task correlation fields use `request_id`, `task_id`, `site_id`, and
`provider_mode` when available. `LOG_LEVEL` controls the minimum emitted level.

Logs are for service observability only. Task `events` remain the user-facing
node timeline, `raw_errors` keep structured native exception context, and
`evidence` keeps crawl/debug evidence. Runtime logs intentionally omit full HTML,
full response bodies, full traceback payloads, and large task artifacts.

## Acceptance Rule

Unit tests can use explicit fixtures for deterministic mapping and storage
coverage. Any claim that the provider, backend API, review completeness, or a
phase checkpoint is complete must include a run against a real external URL from
the main test set or a derived test-set file.

Phase 9 verification details and real-URL smoke commands are recorded in
`docs/testsets/phase9-real-url-smoke-check.md`.
