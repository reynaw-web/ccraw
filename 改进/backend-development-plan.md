# 后端开发计划

## 概览

本文档把后端开发拆成可执行的阶段和任务，用于支撑 DE 市场竞品商品详情页的商品数据抓取、商品级全量评论抓取，以及开发阶段前端可视化调试。

后端目标是：接收商品详情页 URL，调用真实爬虫 provider，按“恰好复杂”的策略提取商品数据和全量评论，持久化结构化结果，并向前端暴露足够的过程诊断信息。

## 轻量执行路线

本项目不是通用爬虫中台，第一目标是围绕固定商品详情页测试集，形成“商品详情 + 商品评论 + 完整度说明”的真实闭环。

实际实施按 5 个轻量阶段推进：

1. **约束、旧代码审计与测试集派生**：锁定 no Mock/no fallback、主测试集只读、派生运行清单、无商品评论/品牌评论边界清单，并先审计现有实现中与本计划冲突的旧代码路径。
2. **最小 API 契约**：定义商品详情、评论列表、评论完整度、原始错误的最小请求和响应字段。
3. **真实 provider + 最小存储**：真实抓取商品详情和评论，写入 task、product snapshot、review 三类数据。
4. **阶段性测试分桶**：用主测试集派生清单按子集逐轮执行，先跑代表样本，不默认全量；按成功、边界、点击、滚动、load more、弹窗、接口参数、反爬、商品字段缺失等分桶。
5. **难站逐个攻破**：不先写重型策略平台，先按失败桶和当前子集逐站补 adapter，让失败集合持续减少，再逐步扩到剩余样本。

第一轮最小闭环必须同时包含商品详情和评论：

- 商品详情字段：title、brand、price、currency、availability、rating、review_count、sku、variants、specs、description、breadcrumbs。
- 评论字段：author、date、rating、title、content、is_rating_only、verified、source。
- 完整度字段：target_reached、available_exhausted、captured_count、declared_count、stop_reason、partial_reason。
- 不抓商品图片，不下载评论图片，不存储图片二进制。
- 如果商品详情关键字段只出现在图片中，第一轮只标记 `product_detail_image_only=true` 和缺失字段；OCR 作为后续专项，不进入第一轮闭环。

下方 Phase 0 到 Phase 10 是详细任务清单；执行优先级以本节轻量路线和 Phase 10 第一轮最小交付为准。

## 实施节奏与确认机制

实现必须严格按 phase 推进，不跨 phase 提前铺开大面积改动。

### 推进原则

- 先完成当前 phase 的最小闭环，再进入下一个 phase。
- 每完成一个 phase，或完成该 phase 的关键 checkpoint 后，必须先向用户汇报结果并等待确认，再继续后续 phase。
- 如果当前 phase 仍有关键口径未闭环、关键接口未稳定、关键状态机未收口，不进入下一 phase。
- 如遇阻塞，优先收敛问题、暴露真实卡点和可选路径，而不是横向扩写无关实现。

### 确认机制

- 以下节点完成后必须请求用户确认：
  - Phase 1：任务契约和状态机定稿后
  - Phase 3：存储模型和读取方式打通后
  - Phase 6：核心 API 可联调后
  - Phase 10.1：第一轮最小交付完成后

- 用户确认前，可以做当前 phase 内必要修正，但不默认进入下一阶段的大范围实现。

## 实施协作方式

为兼顾质量和效率，实施阶段采用“主智能体总控 + 子智能体并行”的协作方式，但只在边界清晰时启用。

### 协作原则

- 主智能体负责：
  - 总体方案和阶段顺序
  - 状态机、完整度口径、商品评论判定口径
  - 跨模块契约收口
  - 最终验收和回归判断

- 子智能体只在以下场景启用：
  - Redis 存储模型和读写辅助方法
  - Provider 请求/响应契约映射
  - API endpoint 增量实现
  - 映射测试、存储测试、集成检查等边界清晰任务

- 不满足以下条件时，不启用子智能体：
  - 多个任务会频繁修改同一文件
  - 任务依赖前一任务结果才能继续
  - 状态机、完整度、失败分类仍未定稿

### 并行边界

- 允许并行：
  - storage 契约实现
  - provider 映射实现
  - API 读取接口实现
  - 独立测试编写

- 不建议并行：
  - task result status 状态机定义
  - review completeness 口径定义
  - 商品评论 vs 品牌评论判定口径
  - 跨 phase 收口改名

### 收口要求

- 所有子智能体产出必须由主智能体统一 review、统一命名、统一状态机口径后才能合并。
- 如子智能体实现与已决策事项冲突，以已决策事项和主智能体最终收口为准。

## 测试推进原则

本项目默认采用“子集优先、逐批闭环、逐轮扩展”的测试推进方式，不以全量测试作为每一阶段的默认动作。

### 核心原则

- 非必要不做全量测试。
- 默认只对当前 phase 相关的代表样本、对照样本和边界样本做验证，不默认执行主测试集全量回归。
- 每一轮只选择当前目标最相关的一小批样本执行。
- 先让代表性样本形成闭环，再扩到同类型站点和剩余样本。
- 每一轮结束后都要更新失败分桶、边界样本和下一轮攻坚清单。
- 测试目标不是一次性跑完全部测试集，而是持续减少“硬骨头”样本数量，直到全部闭环。

### 样本选择策略

每轮优先选择以下样本：

1. 当前 phase 所覆盖能力最相关的代表样本
2. 同一失败类型下的 2 到 5 个样本
3. 一个已知成功对照样本，用于防止回归
4. 一个边界样本，用于验证无评论、品牌评论、rating-only 等特殊口径

### 扩展条件

只有在以下条件满足时，才从当前子集扩到下一批样本：

- 当前代表样本已稳定通过
- 当前失败类型已能被正确分类
- 新增字段和状态机输出稳定
- 没有引入明显回归
- 相关 evidence 和 raw error 足以支持排查

### 全量测试触发条件

只有在以下场景才执行更大范围或接近全量的测试：

- 某一类核心能力已经稳定闭环，需要验证泛化
- 需要更新整体成功率、失败分桶和攻坚优先级
- 第一轮或某个里程碑交付前，需要做阶段性盘点
- 用户明确要求执行更大范围测试

### 交付口径

- 每轮交付以“当前子集是否闭环”为准，不以“是否已跑完整个测试集”为准。
- 如果当前子集闭环，但剩余站点仍有失败样本，进入下一轮派生攻坚清单，而不是阻塞当前阶段收口。

## 验证原则

验证必须服务于问题收敛和验收判断，不做无意义的循环验证，不为了“多跑几次”而重复执行同一类检查。

### 基本要求

- 每一次验证都必须对应一个明确目的：
  - 验证当前 bug 是否被修复
  - 验证当前 phase 的验收条件是否成立
  - 验证新增实现是否引入回归
  - 验证失败是否被正确分类并保留证据

- 不允许以下空转行为：
  - 在没有新增修改的情况下重复执行同一验证，只是为了“再确认一次”
  - 在已知失败原因未改变时重复跑同一条重型流程
  - 在当前 phase 口径未定时，提前进行大范围回归
  - 用重复验证替代问题定位和修复

### 验证收口要求

- 验证失败后，下一步应优先进入：
  - 原因定位
  - failure type 修正
  - 映射逻辑修正
  - provider / storage / API 真实问题修复

- 只有当问题已发生实际变更后，才重新执行相关验证。
- 所有重型验证都应说明“本次验证是为了解决什么问题”，而不是机械重复执行。

## 开源参考与对标原则

实现过程中允许参考同类型或相似的开源项目，以提高实现效率和方案质量；同时可参考 GitHub 上的 `mirrorkit` 项目作为参考对象之一（建议补充明确仓库 URL，避免后续引用歧义）。

### 参考原则

- 参考的目的是借鉴成熟思路、接口组织、证据保留方式、存储结构和调试链路，不是直接照搬实现。
- 任何开源项目的设计都不能覆盖本项目已决策事项、状态机口径、测试推进原则和 no Mock/no fallback 约束。
- 对外部项目的借鉴必须经过本项目上下文适配，不能把其与本项目无关的复杂度整体引入。

### 使用方式

- 优先参考以下内容：
  - 商品和评论抓取任务如何组织节点
  - 评论完整度与失败证据如何表达
  - 轻量存储与任务读取接口如何拆分
  - 调试信息、事件流、原始错误如何暴露

- 如采用外部项目中的设计或结构，应记录：
  - 参考来源
  - 借鉴点
  - 为什么适合当前项目
  - 做了哪些本地化裁剪

### 约束

- 不因参考开源项目而提前引入当前 phase 不需要的重型能力。
- 不因参考开源项目而偏离“先小批样本闭环、逐轮减少硬骨头样本”的推进方式。

## 硬性开发约束

- 不新增 Mock 数据、Mock provider、Mock API、桩代码、模拟成功返回。
- 不新增开发阶段降级、兜底、容错掩盖逻辑。
- 原生逻辑失败时，必须暴露真实错误并保留原始错误上下文。
- 输入 URL 固定为商品详情页。本阶段不做商品发现、分类页抓取、搜索页抓取。
- 除非用户明确要求使用 Mock，否则本项目任何开发代码都不得编写 Mock 相关内容；违反即判定无效。
- 开发和调试阶段不得新增降级策略代码；功能失败必须暴露原生异常、原始错误或明确失败状态。
- 输出代码前必须自查：新增代码中不能出现 Mock 代码，也不能出现开发阶段降级、兜底或伪成功逻辑。

