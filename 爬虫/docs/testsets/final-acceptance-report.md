# Final Acceptance Report

## Goal

Validate that the crawler backend meets the backend goal from `D:\桌面\6.12\backend-development-plan.md`: accept product-detail URLs, call the real crawler provider, extract product data and product-level full reviews, persist structured results, and expose enough diagnostics to the frontend.

## Scope

- Main development plan completed through Task 10.3.
- Validation uses real URLs from the main or derived testset.
- Main testset remains read-only.
- No mock/fake/fallback success evidence is accepted.
- Main-testset notes such as no product reviews or company/brand reviews only are treated as `product_only_boundary` acceptance cases.

## Main Testset Integrity

| check | result | evidence |
| --- | --- | --- |
| Pre-run SHA256 | pass | `90221078C7EBA262B8F3C50DA799FDFBAAF68319D474BD99BB14D2DC400A6F9F` |
| Post-run SHA256 | pass | `90221078C7EBA262B8F3C50DA799FDFBAAF68319D474BD99BB14D2DC400A6F9F` |
| Git status | not_applicable | `D:\桌面\6.12` is not a git repository; hash is the integrity evidence. |

## Static Baseline

| command | result | evidence |
| --- | --- | --- |
| `python -m py_compile backend\task_contract.py backend\server.py backend\provider.py backend\storage.py scraper_runtime\real_extractor.py scraper_runtime\server.py` | pass | exit code 0 |
| `python -m unittest discover -s backend\tests` | pass | `Ran 88 tests in 45.195s`, `OK` |
| `npm --workspace frontend run typecheck` | blocked | failed because `tsc` was not recognized by Windows shell from workspace script |
| `node node_modules\typescript\bin\tsc --noEmit -p frontend\tsconfig.json` | pass | exit code 0, no TypeScript diagnostics |
| `node ..\node_modules\next\dist\bin\next build` | pass | Next.js 15.5.18 compiled and generated static pages successfully |

## Runtime Environment

| check | result | evidence |
| --- | --- | --- |
| Redis | pass | `redis-cli -n 15 PING` returned `PONG` |
| Provider runtime | pass | `http://127.0.0.1:8765/health` returned `status=ok`, `service=local-scraper-runtime` |
| Backend health | pass | `http://127.0.0.1:8011/health` returned `status=ok`, `provider_mode=docker`, `docker_api_base=http://127.0.0.1:8765` |
| Frontend server | pass | `http://localhost:3011` returned HTML; screenshot saved at `docs/testsets/frontend-evidence/2026-06-13_frontend-home.png` |
| Active testset endpoint | fail | Initial check returned 90 URLs / 45 sites; final check timed out after 60s. Backend logs show Redis/socket `WinError 10048`. |
| Redis persistence smoke | fail_with_evidence | Task `task-0002` created for Desktronic; `task:task-0002` existed, but product/reviews keys did not because task failed with `TIMEOUT_OR_NETWORK_ERROR`. |

## Real URL Run Summary

Source: `docs/testsets/final-acceptance-run.md`

| metric | value |
| --- | ---: |
| Total real URLs run | 33 |
| success_target_reached | 1 |
| success_available_exhausted | 3 |
| no_product_reviews | 0 |
| partial_blocked | 0 |
| failed | 29 |
| Product endpoint readable | 33 |
| Reviews-required rows | 26 |
| Product-only boundary rows | 7 |
| Product-only boundary incorrectly failed due to zero reviews | 0 |
| Raw errors available for failed/partial tasks | 29 |
| Full-crawl claims without auditable evidence | 0 |

Notable successful/usable rows:

| row_id | task_id | status | captured_count | notes |
| --- | --- | --- | ---: | --- |
| `yi-zi-sihoo:1` | `task-0009` | `success_target_reached` | 100 | Review target reached, but product snapshot still has `PRODUCT_DATA_EXTRACTION_FAILED` / missing title evidence. |
| `zou-bu-ji-urevo:1` | `task-0015` | `success_available_exhausted` | 85 | Full-crawl evidence present with `site_visible_reviews_exhausted`. |
| `sheng-jiang-zhuo-fezibo:1` | `task-0022` | `success_available_exhausted` | 59 | Bottom-review/continuation sample passed with auditable exhausted evidence. |
| `sheng-jiang-zhuo-fezibo:2` | `task-0023` | `success_available_exhausted` | 41 | Second Fezibo continuation sample passed with auditable exhausted evidence. |

