# 爬虫后端最终验收 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 以当前 Phase 10.3 已完成状态为基点，验证后端是否达到 `backend-development-plan.md` 中定义的目标：接收商品详情页 URL，调用真实爬虫 provider，提取商品数据和商品级全量评论，持久化结构化结果，并向前端暴露足够的过程诊断信息。

**Architecture:** 验收不修改主测试集 `D:\桌面\6.12\完整测试集.md`，所有运行记录、失败分桶、难站攻坚和最终报告都写入派生文件。验收必须使用真实 URL、真实 provider、真实 backend、真实 frontend/API，不允许 mock/fake/fallback success 或伪成功作为通过证据；允许真实浏览器渲染 fallback 作为页面访问策略，但失败必须暴露真实错误。

**Tech Stack:** Python backend, scraper_runtime provider, Redis storage, Next.js frontend, PowerShell, unittest, real external product-detail URLs from derived testset files.

---

## 验收范围

本计划覆盖 5 个收尾项：

1. 真实主测试集更大范围验收。
2. 前端联调和体验检查。
3. 难站专项攻坚清单继续减少失败样本。
4. 部署、运行文档、环境配置确认。
5. 最终验收确认。

不在本轮验收范围内：

- 商品发现、分类页抓取、搜索页抓取。
- 商品图片或评论图片二进制下载。
- OCR。
- 用 mock/fake provider 替代真实 provider 证明通过。
- 修改 `D:\桌面\6.12\完整测试集.md`。

## 主测试集备注口径

主测试集或派生测试集里的用户冒号备注是验收口径的一部分，不是普通说明文字。

- 备注为“网站本身无商品评论”“网站本身无商品评价”“只有公司评价，无商品评价”等主站，其下 URL 按 `product_only_boundary` 验收：只要求商品详情数据链路通过，不要求抓到商品评论。
- 这类 URL 仍可用于验证 `no_product_reviews` 或 `brand_reviews_only` 边界，但不能因为评论数为 0 判定爬虫失败。
- 这类 URL 的最低通过条件是 product endpoint 可读，商品字段缺失有 evidence/missing_fields，任务没有伪造评论成功。
- 如果执行者选择显式提交 `crawl_target=product_only`，则该样本的 reviews endpoint 只需返回空列表、not requested 语义或明确无评论说明，不作为失败门槛。
- 如果执行者仍用 `crawl_target=product_and_reviews` 跑这类样本，允许终态为 `no_product_reviews`；只要 product endpoint 可读且无伪造评论，就可记为边界通过。
- 备注为“既有商品评价又有品牌评价，你要区分开”的样本不能按 `product_only_boundary` 排除；它必须验证商品评论与品牌/公司评价区分能力。
- 除上述明确备注为无商品评论/无商品评价/只有公司评价的主站外，其余主站 URL 均视为用户人工确认“肯定有商品评论”，只是数量多少不同。
- 对这些默认有评论的 URL，`captured_count=0` 不能直接解释为 `no_product_reviews` 或站点本身无评论；必须记录为抓取失败、评论系统未识别、反爬/分页/load-more/iframe 等真实失败桶之一，除非有新的人工证据推翻测试集口径。
- 对默认有评论的 URL，只抓到少量评论不算失败；但若未达到 `review_limit`，必须用完整度字段说明是 `success_available_exhausted`、`partial_blocked`，或其他可审计停止原因。

## 当前基线

- 已完成到 `backend-development-plan.md` 的 `Task 10.3：第三轮交付，全量评论链路`。
- 最近验证记录：
  - `python -m unittest backend.tests.test_scraper_runtime_real_extraction` 通过。
  - `python -m unittest backend.tests.test_phase9_mapping_contracts` 通过。
  - `python -m py_compile backend\task_contract.py scraper_runtime\real_extractor.py` 通过。
  - `python -m unittest discover -s backend\tests` 曾通过，结果为 `Ran 88 tests ... OK`。
- 真实验收不能只依赖单元测试，必须跑真实 URL。

## 当前结论口径

- 按本验收 plan 可以把项目验收闭环跑完，但在真实验收执行完成前，不能直接判定“已达到后端目标”。
- 当前代码具备执行最终验收闭环的基础：backend 已有 task/product/reviews/evidence/raw-errors endpoints，provider 会调用真实 runtime `/extract-reviews`，storage 使用 Redis 持久化，frontend 已接入这些 API，派生测试集已覆盖多站点真实 URL。
- 当前还缺最终验收产物：`final-acceptance-run.md`、`final-acceptance-report.md` 尚未生成，`hard-site-rollout.md` 也需要基于本轮真实运行结果更新。
- 真实执行后只允许给出 `pass`、`pass_with_known_hard_sites`、`blocked` 或 `fail` 四类结论；不能在执行前预设稳定 `pass`。
- 如果严格按当前真实环境执行，较现实的结果可能是 `pass_with_known_hard_sites`、`blocked` 或 `fail`。只有 Redis、provider、backend、frontend 均可运行，且 30 条以上真实 URL 的结果满足总验收门禁时，才可给出 `pass`。
- `pass_with_known_hard_sites` 不是宽松通过：只有核心后端链路真实可用、所有失败都有分类和下一步、且无证据全量完成声明为 0 时才允许使用。