### 旧代码收敛原则

- 本计划约束不仅适用于新增代码，也适用于仍在运行路径、默认配置、测试路径、文档口径或交付产物中的历史代码。
- 对不符合当前 phase 决策的旧代码，必须在当前 phase 收口前完成三选一：删除、迁移到当前架构、或隔离到明确的 legacy artifact 并保证运行路径不可达。
- 不允许因为“这是老代码”而保留 fake/mock/simulate provider、开发阶段 fallback 伪成功、关系型本地 `.db` 持久化、旧状态机、旧 request 兼容分支或内存伪持久化读路径。
- 如必须临时保留历史兼容逻辑，必须同时满足：
  - 不在默认运行路径中启用。
  - 不影响当前 phase 的验收口径。
  - 有测试证明当前运行路径不依赖该旧逻辑。
  - 在 plan 或 README 中标注保留原因、退出条件和清理 phase。
- 每个 phase 收口前必须执行旧代码审计，至少覆盖：
  - `rg -n "mock|fake|simulate|stub|fallback" backend frontend/src docs`
  - `rg -n "sqlite|Sqlite|sqlite3|review_crawler_debug\\.db|crawler_task|CREATE TABLE" backend`
  - `rg -n "legacy|compat|deprecated|TODO|NotImplemented|pass #|in-memory|cache" backend`
- 审计命中项必须逐项判断：测试辅助可以保留；运行时代码如与当前 plan 冲突，必须改到符合 plan 后才能关闭 checkpoint。
- 每个 phase 开始前必须审查现有代码是否存在与当前 phase 决策冲突的旧实现；发现后必须明确处置为“删除、迁移、隔离不可达、或记录为待迁移阻塞项”，不能默认沿用。
- 当计划已明确采用新架构时，旧架构代码不得继续作为新链路默认实现。例如 Phase 3 已决策 Redis 存储后，SQLite、SQL 表结构、本地 `.db` 文件和相关 repository 只能作为迁移前遗留项被删除或隔离，不得继续承载任务读写。
- 兼容旧 payload 或旧前端字段只允许发生在契约边界；兼容层不得把旧 storage、旧 provider、旧状态机或旧成功口径重新带回核心执行链路。

## 测试集和验收口径约定

- `/Users/ui/Desktop/6.12/完整测试集.md` 是只读主测试集，后续任何阶段都不得直接修改。
- 后续阶段、难度分层、专项攻坚、执行批次和状态汇总必须落成派生文件，派生文件中的测试 URL 必须来自主测试集。
- 主测试集中的 URL 不因阶段拆分而改变；只允许在派生文件中增加分组、状态、失败原因、攻坚优先级和运行记录。
- 主测试集里用户用冒号说明“网站本身无商品评论”“只有公司评价/品牌评价”等样本，应集中整理到派生说明文件，运行时作为边界样本或排除样本处理。
- 测试集内未标注无商品评论的样本，默认人工确认至少有 1 条商品评论；爬虫不能因为少于 3 条评论就判定抓取失败。
- 成功口径不是“达到用户请求条数才成功”，而是“真实识别并返回当前商品评论，且如实说明是否达到用户条数或时间目标”。
- 如果实际评论少于页面声明数量或少于用户目标，仍要返回已找到评论，并在完整度中说明停止原因、已抓数量、目标数量和证据。
- rating-only 买家评价属于有效商品评论类型；允许 `content` 为空，但必须保留 rating、author、date、source 和 `is_rating_only=true`。

## 验收口径与状态机

抓取结果必须拆成两个概念：

1. **抓取任务是否正常完成**
2. **用户目标是否达到**

系统不能只返回成功/失败，必须使用可解释状态机：

- `success_target_reached`：达到用户条数目标，或达到用户时间范围目标。
- `success_available_exhausted`：未达到用户目标，但已确认当前商品可见/可访问评论已经抓完。
- `no_product_reviews`：确认商品本身无商品评论。
- `partial_blocked`：抓到部分商品评论，但因为点击、滚动、分页、接口参数、反爬、超时或页面异常，无法证明已穷尽。
- `failed`：URL 非商品页、provider 异常、页面无法访问、任务未进入有效抓取。

核心口径：

- 成功不是达到用户目标才算成功，而是爬虫真实识别商品评论并返回已能获取的评论，同时结构化说明 `target_reached`、`available_exhausted`、`captured_count`、`target_count/time_range`、`stop_reason` 和证据。
- 未达到目标但已穷尽可见评论，仍为成功完成。
- 未能证明穷尽，则为 `partial_blocked`，但必须展示已抓结果。
- 不能因为“用户要 100 条、只抓到 8 条”就直接判定失败；只有真正未完成抓取流程或未进入有效商品评论抓取时才是 `failed`。

## 时间范围语义

- `review_since` 和 `review_until` 默认按包含边界处理，即 `since <= review_date <= until`。
- provider 必须记录时间解析结果：原始日期文本、标准化日期、时区/语言推断方式。
- 对无年份、相对时间、多语言日期格式，必须做标准化尝试；无法可靠解析时，标记 `date_parse_uncertain=true`。
- 如果评论排序并非明确按时间倒序，不能因为遇到一条早于边界的评论就直接停止；只能继续抓取，或在完整度中标记时间范围穷尽不确定。

## 软边界与停止条件

- “所有评论”不设置业务上的硬成功门槛，但工程上必须设置软边界。
- 软边界至少包括：最大运行时间、最大翻页尝试次数、最大滚动尝试次数、最大 load-more 尝试次数、连续无新增评论轮数。
- 软边界不作为成功标准，只能作为 `stop_reason`、`stop_reason_detail` 和诊断证据。
- 命中软边界后，如果已有评论结果但未能证明穷尽，状态应为 `partial_blocked`，而不是伪装成成功或失败。

## 商品评论规则

- 只采集商品级评论，不采集品牌评价、公司评价、店铺评价、全站评价。
- 对商品评论判定必须保留证据：product id、sku、当前 product URL、widget 参数、接口参数、评论容器/评论来源。
- 无法完全排除品牌评价时，必须标记 `brand_review_risk=true`，并在 evidence 中说明原因。

## Phase 0：收紧后端边界

### Task 0.1：梳理运行模式，禁止新增 fake 路径

**说明：** 明确后端运行契约，后续新代码默认只走真实 provider，除非用户明确要求使用 Mock。

**To do：**

- [ ] 找出现有 fake/mock/simulate 代码路径。
- [ ] 在文档中标注这些路径是历史开发遗留。
- [ ] 确保新任务链路不调用 fake/mock provider。
- [ ] 确保未来 provider 默认走真实 Docker 或外部 provider。
- [ ] 对旧 fake/mock/simulate/stub/fallback 路径做运行可达性审计；只要仍可被默认运行链路调用，就必须删除或迁移。
- [ ] 对旧测试、旧文档、旧配置中的 mock/fake 口径做分流：测试辅助可以保留，运行时入口和交付说明不得保留伪成功语义。

**验收标准：**

- [ ] 新增后端代码没有新的 fake provider 分支。
- [ ] 新增后端代码没有模拟成功的商品或评论数据。
- [ ] 运行时代码没有可达 fake/mock/simulate provider 分支。
- [ ] 历史 fake/mock/simulate/stub/fallback 命中项均有审计结论。
- [ ] README 或需求文档明确：真实 provider 失败必须暴露真实错误。

**验证方式：**

- [ ] 执行 `rg -n "mock|fake|simulate|stub" backend frontend/src docs`。
- [ ] 人工审查每个命中项，确认新任务链路不依赖它们。

**依赖：** 无。

**可能涉及文件：**

- `README.md`
- `docs/requirements.md`
- `backend/provider.py`

**范围估计：** 小。

### Task 0.2：明确商品详情页输入边界

**说明：** 后端不设计商品发现链路，任务从商品详情页开始。

**To do：**

- [ ] 把提交 URL 视为商品详情页输入。
- [ ] 只保留轻量 URL 格式校验。
- [ ] 不增加首页、分类页、搜索页商品发现逻辑。
- [ ] 如果后续发现 URL 不像商品页，只作为诊断失败记录。

**验收标准：**

- [ ] 创建任务时不尝试发现商品 URL。
- [ ] `NOT_PRODUCT_PAGE` 只作为诊断失败类型，不触发商品发现。
- [ ] 文档明确商品发现不在当前阶段范围内。

**验证方式：**

- [ ] 执行后端语法检查。
- [ ] 人工审查任务创建流程。

**依赖：** 无。

**可能涉及文件：**

- `backend/server.py`
- `backend/task_contract.py`
- `docs/requirements.md`

**范围估计：** 小。

### Task 0.3：增加严格任务输入校验

**说明：** 校验新任务参数，不把非法值静默改成默认值。

**To do：**

- [ ] 定义 `crawl_target` 合法值。
- [ ] 定义 `strategy_level` 合法值。
- [ ] 定义 `review_mode` 合法值。
- [ ] 仅在限量模式下校验 `review_limit`。
- [ ] 非法参数返回明确 4xx 错误。

**验收标准：**