## Frontend Integration

| case | url | task_id | api_status | frontend_status_visible | product_visible | reviews_visible | diagnostics_visible | screenshot_path | console_error_count | network_api_statuses | result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | --- | --- |
| home_load | `http://localhost:3011` | n/a | `GET /review-crawler/tasks=200` | n/a | form visible | tabs visible | loading/detail area visible | `docs/testsets/frontend-evidence/2026-06-13_frontend-home.png` | 1 | `tasks=200` | partial |
| ui_create_success_sample | `https://sihoooffice.de/en/products/doro-s300-ergonomischer-buerostuehle` | not_created_by_ui | `POST /review-crawler/tasks=500/empty response` | false | false | false | error banner visible | `docs/testsets/frontend-evidence/2026-06-13_frontend-home.png` | 3 | `OPTIONS /tasks=204`, `POST /tasks=500`; backend log `WinError 10048` | fail |
| direct_api_control | `https://sihoooffice.de/en/products/doro-s300-ergonomischer-buerostuehle` | `task-0037` | `POST /review-crawler/tasks=201` | false | API only | API only | API only | `docs/testsets/frontend-evidence/2026-06-13_frontend-home.png` | n/a | direct backend POST succeeded | control_only |

Frontend conclusion: frontend can load, but the UI create-task path could not complete during validation. Browser console showed `Failed to fetch` / `ERR_EMPTY_RESPONSE`; backend logs around the same time show Redis/socket `WinError 10048` on `/review-crawler/testsets/active` and `/review-crawler/tasks`. This prevents frontend integration from passing.

## Environment Docs

| item | result | evidence |
| --- | --- | --- |
| Required env vars documented | pass | README documents provider mode/base, compose file, working dir, active testset path, timeout, diagnostics, browser fallback, auto-start, and log level. |
| Startup commands documented | pass | README documents `python -m scraper_runtime.server`, `python backend\server.py`, and `npm --workspace frontend run dev`; ports 8765/8011/3011 were used. |
| Provider unavailable behavior | not_completed | Explicit stop-provider check was not run after frontend/backend socket exhaustion appeared; earlier unit/API tests and logs show provider unavailable failures are represented, but this final acceptance run does not count that as a pass. |

## Hard-Site Rollout

`docs/testsets/hard-site-rollout.md` was updated with `## Final Acceptance Hard Sites`. It includes every failed row and the successful SIHOO row with non-none `product_mapping_failed` bucket. Each row has priority, latest task id, observed status, evidence, proposed fix, and regression command pattern.

## Result Summary

| item | result | evidence |
| --- | --- | --- |
| Unit and contract tests | pass | 88 backend tests OK |
| Backend health | pass | `/health` returned ok at final check |
| Provider runtime | pass | provider `/health` returned ok at final check |
| Real URL run count | pass | 33 terminal real URL records |
| Product endpoint readable | partial | endpoint returned 200 for 33 rows, but many failed rows have empty/missing product evidence; SIHOO success still has product mapping failure |
| Reviews endpoint readable | partial | reviews-required rows were queried, but only 4 rows produced usable review captures |
| Product-only boundary handling | fail | 7 boundary rows were run; none failed solely due zero reviews, but all 7 terminal rows are `failed` rather than product-boundary pass |
| Completeness evidence valid | pass_with_known_hard_sites | `Full-crawl claims without auditable evidence = 0` |
| Frontend integration | fail | UI create-task path failed with `Failed to fetch` / backend `WinError 10048` |
| Environment docs | pass | README contains required env vars and startup commands |
| Hard-site list updated | pass | Final Acceptance Hard Sites appended |