## 请求契约口径

- 本验收计划中的任务创建请求必须使用当前后端实际支持的 `review_limit` 字段。
- `max_reviews` 仍可作为兼容字段，但验收命令统一使用 `review_limit`，避免目标条数退回默认值。
- 不使用 `requested_review_count`，因为当前后端不会识别该字段；使用它会导致目标条数偏离验收口径。

## 终态和轮询口径

任务创建接口可能先返回运行中任务，真实 provider 在后台线程继续执行。每个 `task_id` 必须轮询到终态后才能写入验收结果。

终态集合：

- `success_target_reached`
- `success_available_exhausted`
- `no_product_reviews`
- `partial_blocked`
- `failed`

轮询规则：

- 每 5 秒读取一次 task detail。
- 最长等待 180 秒。
- 180 秒仍未进入终态时，记录为 `failed`，`failure_bucket=task_timeout`，`next_action=inspect_backend_provider_logs`。
- 超时任务不能跳过，不能计入成功，也不能作为 product/reviews endpoint 通过证据。

## 验收产物

执行本计划后必须生成或更新以下派生文件：

- 新建：`D:\桌面\6.12\爬虫\docs\testsets\final-acceptance-run.md`
- 更新：`D:\桌面\6.12\爬虫\docs\testsets\hard-site-rollout.md`
- 新建：`D:\桌面\6.12\爬虫\docs\testsets\final-acceptance-report.md`

每个派生文件必须满足：

- URL 只能来自 `D:\桌面\6.12\完整测试集.md` 或 `D:\桌面\6.12\爬虫\docs\testsets\active-testset-derived.md`。
- 每条运行记录必须包含 `row_id`、`url`、`acceptance_mode`、`task_id`、`task_result_status`、`captured_count`、`declared_count`、`stop_reason`、`raw_error_count`、`failure_bucket`、`next_action`。
- 真实失败要保留，不得改写成成功。

---

### Task 1: 环境和静态基线验收

**Files:**

- Read: `D:\桌面\6.12\backend-development-plan.md`
- Read: `D:\桌面\6.12\爬虫\README.md`
- Read: `D:\桌面\6.12\爬虫\package.json`
- Read: `D:\桌面\6.12\爬虫\frontend\package.json`
- Read: `D:\桌面\6.12\爬虫\docs\testsets\active-testset-derived.md`

- [ ] **Step 1: 确认项目路径**

Run:

```powershell
Get-ChildItem -Force D:\桌面\6.12
```

Expected:

- 能看到 `backend-development-plan.md`。
- 能看到 `完整测试集.md`。
- 能看到 `爬虫` 目录。

- [ ] **Step 2: 记录主测试集验收前 hash**

Run:

```powershell
Get-FileHash "D:\桌面\6.12\完整测试集.md" -Algorithm SHA256
```

Expected:

- 将 hash 写入 `final-acceptance-report.md` 的 `Main Testset Integrity` 小节。
- 如果目录是 git 仓库，也可额外运行：

```powershell
git status -- "D:\桌面\6.12\完整测试集.md"
```

Expected:

- 如果不是 git 仓库，记录 `not a git repository`，以 hash 对比作为主证据。
-
- [ ] **Step 3: 记录验收前 git 状态或无 git 状态**

Run from `D:\桌面\6.12`:

```powershell
git status --short
```

Expected:

- 如果是 git 仓库，记录输出，后续确认主测试集未改。
- 如果不是 git 仓库，记录该事实，后续只用 `Get-FileHash` 对比。

- [ ] **Step 4: 确认代码基线无语法错误**

Run from `D:\桌面\6.12\爬虫`:

```powershell
python -m py_compile backend\task_contract.py backend\server.py backend\provider.py backend\storage.py scraper_runtime\real_extractor.py scraper_runtime\server.py
```

Expected:

- 命令退出码为 `0`。
- 没有 Python syntax error。

- [ ] **Step 5: 跑后端全量单元和契约测试**

Run from `D:\桌面\6.12\爬虫`:

```powershell
python -m unittest discover -s backend\tests
```

Expected:

- 输出 `OK`。
- 若失败，停止进入真实 URL 验收，先记录失败测试名和错误栈到 `final-acceptance-report.md`。

- [ ] **Step 6: 跑前端类型检查**

Run from `D:\桌面\6.12\爬虫`:

```powershell
npm --workspace frontend run typecheck
```

Expected:

- TypeScript 退出码为 `0`。
- 若失败，记录失败文件和错误到 `final-acceptance-report.md`。

- [ ] **Step 7: 跑前端构建或 lint**

Run from `D:\桌面\6.12\爬虫`:

```powershell
npm --workspace frontend run build
```

Expected:

- Next.js build 成功。
- 若 build 因环境问题失败，必须记录具体错误；不能用“前端未验收”替代通过结论。

---

### Task 2: 启动真实运行环境

**Files:**

- Read: `D:\桌面\6.12\爬虫\README.md`
- Runtime: `D:\桌面\6.12\爬虫\backend\server.py`
- Runtime: `D:\桌面\6.12\爬虫\scraper_runtime\server.py`
- Runtime: `D:\桌面\6.12\爬虫\frontend`

- [ ] **Step 1: 设置验收环境变量**

Run in the PowerShell session used for backend:

```powershell
$env:REVIEW_CRAWLER_PROVIDER_MODE="docker"
$env:REVIEW_CRAWLER_DOCKER_API_BASE="http://127.0.0.1:8765"
$env:REVIEW_CRAWLER_SCRAPER_COMPOSE_FILE="D:\桌面\6.12\爬虫\scraper_runtime\docker-compose.yml"
$env:REVIEW_CRAWLER_SCRAPER_WORKING_DIR="D:\桌面\6.12\爬虫\scraper_runtime"
$env:REVIEW_CRAWLER_ACTIVE_TESTSET_PATH="D:\桌面\6.12\爬虫\docs\testsets\active-testset-derived.md"
$env:REVIEW_CRAWLER_TIMEOUT_SECONDS="45"
$env:REVIEW_CRAWLER_INCLUDE_DIAGNOSTICS="1"
$env:REVIEW_CRAWLER_ALLOW_BROWSER_FALLBACK="1"
$env:REVIEW_CRAWLER_AUTO_START_DOCKER_API="0"
$env:LOG_LEVEL="INFO"
```

Expected:

- 环境变量只影响当前 PowerShell session。
- 不新增任何 mock/fake/fallback 成功路径。
- `REVIEW_CRAWLER_ALLOW_BROWSER_FALLBACK=1` 只允许真实浏览器渲染策略参与抓取；它不是 fake/mock/fallback success。浏览器策略失败时必须暴露真实错误，不能伪造成成功。

- [ ] **Step 2: 显式检查 Redis 可用性**

Run:

```powershell
redis-cli -n 15 PING
```

Expected:

- 输出 `PONG`。
- 如果 `redis-cli` 不可用，记录为 `blocked`，除非能用项目内 Redis client 证明 `redis://127.0.0.1:6379/15` 可读写。
- Redis 不可用时不能进入真实 URL 验收。

- [ ] **Step 3: 启动 provider runtime**

Run from `D:\桌面\6.12\爬虫` in a dedicated terminal:

```powershell
python -m scraper_runtime.server
```

Expected:

- Provider runtime 监听 `http://127.0.0.1:8765`。
- 启动失败时，记录 stdout/stderr 到 `final-acceptance-report.md`，不进入伪成功。

- [ ] **Step 4: 启动 backend**

Run from `D:\桌面\6.12\爬虫` in a dedicated terminal with the environment from Step 1:

```powershell
python backend\server.py
```

Expected:

- Backend 监听 `http://127.0.0.1:8011`。
- 日志包含结构化启动日志。

- [ ] **Step 5: 启动 frontend**

Run from `D:\桌面\6.12\爬虫` in a dedicated terminal:

```powershell
npm --workspace frontend run dev
```

Expected:

- Frontend 监听 `http://localhost:3011`。

- [ ] **Step 6: 健康检查**

Run:

```powershell
Invoke-RestMethod http://127.0.0.1:8011/health | ConvertTo-Json -Depth 8
```

Expected:

- 返回 backend health JSON。
- 如包含 provider 配置或 Redis 错误，必须记录为环境阻塞，不得继续声称验收通过。

- [ ] **Step 7: 创建一条真实任务并验证 Redis 持久化回读**

Run:

```powershell
$body = @{
  url = "https://desktronic.de/products/hohenverstellbarer-schreibtisch"
  review_limit = 10
  include_diagnostics = $true
} | ConvertTo-Json
$created = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8011/review-crawler/tasks" -ContentType "application/json" -Body $body
$created | ConvertTo-Json -Depth 12
```

Then poll the task until terminal status using the rule in `终态和轮询口径`.

Run after terminal status:

```powershell
$taskId = "<TASK_ID_FROM_CREATED_RESPONSE>"
redis-cli -n 15 EXISTS "task:$taskId"
redis-cli -n 15 EXISTS "task:$taskId:product"
redis-cli -n 15 EXISTS "task:$taskId:reviews"
Invoke-RestMethod "http://127.0.0.1:8011/review-crawler/tasks/$taskId" | ConvertTo-Json -Depth 16
Invoke-RestMethod "http://127.0.0.1:8011/review-crawler/tasks/$taskId/product" | ConvertTo-Json -Depth 16
Invoke-RestMethod "http://127.0.0.1:8011/review-crawler/tasks/$taskId/reviews" | ConvertTo-Json -Depth 16
```

Expected:

- `task:$taskId` must exist in Redis.
- `task:$taskId:product` must exist when product extraction reached product persistence; if product extraction failed, failure evidence must explain why.
- `task:$taskId:reviews` must exist when reviews were captured; if no reviews were captured, task detail must expose `no_product_reviews` or a real failure/partial reason.
- API detail/product/reviews must read back persisted data consistently with Redis keys, not only an in-memory transient response.
- For `product_only_boundary` samples, the Redis/product check is mandatory; reviews key existence is optional when the task explicitly skips or correctly reports no product reviews.

---

### Task 3: 真实主测试集更大范围验收

**Files:**

- Read: `D:\桌面\6.12\完整测试集.md`
- Read: `D:\桌面\6.12\爬虫\docs\testsets\active-testset-derived.md`
- Create: `D:\桌面\6.12\爬虫\docs\testsets\final-acceptance-run.md`
- Update: `D:\桌面\6.12\爬虫\docs\testsets\hard-site-rollout.md`

- [ ] **Step 1: 建立验收批次**

Create `final-acceptance-run.md` with these sections:

```markdown
# Final Acceptance Run

- Source main testset: `D:\桌面\6.12\完整测试集.md`
- Source derived testset: `D:\桌面\6.12\爬虫\docs\testsets\active-testset-derived.md`
- Rule: Do not edit the main testset. All results are recorded here.

## Batch Policy

- Batch A: 已知应有商品评论的代表样本，每个主要 domain 至少 1 条。
- Batch B: 边界样本，包括无商品评论、只有品牌/公司评价、rating-only、底部评论。主测试集备注为无商品评论/无商品评价/只有公司评价的 URL 必须标记为 `acceptance_mode=product_only_boundary`。
- Batch C: Phase 10.3 相关样本，包括 Loox/load-more、分页、iframe、弹窗、延迟加载。
- Batch D: 当前失败样本回归，来自 `hard-site-rollout.md`。

## Selected Batch Table

| batch | row_id | category | domain | url | acceptance_mode | source_note | selection_reason | expected_risk |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |

## Run Table

| batch | row_id | url | acceptance_mode | task_id | task_result_status | product_endpoint_readable | reviews_required | captured_count | declared_count | target_reached | available_exhausted | full_crawl_reached | stop_reason | partial_reason | raw_error_count | failure_bucket | next_action |
| --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: | --- | --- | --- | --- | --- | ---: | --- | --- |
```

Expected:

- 文件中没有直接复制整份主测试集。
- 所有待跑 URL 都来自 active derived testset 或主测试集。
- `Selected Batch Table` 必须先填好，再开始执行任务。

- [ ] **Step 2: 从派生测试集选取更大范围样本**

验收批次最低覆盖要求：

- 至少 30 条真实 URL。
- 至少 15 个不同 domain。
- 每个大类至少 2 条：升降桌、椅子、沙发、走步机、床、储物。
- 至少 5 条边界样本：无商品评论、只有品牌/公司评价、网站顶部标无评论但底部有评论、品牌评价与商品评价混合、rating-only。
- 至少 5 条继续抓取样本：分页、load more、iframe、弹窗、延迟加载。
- 主测试集备注为无商品评论/无商品评价/只有公司评价的 URL，选样时必须在 `acceptance_mode` 填 `product_only_boundary`，并保留原始 `source_note`。
- 未被备注为无商品评论的样本，默认 `acceptance_mode=product_and_reviews`，不能因为评论少而改成 product-only。
- 未备注样本是用户人工确认有评论的样本；选样表中 `selection_reason` 必须能看出它是评论链路验收样本，而不是无评论边界样本。

Expected:

- 如果 active derived testset 不足以满足分类，记录缺口和原因。
- 不允许临时编造 URL。
- 选样完成后，先检查 `Selected Batch Table` 是否已经能证明覆盖要求；不能执行后再倒填选择理由。

- [ ] **Step 3: 固定 failure_type 到 failure_bucket 映射**

Use this mapping when filling `failure_bucket`; if a new `primary_failure_type` appears, record it as `unknown_runtime_error` and add the exact raw value to `raw_error_summary`.

| backend/provider failure_type | failure_bucket |
| --- | --- |
| `PAGINATION_FAILED` | `pagination_failed` |
| `LOAD_MORE_FAILED` | `load_more_failed` |
| `INCOMPLETE_FULL_REVIEW_CRAWL` | `insufficient_full_crawl_evidence` |
| `DOCKER_PROVIDER_UNAVAILABLE` | `provider_unavailable` |
| `DOCKER_PROVIDER_CONFIG_ERROR` | `provider_unavailable` |
| `TIMEOUT_OR_NETWORK_ERROR` | `page_unreachable` |
| `PRODUCT_DATA_EXTRACTION_FAILED` | `product_mapping_failed` |
| `NO_PRODUCT_REVIEWS_AVAILABLE` | `no_product_reviews` |
| `REVIEW_SYSTEM_NOT_DETECTED` | `review_mapping_failed` |
| `SCROLL_TRIGGER_MISSING` | `review_mapping_failed` |
| `TASK_WORKER_FAILED` | `unknown_runtime_error` |
| empty with terminal success | `none` |