- [ ] 非法任务参数返回清晰错误。
- [ ] 后端不把未知值静默替换为默认值。
- [ ] 新契约完全接入前，合法旧 payload 仍可按当前链路运行。

**验证方式：**

- [ ] 发送非法 enum 请求，确认返回明确错误。
- [ ] 发送合法 enum 请求，确认能创建任务。

**依赖：** 无。

**可能涉及文件：**

- `backend/server.py`
- `backend/task_contract.py`

**范围估计：** 中。

### Task 0.4：建立只读测试集派生清单

**说明：** 主测试集文件保持只读，后续阶段运行、难站分层、无商品评论说明和专项攻坚都写入派生文件。

**To do：**

- [ ] 读取 `/Users/ui/Desktop/6.12/完整测试集.md`，不修改原文件。
- [ ] 创建派生测试集索引，记录每个站点、分类、品牌、URL 和用户备注。
- [ ] 将用户备注中“网站本身无商品评价”“只有公司评价/品牌评价”等边界样本集中列出。
- [ ] 创建阶段运行清单，URL 必须逐字来自主测试集。
- [ ] 创建难站攻坚清单，记录失败类型、证据、下一步策略和回归状态。

**验收标准：**

- [ ] 主测试集 md 没有任何 diff。
- [ ] 派生文件能追溯到主测试集中的原始 URL。
- [ ] 后续测试不新增临时 URL 替代主测试集 URL。
- [ ] 无商品评论/品牌评论边界样本有集中清单。

**验证方式：**

- [ ] 执行文件 diff，确认 `/Users/ui/Desktop/6.12/完整测试集.md` 未变化。
- [ ] 抽查派生文件中的 URL 均来自主测试集。

**依赖：** 无。

**可能涉及文件：**

- `docs/testsets/active-testset-derived.md`
- `docs/testsets/no-product-review-boundaries.md`
- `docs/testsets/hard-site-rollout.md`

**范围估计：** 小。

### Task 0.5：审计并处置与计划冲突的旧代码

**说明：** 在进入后续 phase 前，先把现有代码里与本计划冲突的历史实现列出来，避免新计划写对了但旧路径继续被运行时使用。

**To do：**

- [ ] 扫描旧 storage、旧 provider、旧状态机、旧节点名、旧成功口径、旧 API endpoint、硬编码本机路径和历史临时文件。
- [ ] 对每个命中项标记处置方式：`remove`、`migrate`、`isolate_unreachable`、`keep_compat_boundary_only`、`blocked_needs_user_decision`。
- [ ] 对已被新架构替代的实现，删除或迁移到新实现；无法立即删除的必须让新链路不可达，并在文档中说明原因。
- [ ] 特别审查 SQLite、SQL 表结构、本地 `.db` 文件、`Sqlite*Repository` 等关系型存储遗留路径；如果当前阶段已决策 Redis，则这些路径不得继续作为默认 task/product/review/event 存储。
- [ ] 特别审查旧低评论失败阈值、固定评论 preview 上限、旧 `review_extraction` / `analysis_ready_check` 节点名和旧模糊 `success/failed` 状态是否仍在新任务链路中可达。
- [ ] 在每个 phase checkpoint 前更新旧代码处置清单，未处置的冲突项必须阻塞进入下一 phase。

**验收标准：**

- [ ] 有一份明确的旧代码处置清单，列出命中位置、风险、处置方式和当前状态。
- [ ] 新任务链路不再调用与当前计划冲突的旧实现。
- [ ] 已决策替换的旧实现不能只“旁路保留”而没有不可达证明。
- [ ] 如果旧字段为了前端兼容暂时保留，必须证明它只是响应映射，不参与核心判断、存储或 provider 调用。
- [ ] Redis 决策生效后，SQLite/SQL `.db` 路径不得再出现在默认运行时 task 存储链路中。

**验证方式：**

- [ ] 执行 `rg -n "sqlite|sqlite3|Sqlite|SQL|CREATE TABLE|INSERT INTO|SELECT |UPDATE |DELETE FROM|\\.db|mock|fake|simulate|stub|fallback|review_extraction|analysis_ready_check" backend frontend/src docs README.md`。
- [ ] 人工审查每个命中项，确认属于测试断言、文档说明、已删除遗留，或不可达兼容层。
- [ ] 创建真实任务后查看 task detail，确认节点名、状态机、存储来源和错误暴露均来自新链路。

**依赖：** 无。

**可能涉及文件：**

- `backend/server.py`
- `backend/provider.py`
- `backend/storage.py`
- `backend/task_contract.py`
- `backend/tests/`
- `README.md`

**范围估计：** 中。

## Phase 1：扩展任务契约

### Task 1.1：新增抓取请求契约

**说明：** 为商品数据和评论抓取增加一等请求字段。

**To do：**

- [ ] 增加 `crawl_target`：`product_only`、`reviews_only`、`product_and_reviews`。
- [ ] 增加 `strategy_level`：`auto`、`L0`、`L1`、`L2`、`L3`、`L4`、`L5`。
- [ ] 增加 `review_mode`：`all`、`count`、`time`。
- [ ] 增加 `review_limit`。
- [ ] 增加 `review_since` 和 `review_until`，用于时间范围抓取。
- [ ] 增加 `target_acceptance`，表达“达到目标”和“未达到但已穷尽可见评论”的判定口径。
- [ ] 明确 `review_since` 和 `review_until` 为包含边界。
- [ ] 保留 `debug_level` 透传。
- [ ] 增加标准化 request 对象构造逻辑。

**验收标准：**

- [ ] 创建任务时保存标准化请求字段。
- [ ] provider 能收到标准化请求字段。
- [ ] 非法 enum 值被明确拒绝。

**验证方式：**

- [ ] 使用 `product_and_reviews`、`auto`、`count` 创建任务。
- [ ] 使用 `product_and_reviews`、`auto`、`time` 创建任务。
- [ ] 使用非法 `strategy_level` 创建任务，确认返回 4xx。

**依赖：** Task 0.3。

**可能涉及文件：**

- `backend/server.py`
- `backend/task_contract.py`
- `backend/provider.py`

**范围估计：** 中。

### Task 1.2：从评论单链路节点扩展为商品 + 评论节点

**说明：** 扩展任务节点，让执行过程覆盖商品数据抽取和全量评论继续抓取。

**To do：**

- [ ] 增加 `product_data_extraction` 节点。
- [ ] 增加 `review_activation` 节点。
- [ ] 增加 `review_continuation` 节点。
- [ ] 将最终校验改名或映射为 `completeness_check`。
- [ ] 保持每个节点能生成事件。
- [ ] 确保现有前端遇到新节点名仍能以文本形式展示。

**验收标准：**

- [ ] 新任务包含商品数据和评论继续抓取节点。
- [ ] 节点事件按执行顺序生成。
- [ ] 失败节点写入 `primary_failed_node_id`。

**验证方式：**

- [ ] 创建任务并查看 `/review-crawler/tasks/:task_id`。
- [ ] 查看 `/review-crawler/tasks/:task_id/events`。

**依赖：** Task 1.1。

**可能涉及文件：**

- `backend/task_contract.py`
- `backend/storage.py`

**范围估计：** 中。

### Task 1.3：新增商品结果契约

**说明：** 在任务结果中加入标准化商品数据和商品抽取证据。

**To do：**

- [ ] 定义 `product` 对象。
- [ ] 定义 `product_evidence` 对象。
- [ ] 定义缺失字段诊断。
- [ ] 任务详情返回商品结果。
- [ ] 商品抽取节点返回摘要信息。

**验收标准：**

- [ ] 任务响应包含 `product`。
- [ ] 任务响应包含 `product_evidence`。
- [ ] 商品抽取失败映射到 `PRODUCT_DATA_EXTRACTION_FAILED`。

**验证方式：**

- [ ] 查看任务 JSON 中的商品字段。
- [ ] 执行后端语法检查。

**依赖：** Task 1.2。

**可能涉及文件：**

- `backend/task_contract.py`
- `backend/storage.py`

**范围估计：** 中。

### Task 1.4：新增全量评论完整度契约

**说明：** 表达评论是否已经被证明“全量抓完”。

**To do：**

- [ ] 增加页面声明评论数。
- [ ] 增加抓取评论数。
- [ ] 增加去重后评论数。
- [ ] 增加分页、cursor、load-more、scroll 深度字段。
- [ ] 增加 `full_crawl_reached`。
- [ ] 增加 `full_crawl_evidence`。
- [ ] 增加 `target_reached`，仅表示是否满足用户输入的条数或时间目标。
- [ ] 增加 `available_exhausted`，表示站点当前可见或接口可取评论是否已经穷尽。
- [ ] 增加 `partial_reason`，用于解释未满足目标但已返回现有评论的原因。
- [ ] 增加明确停止原因。
- [ ] 增加 `task_result_status`，用于输出状态机结果。
- [ ] 增加 `stop_reason_detail`，用于记录命中软边界、反爬、点击失败、滚动失败、超时等细节。
- [ ] 增加时间范围不确定性字段，如 `date_parse_uncertain`、`time_range_exhaustion_uncertain`。

**验收标准：**

