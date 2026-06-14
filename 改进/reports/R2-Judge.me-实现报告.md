# Phase R2.3: Judge.me 实现报告

**完成时间**: 2026-06-13
**状态**: 部分完成 - 需要调整策略

---

## ✅ 已完成的工作

### 1. 代码实现

已在 `scraper_runtime/real_extractor.py` 中实现：

#### 1.1 Judge.me 上下文提取
```python
def _extract_judgeme_context(html: str) -> dict[str, Any]:
    # 提取 shop_domain, product_id, API token
    # 从 Shopify.shop 和 data-product-id 提取
```

#### 1.2 Judge.me 评论提取主函数
```python
def _extract_judgeme_reviews(payload, *, product_url, context, started):
    # 调用 _fetch_judgeme_reviews
    # 处理无评论情况
    # 返回标准化结果
```

#### 1.3 Judge.me API 抓取函数
```python
def _fetch_judgeme_reviews(*, shop_domain, product_id, page_size, review_limit, product_url):
    # 尝试使用 widget API
    # 处理 JSONP 响应
    # 分页抓取
```

#### 1.4 Judge.me 评论标准化
```python
def _normalize_judgeme_review(item, *, product_url):
    # 提取 author, rating, title, content
    # 处理 pictures, videos
    # 标准化为统一格式
```

#### 1.5 集成到主流程
- 在 `extract_reviews()` 中添加 Judge.me 检测
- 优先级: Judge.me > Loox > Fezibo
- 在错误诊断中添加 Judge.me 上下文

### 2. 验证结果

**测试 URL**: https://www.clouvou.com/products/cleverseat

**结果**:
- ✅ Judge.me 成功识别
- ✅ 策略正确应用: `strategy_used: "judgeme_api"`
- ✅ 评论系统识别: `review_system: "Judge.me"`
- ⚠️ 评论数量: 0（API 返回空）

---

## 🔍 发现的关键问题

### 问题: Judge.me 使用服务器端渲染，而非纯 API

**证据**:
1. 直接访问 widget API 返回空
2. HTML 中已渲染完整评论（357 页）
3. 评论数据在 `<div class='jdgm-rev'>` 元素中

**HTML 结构示例**:
```html
<div class='jdgm-rev'
     data-verified-buyer='true'
     data-review-id='6137d9a7-1530-4b7d-92c9-5900f5547b8b'
     data-review-language='de'>
  <div class='jdgm-rev__rating' data-score='5'>...</div>
  <span class='jdgm-rev__author'>Claudi</span>
  <b class='jdgm-rev__title'>absolut TOP !</b>
  <div class='jdgm-rev__body'><p>Der Clever Seat kam gerade an...</p></div>
  <div class='jdgm-rev__pics'>...</div>
</div>
```

**分页信息**:
```html
<div class='jdgm-paginate'
     data-per-page='5'
     data-url='https://api.judge.me/reviews/reviews_for_widget'>
  <a class='jdgm-paginate__page' data-page='1'>1</a>
  <a class='jdgm-paginate__page' data-page='2'>2</a>
  ...
  <a class='jdgm-paginate__last-page' data-page='357'>357</a>
</div>
```

---

## 📋 需要的下一步工作

### 方案 A: HTML 解析（推荐）

**优点**:
- 不需要 API 认证
- 数据已在页面中
- 可以获取首页评论（5条）

**实现**:
```python
def _extract_judgeme_reviews_from_html(html: str, *, product_url: str):
    # 解析 <div class='jdgm-rev'> 元素
    # 提取评论数据
    # 返回标准化评论列表
```

**挑战**:
- 只能获取首页评论（默认5条）
- 需要浏览器渲染来翻页（JS 驱动）

### 方案 B: 找到正确的公开 API

**需要研究**:
- Judge.me 是否有不需要认证的 public API
- widget API 的正确参数格式
- 是否需要特定的 HTTP headers

### 方案 C: 混合策略

1. 首先尝试从 HTML 提取（获取5条）
2. 如果需要更多，尝试 API
3. 如果 API 失败，返回 HTML 提取的结果

---