Expected:

- `failure_bucket` 不允许自由发挥。
- `partial_blocked` 和 `failed` 必须记录原始 `primary_failure_type` 或 raw error。

- [ ] **Step 4: 对每条 URL 创建真实抓取任务**

Run for each selected URL:

```powershell
$body = @{
  url = "<REAL_PRODUCT_DETAIL_URL>"
  crawl_target = "product_and_reviews"
  review_limit = 100
  include_diagnostics = $true
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8011/review-crawler/tasks" -ContentType "application/json" -Body $body | ConvertTo-Json -Depth 12
```

For `acceptance_mode=product_only_boundary`, use:

```powershell
$body = @{
  url = "<REAL_PRODUCT_DETAIL_URL>"
  crawl_target = "product_only"
  include_diagnostics = $true
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8011/review-crawler/tasks" -ContentType "application/json" -Body $body | ConvertTo-Json -Depth 12
```

Expected:

- 返回真实 `task_id`。
- 任务不能因为评论少于 100 条直接标记 failed。
- 若 provider 失败，必须返回真实错误或明确失败状态。
- `product_only_boundary` 任务不能因评论为 0 被判定失败；它必须以 product endpoint 和诊断证据作为验收核心。

- [ ] **Step 5: 轮询 task detail 到终态**

Run for each `task_id` until terminal status:

```powershell
$taskId = "<TASK_ID>"
$terminal = @("success_target_reached", "success_available_exhausted", "no_product_reviews", "partial_blocked", "failed")
$deadline = (Get-Date).AddSeconds(180)
$detail = $null
do {
  $detail = Invoke-RestMethod "http://127.0.0.1:8011/review-crawler/tasks/$taskId"
  $status = $detail.task_result_status
  if ($terminal -contains $status) { break }
  Start-Sleep -Seconds 5
} while ((Get-Date) -lt $deadline)
$detail | ConvertTo-Json -Depth 16
```

Expected:

- 包含 `task_result_status`。
- 包含 product snapshot 或明确 product failure。
- 包含 review completeness。
- 包含 strategy/evidence/raw errors/failure record 的可读诊断字段。
- 如果 180 秒仍未进入终态，写入 `task_timeout` 结果，不能跳过该 URL。

- [ ] **Step 6: 读取 product endpoint**

Run for each `task_id`:

```powershell
Invoke-RestMethod "http://127.0.0.1:8011/review-crawler/tasks/<TASK_ID>/product" | ConvertTo-Json -Depth 16
```

Expected:

- 商品字段至少能检查 `title`、`brand`、`price`、`currency`、`availability`、`rating`、`review_count`、`sku`、`variants`、`specs`、`description`、`breadcrumbs`。
- 缺失字段必须出现在 evidence 或 missing fields 中。
- 图片内详情缺失只能标记为缺失或 `product_detail_image_only`，不能伪造字段值。

- [ ] **Step 7: 读取 reviews endpoint**

Run for each `task_id`:

```powershell
Invoke-RestMethod "http://127.0.0.1:8011/review-crawler/tasks/<TASK_ID>/reviews" | ConvertTo-Json -Depth 16
```

Expected:

- 返回已持久化评论列表和分页 metadata。
- 每条评论尽量包含 `author`、`date`、`rating`、`title`、`content`、`is_rating_only`、`verified`、`source`。
- rating-only 评论允许 `content` 为空，但必须保留 rating/source/is_rating_only。
- 品牌/公司评价不能混入商品评论成功证据。
- For `product_only_boundary`, reviews endpoint 可为空、not requested 或 `no_product_reviews`；只要没有伪造评论成功，不作为失败门槛。

- [ ] **Step 8: 填写运行结果**

For each URL, append one row to `final-acceptance-run.md`.

Status mapping:

- `success_target_reached`: 达到请求条数或时间目标。
- `success_available_exhausted`: 未达到目标但有可审计证据证明可见商品评论已穷尽。
- `no_product_reviews`: 确认商品本身无商品评论。
- `partial_blocked`: 抓到部分商品评论，但无法证明穷尽。
- `failed`: 非商品页、provider 异常、页面无法访问、任务未进入有效抓取。

For non-annotated URLs:

- `captured_count=0` with `task_result_status=no_product_reviews` is not accepted as pass.
- Map it to `review_mapping_failed`, `anti_bot_blocked`, `pagination_failed`, `load_more_failed`, `iframe_blocked`, `page_unreachable`, or `unknown_runtime_error` according to evidence.
- If evidence is insufficient to classify, use `unknown_runtime_error` and set `next_action=manual_inspect_review_source`.

Failure bucket values:

- `none`
- `provider_unavailable`
- `page_unreachable`
- `non_product_page`
- `product_mapping_failed`
- `review_mapping_failed`
- `load_more_failed`
- `pagination_failed`
- `iframe_blocked`
- `popup_blocked`
- `anti_bot_blocked`
- `brand_reviews_only`
- `no_product_reviews`
- `product_only_boundary`
- `insufficient_full_crawl_evidence`
- `task_timeout`
- `unknown_runtime_error`

Expected:

- 每条真实失败都有 `failure_bucket` 和 `next_action`。
- 没有证据时不能填 `full_crawl_reached=true`。
- `product_only_boundary` 行的 `reviews_required=false`；这些行不能因为 `captured_count=0` 进入 hard-site，除非 product endpoint 不可读、商品字段缺少证据、或出现伪造评论成功。
- 未备注的 `product_and_reviews` 行如果 `captured_count=0`，必须进入 hard-site 或被明确标记为环境阻塞；不能作为 `no_product_reviews` 通过。

- [ ] **Step 9: 计算验收汇总**

In `final-acceptance-run.md`, add:

```markdown
## Summary

- Total URLs:
- success_target_reached:
- success_available_exhausted:
- no_product_reviews:
- partial_blocked:
- failed:
- Product snapshot readable:
- Reviews endpoint readable:
- Product-only boundary URLs:
- Product-only boundary product endpoint readable:
- Product-only boundary incorrectly failed due to zero reviews:
- Raw errors available for failed/partial tasks:
- Full-crawl claims with auditable evidence:
- Full-crawl claims without auditable evidence:
```

Acceptance:

- `Full-crawl claims without auditable evidence` 必须为 `0`。
- 所有 `failed` 和 `partial_blocked` 必须有 raw error、evidence 或明确 stop reason。

---

### Task 4: 前端联调和体验检查

**Files:**

- Read: `D:\桌面\6.12\爬虫\frontend\src\app\page.tsx`
- Read: `D:\桌面\6.12\爬虫\frontend\src\lib\api.ts`
- Read: `D:\桌面\6.12\爬虫\frontend\src\lib\contracts.ts`
- Update evidence in: `D:\桌面\6.12\爬虫\docs\testsets\final-acceptance-report.md`
- Create evidence under: `D:\桌面\6.12\爬虫\docs\testsets\frontend-evidence\`

- [ ] **Step 1: 打开前端**

Open:

```text
http://localhost:3011
```

Expected:

- 页面可加载。
- 没有明显 React runtime error。
- 任务创建输入可见。
- 保存至少 1 张页面截图到 `docs\testsets\frontend-evidence\`，文件名包含日期和 case 名。

- [ ] **Step 2: 用前端提交真实商品 URL**

Use at least 3 URLs from `final-acceptance-run.md`:

- 1 条成功样本。
- 1 条 `partial_blocked` 或继续抓取失败样本。
- 1 条边界样本，比如 `no_product_reviews` 或 `brand_reviews_only`。

Expected:

- 前端能创建任务。
- 前端能显示 task status。
- 前端能展示 product snapshot。
- 前端能展示 reviews。
- 前端能展示 completeness、stop reason、raw errors 或 failure record。
- 每个 case 都必须记录客观证据：截图路径、browser console error 数量、Network 中 task/product/reviews API 的 HTTP 状态码。

- [ ] **Step 3: 记录浏览器客观证据**

Manual evidence is acceptable, but it must be explicit. For each frontend case, record:

```markdown
| case | screenshot_path | console_error_count | task_api_status | product_api_status | reviews_api_status | notes |
| --- | --- | ---: | --- | --- | --- | --- |
```

Optional Playwright command pattern:

```powershell
npx playwright screenshot http://localhost:3011 docs\testsets\frontend-evidence\frontend-home.png
```

Expected:

- `console_error_count` should be `0` for a clean pass.
- Any 4xx/5xx Network response must be explained as frontend issue, backend issue, provider issue, or expected boundary behavior.
- Screenshot paths must point to files created during this验收 run.

- [ ] **Step 4: 验证 API 字段在前端不丢失**

For each frontend-run task, compare:

```powershell
Invoke-RestMethod "http://127.0.0.1:8011/review-crawler/tasks/<TASK_ID>" | ConvertTo-Json -Depth 16
Invoke-RestMethod "http://127.0.0.1:8011/review-crawler/tasks/<TASK_ID>/product" | ConvertTo-Json -Depth 16
Invoke-RestMethod "http://127.0.0.1:8011/review-crawler/tasks/<TASK_ID>/reviews" | ConvertTo-Json -Depth 16
```

Expected:

- 前端显示的状态与 API 一致。
- 前端没有把 `partial_blocked` 或 `failed` 显示成普通成功。
- 前端没有隐藏关键 stop reason。

- [ ] **Step 5: 记录前端验收结果**

Append to `final-acceptance-report.md`:

```markdown
## Frontend Integration