- [ ] 任务响应包含 `review_completeness`。
- [ ] 未完成全量抓取时不能伪装成成功完成。
- [ ] 抓到 1 条以上真实商品评论时，不能仅因为数量低于 3 条而判定为抓取失败。
- [ ] 未达到用户目标但已穷尽可见评论时，任务状态必须是 `success_available_exhausted`；无法证明穷尽时必须是 `partial_blocked`。
- [ ] 状态机能区分 `success_target_reached`、`success_available_exhausted`、`no_product_reviews`、`partial_blocked`、`failed`。
- [ ] 旧的 `completeness` 字段在过渡期保留或映射，避免前端立即断裂。

### Task 1.5：新增任务结果状态机

**说明：** 将“任务是否完成”和“目标是否达到”拆开，形成统一结果状态。

**To do：**

- [ ] 定义 `success_target_reached`。
- [ ] 定义 `success_available_exhausted`。
- [ ] 定义 `no_product_reviews`。
- [ ] 定义 `partial_blocked`。
- [ ] 定义 `failed`。
- [ ] 明确每种状态的判定条件、优先级和节点映射。
- [ ] 明确每种状态必须返回哪些证据字段。

**验收标准：**

- [ ] “用户要 100 条，只抓到 8 条”不会落成模糊成功/失败，而是进入明确状态。
- [ ] 有评论但无法证明穷尽的情况统一映射到 `partial_blocked`。
- [ ] 仅在真正未进入有效抓取时才映射为 `failed`。

**验证方式：**

- [ ] 使用显式 provider response fixture 覆盖 5 种状态。
- [ ] 检查 task detail 中状态、完整度和停止原因是否一致。

**依赖：** Task 1.4。

**可能涉及文件：**

- `backend/task_contract.py`
- `backend/provider.py`

**范围估计：** 中。

### Checkpoint：Phase 1

- [ ] 后端能启动。
- [ ] 任务创建仍可工作。
- [ ] 任务详情暴露 request、product、review completeness、strategy、nodes。
- [ ] 没有新增 Mock 或降级代码。

## Phase 2：真实 Provider 契约

### Task 2.1：定义 Provider 请求 Payload

**说明：** 明确后端发给真实 provider 的请求结构。

**To do：**

- [ ] 发送 `product_url`。
- [ ] 发送 `crawl_target`。
- [ ] 发送 `strategy_level`。
- [ ] 发送 `review_mode`。
- [ ] 在适用时发送 `review_limit`。
- [ ] 在时间模式下发送 `review_since` 和 `review_until`。
- [ ] 发送 `accept_rating_only=true`，明确星级-only 评论也应被返回。
- [ ] 发送 `debug_level`。
- [ ] 发送 timeout 和 diagnostics 参数。

**验收标准：**

- [ ] provider 请求包含所有必需字段。
- [ ] 未支持字段不被静默丢弃，必须有明确说明。
- [ ] 真实 provider 不能继续保留固定 50 条上限；如存在运行安全上限，必须返回 `limit_cap_applied` 和停止原因。
- [ ] provider 请求构造结果稳定可复现。

**验证方式：**

- [ ] 在本地运行中检查构造出的 provider payload。
- [ ] 确认真实 provider 收到预期 JSON。

**依赖：** Task 1.1。

**可能涉及文件：**

- `backend/provider.py`
- `backend/server.py`

**范围估计：** 小。

### Task 2.2：定义 Provider 响应 Payload

**说明：** 定义后端期望真实 provider 返回的结果结构。

**To do：**

- [ ] 定义 `product`。
- [ ] 定义 `product_evidence`。
- [ ] 定义 `reviews`。
- [ ] 定义 `review_system`。
- [ ] 定义 `review_completeness`。
- [ ] 定义 `request_fulfillment`，表达用户条数/时间目标是否满足。
- [ ] 定义 `task_result_status`，映射统一状态机。
- [ ] 定义 `strategy_used`。
- [ ] 定义 `node_diagnostics`。
- [ ] 定义 `raw_errors`。

**验收标准：**

- [ ] 后端只映射 provider 真实字段，不编造成功数据。
- [ ] 缺少必需 provider 字段时明确失败分类。
- [ ] provider 返回少量真实评论时，后端必须保留并展示，不得因数量低于历史阈值丢弃。
- [ ] provider 必须返回商品级评论判定证据，不能把品牌/公司评价直接混入商品评论。
- [ ] 原始 provider 错误保持可见。

**验证方式：**

- [ ] 使用真实 provider 响应联调。
- [ ] 查看任务详情中的 provider 映射结果。

**依赖：** Task 2.1。

**可能涉及文件：**

- `backend/provider.py`
- `backend/task_contract.py`

**范围估计：** 中。

### Task 2.3：保留 Provider 原生失败

**说明：** provider 失败时记录并暴露真实错误，不转换成伪成功。

**To do：**

- [ ] 捕获 HTTP status。
- [ ] 捕获 response body 摘要。
- [ ] 捕获异常类型。
- [ ] 捕获异常消息。
- [ ] 捕获本地异常 traceback 摘要。
- [ ] 生成结构化 `failure_record`，包含 `failure_type`、`failed_node_id`、`stop_reason`、`captured_count`、`strategy_level`、`created_at`。
- [ ] 只把错误映射到 failure type 用于分类，不掩盖原始错误。

**验收标准：**

- [ ] provider 失败会生成失败任务并包含 raw error。
- [ ] provider 失败会生成可读的 failure_record。
- [ ] 不插入 fallback 商品或评论数据。
- [ ] 前端可从任务详情读取 raw error 字段。

**验证方式：**

- [ ] 停止真实 provider 后创建任务。
- [ ] 确认任务以真实连接错误失败。

**依赖：** Task 2.1。

**可能涉及文件：**

- `backend/provider.py`
- `backend/task_contract.py`
- `backend/storage.py`

**范围估计：** 中。

### Checkpoint：Phase 2

- [ ] 真实 provider 请求和响应契约已明确。
- [ ] provider 不可用时暴露真实失败。
- [ ] 新链路不使用 fake provider 结果。

## Phase 3：Redis 存储模型

### Task 3.1：定义 Redis 键模型和保留策略

**说明：** 用 Redis 作为轻量持久化层，不引入关系型表结构；同时迁移或移除旧 SQLite/SQL 存储路径，避免新链路继续落到历史本地 `.db`。

**To do：**

- [x] 定义 `task:{id}` hash，存任务状态、请求、完整度、原始错误和时间戳。
- [x] 定义 `task:{id}:events` stream，存顺序事件。
- [x] 定义 `task:{id}:product` hash，存商品详情快照。
- [x] 定义 `task:{id}:evidence` hash，存商品和评论证据。
- [x] 定义 `task:{id}:failure` hash，存失败记录、失败节点、停止原因和失败时间。
- [x] 定义 `task:{id}:reviews` list，存标准化评论，按抓取顺序追加。
- [x] 定义 `task:{id}:review_dedupe` set，存评论去重指纹。
- [x] 定义 `recent:tasks` zset，存最近任务索引。
- [x] 定义 `site:{site_id}:tasks` zset，存站点任务索引。
- [x] 定义运行中任务 TTL：`queued`、`running`、`retrying` 默认保留 24 小时，并在状态变化或事件写入时刷新。
- [x] 定义按状态保留策略和 TTL 默认值：`success_target_reached`、`success_available_exhausted`、`no_product_reviews` 保留 30 天，`partial_blocked` 和 `failed` 保留 14 天。
- [x] 明确 TTL、列表分页上限和事件保留上限都可配置。
- [x] 明确任务状态、评论数、完整度和索引更新使用 `MULTI/EXEC` 或 Lua 脚本原子写入。
- [x] 后端运行路径不得创建或依赖 `review_crawler_debug.db`、SQLite、关系型表结构或本地 `.db` 文件。
- [x] 历史 `.db` 文件必须删除或隔离到明确 legacy 目录，且默认运行路径不可读写它。
- [x] task、product、reviews、evidence、events、indexes 的写入和读取必须通过 Redis storage adapter；进程内缓存不得作为优先读取来源或伪持久化层。
- [x] Redis 配置错误、连接失败或命令失败必须暴露真实连接错误，不得静默降级到本地文件、内存存储或伪成功。
- [x] 删除或隔离旧 SQLite/SQL repository、表结构初始化、本地 `.db` 默认路径和相关运行时代码。
- [x] 后端启动时只能通过 Redis storage adapter 写入 task、product、reviews、evidence、events 和 indexes；不得回退到 SQLite 或内存伪持久化。

**验收标准：**

- [x] 空 Redis 实例可启动后端。
- [x] 键名可稳定重建 task、product、reviews、evidence、events。
- [x] 运行中任务不会因 TTL 未刷新而意外过期。
- [x] 保留策略不会把活跃任务过早清掉。
- [x] 后端源码运行路径中无 SQLite、本地 `.db`、关系型表、`review_crawler_debug.db` 依赖。
- [x] 错误 Redis URL 或不可连接 Redis 会暴露真实错误并阻止启动/读写，不会 fallback。
- [x] 默认运行时不存在 SQLite/SQL task storage 路径。
- [x] `backend/storage.py` 不再导出 `SqliteTaskRepository` 或任何默认 SQL repository。
- [x] 项目运行不会创建或依赖 `review_crawler_debug.db` 之类本地 `.db` 文件。

**验证方式：**