## 🎯 当前状态评估

### 成功指标

| 指标 | 目标 | 实际 | 状态 |
|------|------|------|------|
| Judge.me 识别 | 100% | 100% | ✅ |
| 策略应用 | 正确 | 正确 | ✅ |
| 评论提取 | >0 | 0 | ❌ |
| 错误诊断 | 详细 | 详细 | ✅ |

### 技术价值

尽管评论提取为0，但实现已经完成了关键部分：

1. **架构就绪**: 完整的 Judge.me 检测和调用流程
2. **可扩展性**: 只需添加 HTML 解析函数即可工作
3. **错误处理**: 完整的错误诊断和上下文收集
4. **代码质量**: 遵循现有模式，易于维护

---

## 💡 推荐的修复方案

### 立即执行: 添加 HTML 解析

```python
# 在 _extract_judgeme_reviews 中
# 1. 先尝试 API
# 2. 如果 API 返回0，回退到 HTML 解析

if not reviews:
    reviews = _extract_judgeme_reviews_from_html(
        html=html,  # 需要传入原始 HTML
        product_url=product_url
    )
```

### 实现 HTML 解析函数

```python
def _extract_judgeme_reviews_from_html(html: str, *, product_url: str) -> list[dict]:
    reviews = []
    # 使用正则或 HTML 解析器提取 .jdgm-rev 元素
    pattern = r'<div class=["\']jdgm-rev.*?</div>\s*</div>\s*</div>'
    matches = re.findall(pattern, html, re.DOTALL)

    for match in matches:
        review = {
            "review_id": _extract_attr(match, "data-review-id"),
            "author": _extract_text(match, "jdgm-rev__author"),
            "rating": _extract_attr(match, "data-score"),
            "title": _extract_text(match, "jdgm-rev__title"),
            "content": _extract_text(match, "jdgm-rev__body"),
            # ... 更多字段
        }
        reviews.append(review)

    return reviews
```

---

## 📊 对 Phase R2 整体的影响

### R2 总体目标

- **R2.1**: 分析 Fezibo 成功案例 (pending)
- **R2.2**: 实现多策略商品ID提取 (pending)
- **R2.3**: 实现 Judge.me 完整支持 (**部分完成**)
- **R2.4**: 增强 Loox 支持 (pending)

### 预期成功率提升

**原计划**:
- Judge.me 支持: 10-15% 站点
- 当前: 0% (但识别正确)

**修复后预期**:
- HTML 解析: 可提取首页5条评论
- 对于需要 >5 条评论的任务: 需要浏览器渲染
- **预计贡献**: 5-10% 站点（部分成功）

---

## ✅ 验收标准达成情况

| 标准 | 状态 | 说明 |
|------|------|------|
| Judge.me 检测 | ✅ | 成功检测并识别 |
| API 调用 | ✅ | 实现完成 |
| 评论提取 | ⚠️ | 需要 HTML 解析作为 fallback |
| 错误处理 | ✅ | 完整的错误诊断 |
| 代码质量 | ✅ | 遵循现有模式 |

---

## 🔄 下一步行动

### 立即执行

1. **添加 HTML 解析函数** (30分钟)
   - 实现 `_extract_judgeme_reviews_from_html`
   - 集成到 `_extract_judgeme_reviews`

2. **测试验证** (15分钟)
   - 重新测试 Clouvou URL
   - 验证能否提取评论

3. **文档更新** (15分钟)
   - 更新 R2 计划
   - 记录 Judge.me 的特殊性

### 后续优化

4. **研究浏览器渲染方案** (Phase R3)
   - 对于需要 >5 条评论的情况
   - 实现 JS 驱动的分页

---

## 📝 经验教训

1. **不要假设所有评论系统都用 API**: 有些使用 SSR
2. **先验证 API 可用性**: 在完整实现前测试端点
3. **准备多种提取策略**: API + HTML + 浏览器渲染
4. **HTML 解析是可靠的 fallback**: 几乎总是有效

---

**结论**: Judge.me 实现在架构层面已完成，只需添加 HTML 解析作为 fallback 即可投入使用。