| case | url | task_id | api_status | frontend_status_visible | product_visible | reviews_visible | diagnostics_visible | screenshot_path | console_error_count | network_api_statuses | result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | --- | --- |
```

Acceptance:

- 至少 3 条前端联调记录。
- 任一失败必须明确是前端展示问题、API 问题、provider 问题还是环境问题。
- 没有截图、console error 数和 Network/API 状态记录时，frontend integration 不能判定为 `pass`。

---

### Task 5: 难站专项攻坚清单

**Files:**

- Read: `D:\桌面\6.12\爬虫\docs\testsets\final-acceptance-run.md`
- Update: `D:\桌面\6.12\爬虫\docs\testsets\hard-site-rollout.md`

- [ ] **Step 1: 从真实验收结果提取难站**

Hard-site inclusion rule:

- `task_result_status=partial_blocked`
- `task_result_status=failed`
- `failure_bucket` is not `none`
- `no_product_reviews` 但页面证据不充分
- `success_available_exhausted` 但 evidence 不足
- `acceptance_mode=product_only_boundary` 且 product endpoint 不可读、商品字段缺失没有 evidence、或任务伪造评论成功
- `acceptance_mode=product_and_reviews` 且主测试集无无评论备注，但 `captured_count=0`

Expected:

- 只从真实运行结果提取。
- 不把已明确无商品评论且证据充分的站点列为代码问题。
- 不把主测试集备注为无商品评论/无商品评价/只有公司评价的站点，仅因 `captured_count=0` 列为 hard site。
- 未备注样本 `captured_count=0` 必须列为 hard site 或环境阻塞，因为这些 URL 已由用户人工确认有商品评论。

- [ ] **Step 2: 更新 hard-site-rollout.md**

Append or update table:

```markdown
## Final Acceptance Hard Sites