- [x] 使用空 Redis 实例启动后端。
- [x] 创建任务并检查 Redis key。
- [x] 使用错误 Redis 配置启动后端，确认暴露连接错误。
- [x] 执行 `rg -n "sqlite|Sqlite|sqlite3|review_crawler_debug\\.db|crawler_task|CREATE TABLE" backend --glob "*.py" --glob "!**/tests/**"`，确认运行时代码无命中。
- [x] 执行 `rg -n "sqlite|sqlite3|SqliteTaskRepository|CREATE TABLE|INSERT INTO|SELECT |UPDATE |DELETE FROM|review_crawler_debug\\.db" backend`，除测试中“禁止旧路径”的断言外不得命中运行时代码。
- [x] 停止 Redis 或配置错误 Redis 时，后端必须暴露真实配置/连接错误，不得静默改用 SQLite、内存存储或伪成功。

**依赖：** Phase 1。

**可能涉及文件：**

- `backend/storage.py`

**范围估计：** 中。

### Task 3.2：存储任务、商品和证据

**说明：** 将任务主数据、商品快照和证据写入 Redis。

**To do：**

- [x] 将任务基础信息写入 `task:{id}` hash。
- [x] 将 `strategy_level`、`strategy_used`、`review_mode`、`review_limit`、`review_since`、`review_until` 写入 `task:{id}` hash，保证策略快照可回放。
- [x] 将商品详情写入 `task:{id}:product` hash。
- [x] 将商品证据写入 `task:{id}:evidence` hash。
- [x] 将失败记录写入 `task:{id}:failure` hash。
- [x] 将任务与站点索引写入 `recent:tasks` 和 `site:{site_id}:tasks`。
- [x] 提供按 task ID 读取 task/product/evidence 的方法。
- [x] 保存 `missing_fields`、`confidence`、`product_detail_image_only` 等商品详情诊断字段。

**验收标准：**

- [x] task detail 可从 Redis 重建。
- [x] strategy 快照可从 Redis 重建。
- [x] 商品详情快照可独立读取。
- [x] 商品缺失字段和证据可独立读取。
- [x] failure_record 可独立读取。

**验证方式：**

- [x] 创建商品任务并读取 task/product/evidence。
- [x] 检查 Redis 中的 hash 和 zset 内容。

**依赖：** Task 3.1。

**可能涉及文件：**

- `backend/storage.py`

**范围估计：** 中。

### Task 3.3：存储评论、去重和计数

**说明：** 全量评论单独存储，任务详情只返回 preview，完整评论走独立接口。

**To do：**

- [x] 将标准化评论按顺序追加到 `task:{id}:reviews` list。
- [x] 将评论去重指纹写入 `task:{id}:review_dedupe` set。
- [x] 以原子方式更新 `captured_count`、`deduped_count` 和 `target_reached`。
- [x] 支持 rating-only 评论持久化，允许 content 为空但 rating 不为空。
- [x] 保存 `is_rating_only`、`source_url`、`source_page`、`source_api` 和 `raw_review_id`。
- [x] 让 HTML、JSON-LD、接口三路命中的同一评论只保留一条。

**验收标准：**

- [x] 全量评论可持久化。
- [x] 去重后数量可见。
- [x] rating-only 评论能被存储和读取。

**验证方式：**

- [x] 运行真实有评论任务。
- [x] 对比 captured count 和 Redis 里评论条数。

**依赖：** Task 3.1。

**可能涉及文件：**

- `backend/storage.py`

**范围估计：** 中。

### Task 3.4：存储事件和查询索引

**说明：** 维护事件流、任务索引和读取辅助方法。

**To do：**

- [x] 将节点事件写入 `task:{id}:events` stream。
- [x] 提供按 task ID 读取事件的方法。
- [x] 提供按 site ID 读取最近任务的方法。
- [x] 提供按状态读取任务的方法。
- [x] 提供 reviews cursor/limit 读取辅助方法。
- [x] 限制大评论量场景下的单次批量读取大小。

**验收标准：**

- [x] task、events、reviews、product、evidence 都能从 Redis 读取。
- [x] 大评论量任务不会因为单个 key 读取过重而卡住。

**验证方式：**

- [x] 创建多条任务并读取最近任务、站点任务和事件流。
- [x] 验证 reviews 分批读取可用。

**依赖：** Task 3.1。

**可能涉及文件：**

- `backend/storage.py`

**范围估计：** 中。

### Checkpoint：Phase 3

- [x] Redis 可以空实例启动。
- [x] task、product、reviews、evidence、events、indexes 可写可读。
- [x] TTL 和原子写入策略明确。
- [x] 本地 `.db` 历史文件已删除或隔离，不在默认运行路径。
- [x] TaskStore 不以进程内缓存作为 task/events 优先读取来源。
- [x] 错误 Redis 配置会暴露真实连接错误，不会降级。
- [x] 旧 SQLite/SQL 存储实现已删除或不可达，并有搜索验证证明。

## Phase 4：商品数据抽取映射

### Task 4.1：标准化 Provider 商品数据

**说明：** 将 provider 返回的商品数据转换成后端稳定契约。

**To do：**

- [x] 定义 `product_detail` 核心对象。
- [x] 定义 `missing_fields`。
- [x] 定义 `confidence`。
- [x] 标准化 title。
- [x] 标准化 price 和 currency。
- [x] 标准化 original price 和 discount。
- [x] 标准化 SKU 和 product ID。
- [x] 标准化 availability。
- [x] 标准化 rating 和 review count。
- [x] 标准化 variants、specs、description、breadcrumbs。
- [x] 不采集商品图片 URL 列表，不下载商品图片，不存储图片二进制。
- [x] 如页面存在商品图片，仅记录 `has_product_images=true`。
- [x] 如关键商品详情只存在于图片中，记录 `product_detail_image_only=true` 和 `missing_fields`，OCR 后置专项处理。
- [x] 未知原始字段进入 evidence，不进入核心 product。

**验收标准：**

- [x] product 对象字段名稳定。
- [x] 缺失可选字段保持缺失，不编造值。
- [x] 缺失必需 title 时触发商品抽取失败。
- [x] 商品图片不进入核心 product 字段。
- [x] 图片内商品详情缺失不会被编造，必须在 evidence 中说明。
- [x] 非关键商品字段缺失不自动判定抓取失败。
- [x] `missing_fields`、`evidence`、`confidence` 能解释商品详情缺失情况。

**验证方式：**

- [x] 使用真实 provider 商品响应运行任务。
- [x] 查看 product JSON。

**依赖：** Phase 2 和 Task 3.2。

**可能涉及文件：**

- `backend/task_contract.py`
- `backend/storage.py`

**范围估计：** 中。

### Task 4.2：增加商品证据映射

**说明：** 保存排查商品数据抽取问题所需证据。

**To do：**

- [x] 保存 JSON-LD 证据。
- [x] 保存 hydration data 摘要。
- [x] 保存 selector 命中证据。
- [x] 保存 API response 摘要。
- [x] 保存缺失字段列表。

**验收标准：**

- [x] 商品证据在任务详情中可见。
- [x] 证据超长时明确标记被截断。
- [x] 证据不用于伪造缺失数据。

**验证方式：**

- [x] 查看任务详情中的 product evidence。
- [x] 确认超长证据有明确 truncated 标记。

**依赖：** Task 4.1。

**可能涉及文件：**

- `backend/task_contract.py`
- `backend/storage.py`

**范围估计：** 中。

### Task 4.3：增加商品失败映射

**说明：** 商品数据失败要和评论失败拆开。

**To do：**

- [x] 增加 `PRODUCT_DATA_EXTRACTION_FAILED`。
- [x] 增加必需字段缺失诊断。
- [x] 商品必需字段失败时，将 `product_data_extraction` 标记为失败。
- [x] 保留原始商品抽取错误。

**验收标准：**

- [x] 商品失败不会被归类成评论失败。
- [x] 失败任务能定位到商品抽取节点。
- [x] raw product error 可见。

**验证方式：**

- [x] 运行 provider 报告商品抽取失败的任务。
- [x] 查看 failed node 和 raw error。

**依赖：** Task 4.1。

**可能涉及文件：**

- `backend/task_contract.py`

**范围估计：** 小。

### Checkpoint：Phase 4

- [x] 商品抽取结果可被 API 返回。
- [x] 商品抽取失败可独立分类。
- [x] provider 缺字段时后端不编造商品数据。

## Phase 5：全量评论抓取映射

### Task 5.1：标准化 Provider 评论数据

**说明：** 将 provider 返回的评论转换成稳定评论记录。

**To do：**

- [x] 标准化 review ID。
- [x] 标准化 raw review ID。
- [x] 标准化 author。
- [x] 标准化 rating。
- [x] 标准化 title 和 content。
- [x] 标准化 date。
- [x] 标准化 variant。
- [x] 标准化 verified purchase。
- [x] 标准化 helpful count。
- [x] 标准化媒体 URL。
- [x] 标准化 source API/page。
- [x] 标准化 `is_rating_only`。
- [x] 标准化 `media_count`，评论图片不下载、不 OCR、不入库图片二进制。
- [x] 标准化 `is_product_review`，用于过滤品牌评价、公司评价和全站评价。
- [x] 标准化 `source_url`、`source_api`、`source_dom`。
- [x] 标准化 `date_raw` 和 `date_normalized`。

**验收标准：**