## Acceptance Decision

- `pass`: All acceptance gates pass, and remaining hard sites are either excluded by plan scope or documented as non-blocking real-site limitations.
- `pass_with_known_hard_sites`: Core backend goal is met; some real sites remain partial/failed but every failure is classified, reproducible, and listed in hard-site rollout.
- `blocked`: Environment prevents real validation, such as Redis/provider/backend cannot run.
- `fail`: Core backend goal is not met, such as product/review endpoints cannot return real persisted data, full-crawl completion is claimed without evidence, or failures are hidden.

## Quantitative Gates

`pass` requires all of these:

- Main testset hash unchanged.
- Static backend/frontend checks passed.
- Redis PING passed and at least one task was verified through Redis persisted keys.
- Provider/backend/frontend all ran during validation.
- At least 30 real URLs were run to terminal status.
- Product endpoint readable for every terminal non-environment task.
- Reviews endpoint readable for every terminal non-environment task where `reviews_required=true`.
- `product_only_boundary` samples have readable product endpoint and are not failed solely because product reviews are absent.
- Non-annotated URLs are treated as manually confirmed to have product reviews; a zero-review result for them cannot be counted as `no_product_reviews` without new manual evidence.
- `Full-crawl claims without auditable evidence = 0`.
- All `partial_blocked` and `failed` rows have `failure_bucket`, raw failure evidence or stop reason, and `next_action`.
- Frontend evidence includes screenshot path, console error count, and Network/API status for at least 3 cases.

`pass_with_known_hard_sites` requires all of these:

- Main testset hash unchanged.
- Redis/provider/backend/frontend ran, and environment was not the blocker.
- At least 30 real URLs were run to terminal status.
- Product/reviews endpoints are readable for all terminal non-environment tasks where the API contract says data should exist.
- Product endpoint is readable for every `product_only_boundary` task, and 0 reviews on those tasks are not counted as crawler failure.
- Non-annotated `product_and_reviews` tasks with `captured_count=0` are classified as hard sites or environment blockers, not accepted as `no_product_reviews`.
- All `partial_blocked` and `failed` rows are 100% classified with `failure_bucket`, raw failure evidence or stop reason, and `next_action`.
- Every hard site is recorded in `hard-site-rollout.md` or explicitly marked `Excluded`.
- `Full-crawl claims without auditable evidence = 0`.
- No failed or partial task is hidden or displayed as ordinary success in frontend evidence.

`blocked` applies when Redis, provider, backend, frontend, or network conditions prevent meaningful real validation.

`fail` applies when any core contract is broken, especially fake success, missing persisted data, endpoint unreadability for completed tasks, or full-crawl success without evidence.

Decision: `fail`

Rationale: The environment was sufficient to run 33 real URLs to terminal status, so this is not merely blocked. However, only 4/33 rows produced successful or exhausted review captures, 29/33 failed, all 7 product-only boundary samples failed, the SIHOO success still exposed product mapping failure, active testset/frontend API paths degraded with Redis socket `WinError 10048`, and frontend UI task creation did not pass. The run preserved real failures and evidence rather than converting them to success.

## User Acceptance Checklist

- [ ] 我确认主测试集没有被修改。
- [ ] 我确认真实 URL 验收记录已写入 `final-acceptance-run.md`。
- [ ] 我确认前端能读取并展示 task/product/reviews/completeness/raw errors。
- [ ] 我确认失败样本没有被伪造成成功。
- [ ] 我确认无证据时不会标记全量评论完成。
- [ ] 我确认主测试集备注为无商品评论/无商品评价/只有公司评价的 URL 已按商品详情边界样本验收，没有因 0 评论被误判失败。
- [ ] 我确认除明确无评论备注主站外，其他 URL 均按人工确认有商品评论处理；0 评论结果没有被误判为站点本身无评论。
- [ ] 我确认难站已进入 `hard-site-rollout.md`。
- [ ] 我确认部署和运行命令可复现。
- [ ] 我确认本轮验收结论可以作为项目后端目标完成判断。