| priority | row_id | domain | url | acceptance_mode | latest_task_id | failure_bucket | observed_status | evidence | raw_error_summary | proposed_fix | regression_command | status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
```

Priority rules:

- `P0`: 阻断核心后端目标，且同 domain 多条失败。
- `P1`: 单站关键失败，修复后可显著减少失败集合。
- `P2`: 边界或低频失败，有清晰失败证据。
- `Excluded`: 页面本身无商品评论、非商品评论或主测试集注释已说明不应抓评论；但商品详情链路仍必须通过。

Acceptance:

- 每个 `partial_blocked` 和 `failed` 都进入该清单或被明确标记为 `Excluded`。
- 每个 `P0/P1/P2` 都有 `proposed_fix` 和 `regression_command`。

- [ ] **Step 3: 定义回归命令**

For each hard site, set regression command pattern:

```powershell
$body = @{
  url = "<HARD_SITE_URL>"
  review_limit = 100
  include_diagnostics = $true
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8011/review-crawler/tasks" -ContentType "application/json" -Body $body | ConvertTo-Json -Depth 12
```

Expected:

- 攻坚清单能直接用于下一轮修复。
- 不要求本计划内必须全部修完难站；本计划要求难站被真实分类、可复现、可回归。

---

### Task 6: 部署、运行文档和环境配置验收

**Files:**

- Read: `D:\桌面\6.12\爬虫\README.md`
- Read: `D:\桌面\6.12\爬虫\scraper_runtime\docker-compose.yml`
- Read: `D:\桌面\6.12\爬虫\docs\testsets\phase9-real-url-smoke-check.md`
- Update: `D:\桌面\6.12\爬虫\docs\testsets\final-acceptance-report.md`

- [ ] **Step 1: 核对必需环境变量**

Verify README documents:

- `REVIEW_CRAWLER_PROVIDER_MODE`
- `REVIEW_CRAWLER_DOCKER_API_BASE`
- `REVIEW_CRAWLER_SCRAPER_COMPOSE_FILE`
- `REVIEW_CRAWLER_SCRAPER_WORKING_DIR`
- `REVIEW_CRAWLER_ACTIVE_TESTSET_PATH`
- `REVIEW_CRAWLER_TIMEOUT_SECONDS`
- `REVIEW_CRAWLER_INCLUDE_DIAGNOSTICS`
- `REVIEW_CRAWLER_AUTO_START_DOCKER_API`
- `LOG_LEVEL`

Expected:

- 每个变量有明确用途。
- 缺失变量不会制造假数据或假成功。

- [ ] **Step 2: 核对启动命令**

Required commands:

```powershell
python -m scraper_runtime.server
python backend\server.py
npm --workspace frontend run dev
```

Expected:

- README 或验收报告中有完整启动顺序。
- 端口记录为 provider `8765`、backend `8011`、frontend `3011`。

- [ ] **Step 3: 核对 active testset endpoint**

Run:

```powershell
Invoke-RestMethod "http://127.0.0.1:8011/review-crawler/testsets/active" | ConvertTo-Json -Depth 12
```

Expected:

- 返回 active derived testset 信息。
- 如果配置缺失，返回明确 `configuration_error`，不能返回伪造空列表。

- [ ] **Step 4: 核对 provider 不可用时的真实失败**

Temporarily stop provider runtime, then run one task:

```powershell
$body = @{
  url = "https://desktronic.de/products/hohenverstellbarer-schreibtisch"
  review_limit = 10
  include_diagnostics = $true
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8011/review-crawler/tasks" -ContentType "application/json" -Body $body | ConvertTo-Json -Depth 12
```

Expected:

- 任务失败原因指向 provider unavailable 或连接失败。
- 不回退到 fake provider。
- 不伪造 product/reviews。

- [ ] **Step 5: 重启 provider 并确认恢复**

Run:

```powershell
python -m scraper_runtime.server
```

Then rerun one real URL from `final-acceptance-run.md`.

Expected:

- provider 恢复后 backend 能重新提交真实任务。
- 若同一 URL 仍失败，失败原因来自真实页面/provider 行为，而不是环境未恢复。

---

### Task 7: 最终验收报告

**Files:**

- Read: `D:\桌面\6.12\爬虫\docs\testsets\final-acceptance-run.md`
- Read: `D:\桌面\6.12\爬虫\docs\testsets\hard-site-rollout.md`
- Create: `D:\桌面\6.12\爬虫\docs\testsets\final-acceptance-report.md`

- [ ] **Step 1: 写最终报告头部**

Create `final-acceptance-report.md`:

```markdown
# Final Acceptance Report

## Goal

Validate that the crawler backend meets the backend goal from `D:\桌面\6.12\backend-development-plan.md`: accept product-detail URLs, call the real crawler provider, extract product data and product-level full reviews, persist structured results, and expose enough diagnostics to the frontend.

## Scope

- Main development plan completed through Task 10.3.
- Validation uses real URLs from the main or derived testset.
- Main testset remains read-only.
- No mock/fake/fallback success evidence is accepted.
- Main-testset notes such as no product reviews or company/brand reviews only are treated as `product_only_boundary` acceptance cases.
```

- [ ] **Step 2: 填写验收结果摘要**

Add:

```markdown
## Result Summary

| item | result | evidence |
| --- | --- | --- |
| Unit and contract tests |  |  |
| Backend health |  |  |
| Provider runtime |  |  |
| Real URL run count |  |  |
| Product endpoint readable |  |  |
| Reviews endpoint readable |  |  |
| Product-only boundary handling |  |  |
| Completeness evidence valid |  |  |
| Frontend integration |  |  |
| Environment docs |  |  |
| Hard-site list updated |  |  |
```

Result values:

- `pass`
- `pass_with_known_hard_sites`
- `blocked`
- `fail`

- [ ] **Step 3: 验证主测试集未被修改**

Run:

```powershell
Get-FileHash "D:\桌面\6.12\完整测试集.md" -Algorithm SHA256
```

Expected:

- 该 hash 必须等于 Task 1 Step 2 记录的验收前 hash。
- 如果 hash 不一致，最终结论只能是 `fail`，除非用户明确说明该文件变更是人工预期变更。
- 如果目录是 git 仓库，也运行：

```powershell
git status -- "D:\桌面\6.12\完整测试集.md"
```

Expected:

- 主测试集没有未提交修改。

- [ ] **Step 4: 填写结项判定**

Use this exact decision rule:

```markdown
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

Decision:

Rationale:
```

Acceptance:

- 不能只写“完成”。
- 必须引用真实运行数量、成功数量、失败数量、hard-site 数量。

- [ ] **Step 5: 写用户可验收清单**

Add:

```markdown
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
```

---

## 总验收门禁

项目后端目标可判定完成，必须同时满足：

- 主测试集未被修改。
- 后端测试和前端类型/构建检查通过，或失败有明确非目标阻塞说明。
- 真实 provider、backend、frontend 能启动。
- 至少 30 条真实 URL 被执行并记录。
- product endpoint 对真实任务可读。
- reviews endpoint 对 `reviews_required=true` 的真实任务可读。
- 主测试集备注为无商品评论/无商品评价/只有公司评价的 URL，按 `product_only_boundary` 验收，商品详情可读即满足该类样本核心目标；不能因 0 评论判失败。
- 未备注为无商品评论/无商品评价/只有公司评价的 URL，默认有商品评论；如果抓取结果为 0 评论，必须进入 hard-site 或环境阻塞，不能作为 `no_product_reviews` 通过。
- `success_available_exhausted` 和 `full_crawl_reached=true` 必须有可审计证据。
- `partial_blocked` 和 `failed` 必须有 stop reason、raw error 或 evidence。
- 前端能展示成功、部分阻塞、失败和边界样本，不把失败显示成普通成功。
- 难站清单已更新，失败集合可继续攻坚。
- 最终报告给出 `pass`、`pass_with_known_hard_sites`、`blocked` 或 `fail` 的明确结论。

## 执行顺序

1. Task 1：环境和静态基线验收。
2. Task 2：启动真实运行环境。
3. Task 3：真实主测试集更大范围验收。
4. Task 4：前端联调和体验检查。
5. Task 5：难站专项攻坚清单。
6. Task 6：部署、运行文档和环境配置验收。
7. Task 7：最终验收报告。

执行时每完成一个 Task，都先更新对应产物，再进入下一个 Task。