- [x] 评论字段名稳定。
- [x] 空正文不被当作正文评论，但可作为 rating-only 商品评论保存。
- [x] 评论数量低于 3 条不能自动判定为失败。
- [x] 只有品牌评价或公司评价时，不能混入商品评论列表。
- [x] product URL 关联关系保留。
- [x] `review_id/raw_id` 缺失时也不会影响评论保留和去重。

**验证方式：**

- [x] 使用真实 provider 评论响应运行任务。
- [x] 查看存储评论。

**依赖：** Phase 2 和 Task 3.3。

**可能涉及文件：**

- `backend/task_contract.py`
- `backend/storage.py`

**范围估计：** 中。

### Task 5.2：实现评论去重

**说明：** 评论去重要可解释，不能伪造 review ID。

**To do：**

- [x] 定义去重 key 优先级。
- [x] 优先使用 provider review ID。
- [x] 没有 review ID 时使用 product URL + author + date + rating + normalized_content。
- [x] rating-only 评论没有 content 时，使用 product URL + author + date + rating + source hash。
- [x] 定义 `normalized_content` 规则，至少去除空白差异、HTML 包裹和明显重复前后缀。
- [x] 统计去重数量。
- [x] 将去重后数量写入 completeness。

**验收标准：**

- [x] 同一任务内重复评论不会重复存储。
- [x] 去重后数量可见。
- [x] 去重逻辑不编造 review ID。
- [x] HTML、JSON-LD、接口三路命中的同一评论不会重复展示。

**验证方式：**

- [x] 使用真实包含重复评论的响应，如果有。
- [x] 检查存储评论数和 deduped count。

**依赖：** Task 5.1。

**可能涉及文件：**

- `backend/storage.py`
- `backend/task_contract.py`

**范围估计：** 中。

### Task 5.3：映射全量抓取完整度

**说明：** 判断任务是否证明了全量评论抓取完成。

**To do：**

- [x] 映射 declared review count。
- [x] 映射 captured review count。
- [x] 映射 deduped review count。
- [x] 映射分页、cursor、load-more、scroll 完成信号。
- [x] 映射 stop reason。
- [x] 只有证据充分时才设置 `full_crawl_reached=true`。
- [x] 映射 `target_reached`、`available_exhausted`、`partial_reason`。
- [x] 支持 `count` 模式：达到 `review_limit` 即目标达成；未达到但可见评论已穷尽时返回部分成功。
- [x] 支持 `time` 模式：抓到时间边界或确认已无更多符合时间条件评论时目标达成。

**验收标准：**

- [x] 未知完整度不会被标成完成。
- [x] 未完成全量抓取时有明确状态和停止原因。
- [x] 未满足用户目标但返回了真实商品评论时，不能丢弃结果。
- [x] stop reason 可见。

**验证方式：**

- [x] 运行部分抓取结果任务。
- [x] 确认 `full_crawl_reached=false`。

**依赖：** Task 5.1。

**可能涉及文件：**

- `backend/task_contract.py`

**范围估计：** 中。

### Task 5.4：增加评论继续抓取失败映射

**说明：** 首批评论成功但后续分页/滚动失败时，需要独立归因。

**To do：**

- [x] 增加 `PAGINATION_FAILED`。
- [x] 增加 `LOAD_MORE_FAILED`。
- [x] 增加 `SCROLL_TRIGGER_MISSING`。
- [x] 增加 `INCOMPLETE_FULL_REVIEW_CRAWL`。
- [x] 将 provider continuation diagnostics 映射到 `review_continuation`。
- [x] 将“首批评论成功但下一页/更多按钮/滚动继续失败”归为部分成功，并保留已抓评论。

**验收标准：**

- [x] 首批成功但继续抓取失败时，不标记为全量成功。
- [x] 状态能区分“完全失败”和“已有评论但继续抓取未闭环”。
- [x] 问题节点指向 `review_continuation`。
- [x] failure evidence 包含分页或滚动诊断。

**验证方式：**

- [x] 运行真实 continuation 失败任务。
- [x] 查看任务节点和 completeness。

**依赖：** Task 5.3。

**可能涉及文件：**

- `backend/task_contract.py`

**范围估计：** 中。

### Checkpoint：Phase 5

- [x] 全量评论单独存储。
- [x] 任务详情展示评论 preview 和完整度。
- [x] 没有证据时不会默认认为全量完成。

## Phase 6：升级 API

### Task 6.1：扩展任务创建接口

**说明：** 更新 `POST /review-crawler/tasks`，支持新的抓取请求契约。

**To do：**

- [x] 解析新字段。
- [x] 校验 enum 字段。
- [x] 校验 review limit。
- [x] 在任务中保存请求字段。
- [x] 将请求字段传给 provider。

**验收标准：**

- [x] 新请求字段可用。
- [x] 非法值返回明确 4xx。
- [x] 创建任务响应包含标准化请求摘要。

**验证方式：**

- [x] 用 curl 创建合法和非法任务。

**依赖：** Phase 1 和 Phase 2。

**可能涉及文件：**

- `backend/server.py`
- `backend/task_contract.py`

**范围估计：** 中。

### Task 6.2：增加商品结果接口

**说明：** 商品结果从完整任务详情中拆出独立接口。

**To do：**

- [x] 增加 `GET /review-crawler/tasks/:task_id/product`。
- [x] 返回标准化 product。
- [x] 返回 product evidence 摘要。
- [x] 未知 task 返回 404。

**验收标准：**

- [x] 既有 task detail 仍可用。
- [x] 商品接口能返回已完成商品任务的数据。
- [x] 商品失败时接口能真实表达缺失/失败状态。

**验证方式：**

- [x] 调用已有任务的 product endpoint。
- [x] 调用不存在任务的 product endpoint。

**依赖：** Phase 4。

**可能涉及文件：**

- `backend/server.py`
- `backend/storage.py`

**范围估计：** 小。

### Task 6.3：增加评论列表接口

**说明：** 完整评论列表不塞进任务摘要，独立返回。

**To do：**

- [x] 增加 `GET /review-crawler/tasks/:task_id/reviews`。
- [x] 默认按 `cursor`/`limit` 分页返回评论列表，避免单次返回过重。
- [x] `limit` 设默认值和单次上限。
- [x] 返回 `returned_count`、`total_count`、`has_more`、`next_cursor`。
- [x] 返回 `target_reached`、`available_exhausted`、`partial_reason`。
- [x] 支持前端循环拉取全部评论后再展示“全部已找到评论”。
- [x] 未知 task 返回 404。

**验收标准：**

- [x] 接口返回该任务的全部存储评论。
- [x] task detail 保持轻量。
- [x] 分页 metadata 与存储一致。
- [x] rating-only 评论在接口中可见。
- [x] 前端能通过分页拉完所有评论。

**验证方式：**

- [x] 运行有评论任务。
- [x] 对比 endpoint 的 `returned_count`、`total_count`、`has_more`、`next_cursor` 和 `review_completeness`，并与 Redis 存储总数一致。

**依赖：** Task 3.3 和 Phase 5。第一轮最小交付必须包含本接口。

**可能涉及文件：**

- `backend/server.py`
- `backend/storage.py`

**范围估计：** 小。

### Task 6.4：增加证据和原始错误接口

**说明：** 详细诊断信息单独暴露，避免主任务响应过大。

**To do：**

- [x] 增加 `GET /review-crawler/tasks/:task_id/evidence`。
- [x] 增加 `GET /review-crawler/tasks/:task_id/raw-errors`。
- [x] 返回节点证据。
- [x] 返回 provider 原始错误。
- [x] 返回商品和评论证据。

**验收标准：**

- [x] raw errors 可见。
- [x] evidence endpoint 返回结构化数据。
- [x] 未知 task 返回 404。

**验证方式：**

- [x] 运行失败真实任务。
- [x] 查看 raw errors endpoint。

**依赖：** Phase 2、Phase 4、Phase 5。

**可能涉及文件：**

- `backend/server.py`
- `backend/storage.py`

**范围估计：** 中。

### Checkpoint：Phase 6

- [x] 所有接口返回 JSON。
- [x] 404 和参数校验错误明确。
- [x] task detail、product、reviews、evidence、raw errors 可独立访问。

## Phase 7：真实错误暴露

### Task 7.1：统一 Raw Error 对象

**说明：** provider、商品、评论、存储失败统一使用一种 raw error 结构。

**To do：**

- [x] 定义 `error_type`。
- [x] 定义 `error_message`。
- [x] 定义 `http_status`。
- [x] 定义 `response_body_preview`。
- [x] 定义 `traceback_preview`。
- [x] 定义 `source`。
- [x] 定义 `created_at`。

**验收标准：**

- [x] raw error 对象在任务响应中结构一致。
- [x] 错误消息不被泛化文案替代。
- [x] 错误来源可识别。

**验证方式：**

- [x] 触发 provider 连接失败。
- [x] 查看 raw error 对象。

**依赖：** Phase 2。

**可能涉及文件：**

- `backend/provider.py`
- `backend/task_contract.py`
- `backend/storage.py`

**范围估计：** 中。

### Task 7.2：避免新增异常掩盖

**说明：** 新增或修改的后端代码不能捕获异常后继续伪装成功。

**To do：**

- [x] 审查新增 try/except。
- [x] 对真实错误重新抛出或持久化。
- [x] 避免异常后返回泛化成功响应。
- [x] 必要时保留 traceback 摘要。

**验收标准：**

- [x] 新代码不隐藏原生错误。
- [x] 失败操作生成失败任务或失败 API 响应。
- [x] 不返回 fallback success。

**验证方式：**

- [x] 执行 `rg -n "except Exception|try:" backend`。
- [x] 审查所有新增命中。

**依赖：** 持续执行。

**可能涉及文件：**

- `backend/*.py`

**范围估计：** 小。

### Task 7.3：增加轻量结构化运行日志

**说明：** 在现有 `events`、`evidence` 和 `raw_errors` 之外，补一层服务级结构化运行日志，用于排查后端启动、请求进入、provider 调用、Redis 读写和后台线程异常；日志只做运行观测，不替代任务事件流。

**设计边界：**

- `events`：面向单个 task 的执行过程和前端调试展示。
- `evidence`：面向商品、评论、分页、滚动、字段来源等抓取证据。
- `raw_errors`：面向真实异常上下文的结构化保留。
- `logging`：面向服务运行时的结构化观测，不作为主业务读取接口返回。

**To do：**

- [x] 明确后端统一通过标准 logging 输出结构化日志，不新增第二套自定义日志框架。
- [x] 明确默认日志格式为单行结构化 JSON，便于本地 grep 和后续接入外部收集。
- [x] 定义基础字段：`ts`、`level`、`logger`、`event`、`message`。
- [x] 定义关联字段：`request_id`、`task_id`、`site_id`、`provider_mode`。
- [x] 定义耗时字段：`duration_ms`。
- [x] 定义错误字段：`error_type`、`error_message`。
- [x] 明确后端入口请求至少记录 `request_started`、`request_completed`、`request_failed`。
- [x] 明确任务创建至少记录 `task_created`，并带上 `task_id`、URL 域名和关键模式字段。
- [x] 明确 provider 调用至少记录 `provider_call_started`、`provider_call_completed`、`provider_call_failed`。
- [x] 明确 Redis 存储异常至少记录 `storage_write_failed` 或 `storage_read_failed`。
- [x] 明确后台线程任务异常至少记录 `task_worker_failed`，不得只吞异常不记日志。
- [x] 明确日志里不直接塞完整 HTML、完整响应 body、完整 traceback。
- [x] 明确大对象只保留摘要；完整异常上下文继续放 `raw_errors`，抓取证据继续放 `evidence`，节点过程继续放 `events`。
- [x] 明确日志级别约定：正常流程用 `INFO`，可疑但不中断流程的诊断用 `WARNING`，真实失败用 `ERROR`。
- [x] 明确日志默认输出到 stdout/stderr；本阶段不引入文件轮转、ELK、Sentry 或重型观测平台。
- [x] 明确日志实现必须可配置最小级别，如 `LOG_LEVEL`。

**验收标准：**

- [x] 后端启动、任务创建、provider 调用、Redis 异常都有结构化日志。
- [x] 同一条任务链路可通过 `task_id` 关联日志、events 和 raw errors。
- [x] 日志不会重复承载完整 evidence 和完整 raw error 大对象。
- [x] 未引入新的 fallback、mock、伪成功或重型日志平台依赖。

**验证方式：**

- [x] 启动后端，确认出现结构化启动日志。
- [x] 创建真实任务，确认可看到 `task_created` 和 provider 调用相关日志。
- [x] 故意制造 provider 或 Redis 失败，确认出现 `ERROR` 级结构化日志，并且任务侧仍保留 raw error。
- [x] 抽查日志输出，确认包含 `task_id` 或 `request_id`，且没有完整 traceback 大段正文。

**依赖：** Phase 2、Phase 3、Phase 7.1。

**可能涉及文件：**

- `backend/server.py`
- `backend/provider.py`
- `backend/storage.py`
- `README.md`

**范围估计：** 小。

### Checkpoint：Phase 7

- [x] provider 失败暴露原生上下文。
- [x] API 参数错误暴露具体字段。
- [x] 运行日志、events 和 raw errors 的职责边界明确。
- [x] 核心失败路径有结构化运行日志可查。
- [x] 没有新增 fallback 行为。

## Phase 8：移除硬编码外部路径

### Task 8.1：配置化 Docker Provider 路径

**说明：** 把硬编码 scraper compose 路径改为显式配置。

**To do：**

- [x] 增加 scraper compose file 环境变量。
- [x] 增加 scraper working directory 环境变量。
- [x] 在启动或调用 provider 时校验路径。
- [x] 缺失时返回明确错误。

**验收标准：**

- [x] 新逻辑中不再硬编码 `/Users/ui/Desktop/...` provider 路径。
- [x] 缺失路径返回明确 provider 配置错误。
- [x] 不回退到 fake provider。

**验证方式：**

- [x] 缺失环境变量时运行，确认明确报错。
- [x] 设置有效环境变量时，确认会尝试真实 provider 调用。

**依赖：** Phase 2。

**可能涉及文件：**

- `backend/provider.py`
- `README.md`

**范围估计：** 小。

### Task 8.2：配置化 Active Testset 来源

**说明：** 移除 active testset CSV 的硬编码本机路径。

**To do：**

- [x] 增加 active testset path 环境变量。
- [x] 如仍需要归档测试集，增加 archive validated testset path 环境变量。
- [x] 校验配置文件路径。
- [x] 按约定返回明确错误或明确空状态。

**验收标准：**

- [x] 新逻辑中不再硬编码外部 CSV 路径。
- [x] 缺失配置不会生成假数据。
- [x] API 调用方能看到错误状态。

**验证方式：**

- [x] 缺失文件时调用 active testset endpoint。
- [x] 确认返回明确响应。

**依赖：** 无。

**可能涉及文件：**

- `backend/testsets.py`
- `README.md`

**范围估计：** 小。

### Checkpoint：Phase 8

- [x] 本机路径全部由环境变量驱动。
- [x] 外部依赖缺失时可见失败。
- [x] 没有 fake fallback。

## Phase 9：验证和测试

- Phase 9 的验证默认按当前 phase 相关子集执行，不默认对主测试集做全量验证。
- 只有在阶段闭环、泛化验证或里程碑盘点时，才扩大测试范围。

### Task 9.1：增加纯映射函数契约测试

**说明：** 用显式输入字典测试任务映射，不伪装运行外部 provider。

**To do：**

- [x] 测试合法 provider response 映射。
- [x] 测试商品抽取失败映射。
- [x] 测试评论继续抓取失败映射。
- [x] 测试 raw error 映射。
- [x] 测试非法任务请求校验。

**验收标准：**

- [x] 测试使用显式 fixture，不使用 fake provider 服务。
- [x] 测试不声明外部爬虫成功。
- [x] 映射行为确定。

**验证方式：**

- [x] 运行项目选定的 Python 测试命令。

**依赖：** Phase 1、Phase 2、Phase 4、Phase 5、Phase 7。

**可能涉及文件：**

- `backend/tests/`
- `backend/task_contract.py`

**范围估计：** 中。

### Task 9.2：增加临时 Redis 存储测试

**说明：** 使用临时 Redis 验证持久化和读取，不依赖外部 provider。

**To do：**

- [x] 测试 task 持久化。
- [x] 测试 product snapshot 持久化。
- [x] 测试 review 持久化。
- [x] 测试 raw error 持久化。
- [x] 测试 failure record 持久化。
- [x] 测试 strategy 快照持久化和回读。
- [x] 测试运行中任务 TTL 刷新和终态 TTL 切换。
- [x] 测试默认 storage adapter 不导出、不实例化 SQLite/SQL repository。
- [x] 测试 Redis 不可用时暴露真实错误，不回退到 SQLite、内存存储或假成功。

**验收标准：**

- [x] 测试创建临时 Redis 实例。
- [x] 测试不使用外部 provider。
- [x] 写入和读取数据一致。
- [x] strategy 和 failure_record 回读结果一致。
- [x] 运行中任务不会提前过期，终态任务 TTL 符合状态策略。
- [x] 旧 SQL/SQLite 存储路径不可达。

**验证方式：**

- [x] 运行 storage tests。

**依赖：** Phase 3。

**可能涉及文件：**

- `backend/tests/`
- `backend/storage.py`

**范围估计：** 中。

### Task 9.3：增加 API 集成检查

**说明：** 使用真实后端进程验证接口行为。

**To do：**

- [x] 检查 `/health`。
- [x] 检查任务创建参数错误。
- [x] 检查不存在任务的 task detail。
- [x] 检查不存在任务的 product/reviews/evidence/raw-errors endpoint。
- [x] 检查 provider 未运行时的真实失败。

**验收标准：**

- [x] 集成检查不 mock provider 成功。
- [x] provider 不可用检查预期真实失败。
- [x] API 错误明确。

**验证方式：**

- [x] 启动后端。
- [x] 执行 curl 或脚本化检查。

**依赖：** Phase 6 和 Phase 7。

**可能涉及文件：**

- `backend/tests/`
- `README.md`

**范围估计：** 中。

### Task 9.4：增加真实 Provider Smoke Check

**说明：** 在真实 Docker 或外部 crawler provider 已配置并运行时，验证后端能完成调用。

**To do：**

- [x] 配置 provider 环境变量。
- [x] 启动真实 provider。
- [x] 提交一个已知商品详情页 URL。
- [x] 确认后端记录真实商品/评论结果或真实 provider 错误。
- [x] 将命令和预期输出写入文档。

**验收标准：**

- [x] 不使用 fake provider。
- [x] smoke check 可复现。
- [x] 失败也必须暴露真实 provider 错误。

**验证方式：**

- [x] 执行文档中的 smoke 命令，见 `爬虫/docs/testsets/phase9-real-url-smoke-check.md` 和 `爬虫/docs/testsets/phase5-real-url-validation.md` 的真实 URL 基线记录。

**依赖：** Phase 8。

**可能涉及文件：**

- `README.md`
- `docs/backend-development-plan.md`

**范围估计：** 小。

### Checkpoint：Phase 9

- [x] 契约测试通过。
- [x] 存储测试通过。
- [x] API 集成检查通过。
- [x] 真实 provider smoke check 成功，或暴露真实 provider 失败。

## Phase 10：实施顺序和交付检查点

### Task 10.1：第一轮最小交付

**说明：** 先交付前端后续能对接的最小后端契约。

**To do：**

- [x] 增加新请求字段。
- [x] task response 增加 product、review completeness、strategy、raw errors。
- [x] task response 增加 failure record。
- [x] 增加新节点序列。
- [x] Redis 持久化新键和值。
- [x] 完成最小商品快照存储。
- [x] 增加 product endpoint，返回该任务商品详情快照。
- [x] 完成全量评论独立存储。
- [x] 增加 reviews endpoint，返回该任务全部已存评论。
- [x] 商品详情第一轮覆盖 title、brand、price、currency、availability、rating、review_count、sku、variants、specs、description、breadcrumbs。
- [x] 商品和评论图片均不下载、不存储二进制。
- [x] 接入统一任务结果状态机。
- [x] 将“一条以上真实商品评论”从历史低评论失败口径中拆出。
- [x] 支持 rating-only 评论保存和返回。
- [x] 移除或配置化 provider 固定 50 条评论上限，并将上限命中写入完整度。
- [x] 保留真实 provider 失败。

**验收标准：**

- [x] 前端能从 task JSON 读取 product、review completeness、strategy、raw errors。
- [x] 前端能从 task JSON 读取 failure record。
- [x] 前端能从 product endpoint 读取商品详情快照。
- [x] 前端能从 reviews endpoint 读取全部已抓评论。
- [x] 商品详情缺字段时有 evidence 和 missing_fields，不编造值。
- [x] task result status 与完整度字段一致，不再只有模糊成功/失败。
- [x] 真实商品评论少于用户目标时，任务保留评论并说明未满足目标原因。
- [x] rating-only 评论不会被丢弃。
- [x] provider 失败可见。
- [x] 不新增 Mock 或 fallback 代码。

**验证方式：**

- [x] 默认先跑当前交付相关的代表样本和对照样本，不以一次性跑完整个主测试集作为本轮验收前提。
- [x] 通过 API 创建任务。
- [x] 获取 task detail 和 events。
- [x] 获取 product endpoint 并核对商品字段。
- [x] 获取 reviews endpoint 并核对分页 metadata 和总数。
- [x] 执行语法检查和已有测试。

**依赖：** Phase 0 到 Phase 3、Task 4.1 到 Task 4.2、Task 5.1 到 Task 5.3、Task 6.2 到 Task 6.3，以及 Phase 7 基础部分。

**可能涉及文件：**

- `backend/server.py`
- `backend/provider.py`
- `backend/task_contract.py`
- `backend/storage.py`

**范围估计：** 大，需要按前置 phase 拆分完成。

### Task 10.2：第二轮交付，商品数据增强链路

**说明：** 第一轮已经完成最小商品详情闭环；第二轮增强商品字段覆盖、证据质量和图片详情缺字段诊断。

**To do：**

- [x] 扩展商品字段抽取覆盖率。
- [x] 增强 product evidence。
- [x] 标记图片内详情字段缺失，形成 OCR 后置专项清单。
- [x] 分类商品抽取失败。

**验收标准：**

- [x] 更多真实 provider 商品字段能出现在 task 和 product endpoint 中。
- [x] 商品抽取失败可独立查看。
- [x] 图片内详情不会被伪造，缺失字段有明确说明。

**验证方式：**

- [x] 运行真实商品 URL 任务。
- [x] 查看 product endpoint。

**依赖：** Phase 4 和 Task 6.2。

**可能涉及文件：**

- `backend/task_contract.py`
- `backend/storage.py`
- `backend/server.py`

**范围估计：** 中。

### Task 10.3：第三轮交付，全量评论链路

**说明：** 完成评论映射、持久化、完整度判断和接口。

**To do：**

- [x] 扩展站点策略，让更多站点能达到用户条数或时间目标。
- [x] 攻克下一页、更多按钮、弹窗、延迟加载、底部评论、iframe 评论等继续抓取场景。
- [x] 分类评论继续抓取失败。
- [x] 扩展完整度证据，让全量完成判断更可靠。

**验收标准：**

- [x] 真实评论可存储并读取。
- [x] 没有证据时不标记全量完成。
- [x] 评论继续抓取失败可见。
- [x] 每轮运行后失败集合减少，难站进入派生攻坚清单。

**验证方式：**

- [x] 默认先跑当前交付相关的代表样本和对照样本，不以一次性跑完整个主测试集作为本轮验收前提。
- [x] 运行真实有评论商品 URL。
- [x] 对比 review endpoint 的分页 metadata、总数和 completeness。

**依赖：** 第一轮最小交付、Phase 5 和 Task 6.3。

**可能涉及文件：**

- `backend/task_contract.py`
- `backend/storage.py`
- `backend/server.py`

**范围估计：** 中。

## 依赖关系

1. Phase 0 必须先做，用来确定项目边界和编码约束。
2. Phase 1 定义任务契约，是后续所有 phase 的基础。
3. Phase 2 定义真实 provider 边界。
4. Phase 3 持久化新契约。
5. Phase 4 和 Phase 5 依赖 provider 和 storage 契约。
6. Phase 6 将新数据暴露给前端。
7. Phase 7 贯穿所有开发，但在联调前必须完成核心部分。
8. Phase 8 去掉硬编码本机路径，保证 smoke check 可复现。
9. Phase 9 验证实现。

## 风险

| 风险 | 影响 | 应对 |
| --- | --- | --- |
| provider 响应结构和后端契约不一致 | 高 | 先定义 provider response contract，缺少必需字段时明确失败。 |
| 现有前端依赖旧字段 | 中 | 过渡期保留旧 summary 字段，同时增加新字段。 |
| Redis 键设计不稳定 | 中 | 先冻结 key 命名和 TTL，再进入实现；用显式 fixture 验证读写。 |
| 旧 SQLite/SQL 存储路径继续被默认链路使用 | 高 | Phase 0 建立旧代码处置清单；Phase 3 必须删除或隔离 SQLite/SQL repository，并用 `rg` 和真实任务验证 Redis 是唯一默认存储。 |
| 全量评论完成度证据不清晰 | 高 | 只有 provider 明确提供完成证据时才设置 `full_crawl_reached=true`。 |
| 历史 fake 路径干扰开发 | 高 | 不新增 fake 路径，每次交付前用 `rg` 审查。 |
| 历史成功口径误伤低评论商品 | 高 | 真实商品评论 >= 1 即保留结果，低于目标只影响完整度，不自动判定失败。 |
| rating-only 评论被解析器丢弃 | 高 | 将 rating-only 作为一等评论类型，允许空正文但保留星级、作者、日期和来源。 |
| 主测试集被阶段执行污染 | 高 | 主测试集只读，所有分层、运行记录和难站攻坚都写入派生文件。 |
| provider 固定评论上限导致无法满足用户目标 | 高 | 取消硬编码上限或配置化；命中上限时必须写入完整度和 raw evidence。 |

## 已决策事项

- 主测试集 `/Users/ui/Desktop/6.12/完整测试集.md` 永远不直接修改。
- 测试 URL 固定来自主测试集，阶段分层和难站攻坚只能落成派生文件。
- 未被用户备注标注为无商品评论的样本，默认至少有 1 条人工确认商品评论。
- 抓到真实商品评论但数量未达到用户目标时，不按失败处理；必须返回已抓评论并说明未满足原因。
- 任务结果状态机固定使用 `success_target_reached`、`success_available_exhausted`、`no_product_reviews`、`partial_blocked`、`failed` 五类。
- rating-only 买家评价是有效商品评论，不需要文字正文。
- 商品图片和评论图片都不下载、不入库图片二进制；如 provider 发现图片，只记录媒体存在信息或媒体数量。
- 商品详情是第一轮主线，不后置；第一轮必须返回最小商品快照。
- 商品详情只在图片中可见时，先记录缺失字段和 `product_detail_image_only=true`，OCR 后置专项处理。
- 第一轮最小交付必须包含全量评论独立存储和 reviews endpoint。
- provider API 应新增商品详情 + 评论统一接口，避免把商品详情强塞进旧 `/extract-reviews` 语义。
- 单任务评论保存不使用历史 preview 上限；如需要运行安全上限，必须配置化并在完整度中说明。
- Redis 是当前后端默认持久化方案；SQLite/SQL、本地 `.db` 和 `Sqlite*Repository` 不属于新链路允许实现，只能作为已删除或不可达的历史遗留被记录。

## 待确认问题

- `product_only` 任务是否完全跳过评论节点，还是把评论节点标记为 not requested？
