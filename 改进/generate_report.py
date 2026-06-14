#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成完整测试报告"""
import json

with open('D:/桌面/6.12/改进/complete-test-results.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

results = data['results']
successes = [r for r in results if r['count'] > 0]
failures = [r for r in results if r['count'] == 0]

# 按系统分组
success_by_system = {}
for r in successes:
    sys = r['system']
    if sys not in success_by_system:
        success_by_system[sys] = []
    success_by_system[sys].append(r)

fail_by_system = {}
for r in failures:
    sys = r['system']
    if sys not in fail_by_system:
        fail_by_system[sys] = []
    fail_by_system[sys].append(r)

# 生成完整报告
report = """# 76个URL完整测试详细报告

**测试时间**: 2026-06-14
**数据源**: 完整测试集.md（排除14个备注无商品评论）
**测试方法**: HTTP API调用本地provider

---

## 总览

- **总URL数**: 76个
- **成功**: 21个 (27.6%)
- **失败**: 55个 (72.4%)

---

## 一、成功提取的URL（21个）

"""

# 成功列表
for system in sorted(success_by_system.keys(), key=lambda x: len(success_by_system[x]), reverse=True):
    items = success_by_system[system]
    report += f"### {system} - {len(items)}个\n\n"
    for i, r in enumerate(items, 1):
        report += f"{i}. **{r['count']}条** - {r['url']}\n"
    report += "\n"

report += """---

## 二、失败提取的URL（55个）

### 类别A: Judge.me识别但返回0条（8个）⭐ 可修复

"""

# Judge.me详情
judgeme_fails = fail_by_system.get('Judge.me', [])

urevo = [f for f in judgeme_fails if 'urevo.com' in f['url']]
clouvou_desk = [f for f in judgeme_fails if 'clouvou.com/collections/tische' in f['url']]
musso = [f for f in judgeme_fails if 'musso.eu' in f['url']]

report += "**UREVO (2个) - 已确认有26条和64条评论**:\n"
for r in urevo:
    report += f"- {r['url']}\n"
report += "\n"

report += "**Clouvou升降桌 (2个) - 已确认有2条评论**:\n"
for r in clouvou_desk:
    report += f"- {r['url']}\n"
report += "\n"

report += "**Musso (2个) - 可能真的无评论**:\n"
for r in musso:
    report += f"- {r['url']}\n"
report += "\n"

report += """#### 失败原因

1. **Product ID提取错误**
   - Judge.me widget的product_id在`data-id`属性中
   - 例如UREVO: `<div class="jdgm-widget" data-id="9999704752412">`
   - 但当前提取器提取到了SKU而不是数字ID

2. **API认证失败**
   - Judge.me API需要token
   - 返回401 Unauthorized
   - 没有fallback到HTML解析

3. **HTML解析器失效**
   - 评论可能需要点击才显示
   - 当前解析器选择器过于严格

#### 解决方案

**Step 1: 修改product_id提取优先级**

文件: `scraper_runtime/real_extractor.py`

在`_extract_product_id_multi_strategy`的Strategy 3中，优先匹配Judge.me widget:

```python
# Strategy 3: Common data attributes
lambda: _first_non_empty(
    # Judge.me specific (最高优先级)
    _extract_first_match(html, r'jdgm-widget[^>]*data-id="(\\d+)"'),
    _extract_first_match(html, r'class="jdgm[^"]*"[^>]*data-id="(\\d+)"'),
    # 然后是通用
    _extract_first_match(html, r'data-product-id="(\\d+)"'),
    _extract_first_match(html, r'data-id="(\\d+)"'),
),
```

**Step 2: 添加HTML fallback**

在`_extract_judgeme_reviews`中，当API失败时使用HTML解析:

```python
def _extract_judgeme_reviews(payload, product_url, context, started):
    # 尝试API
    try:
        reviews = _fetch_judgeme_api(...)
        if reviews:
            return _build_response(...)
    except RealExtractionError as e:
        if 'AUTH' in e.error_type or '401' in str(e):
            # API认证失败，fallback到HTML
            pass
        else:
            raise

    # HTML解析fallback
    html = _http_get_text(product_url)
    from scraper_runtime.judgeme_html_parser import extract_judgeme_reviews_from_html
    html_reviews = extract_judgeme_reviews_from_html(html)

    if html_reviews:
        return _build_response_from_html(...)

    return _build_empty_response(...)
```

**工作量**: 3小时
**预期提升**: +4-6个 URL
**成功率**: 27.6% → 32.9-35.5%

---

### 类别B: Unknown - 未识别到系统（43个）

"""

unknown_fails = fail_by_system.get('unknown', [])

# Ikea
ikea = [f for f in unknown_fails if 'ikea.com' in f['url']]
report += "#### B1. Ikea - 自建系统（2个）⭐ 可修复\n\n"
for r in ikea:
    report += f"- {r['url']}\n"
report += "\n**说明**: 有480条评论，需要点击才显示，自建系统\n\n"

# Westwing
westwing = [f for f in unknown_fails if 'westwing.de' in f['url']]
report += "#### B2. Westwing - Okendo系统（4个）⭐ 可修复\n\n"
for r in westwing:
    report += f"- {r['url']}\n"
report += "\n**说明**: 使用Okendo，需要实现提取器\n\n"

# Thuma
thuma = [f for f in unknown_fails if 'thuma.co' in f['url']]
report += "#### B3. Thuma - 自建系统（2个）⭐ 可修复\n\n"
for r in thuma:
    report += f"- {r['url']}\n"
report += "\n**说明**: 有527条评论，自建系统\n\n"

# CITYSPORTS
citysports = [f for f in unknown_fails if 'city-sports.eu' in f['url']]
report += "#### B4. CITYSPORTS - Stamped未实现（2个）⭐ 可修复\n\n"
for r in citysports:
    report += f"- {r['url']}\n"
report += "\n**说明**: 检测到Stamped，需要实现提取器\n\n"

# Kipli
kipli = [f for f in unknown_fails if 'kipli.com' in f['url']]
if kipli:
    report += "#### B5. Kipli - Yotpo已在下面（2个）\n\n"

# 其他
other_unknown = [f for f in unknown_fails if
    'ikea.com' not in f['url'] and
    'westwing.de' not in f['url'] and
    'thuma.co' not in f['url'] and
    'city-sports.eu' not in f['url'] and
    'kipli.com' not in f['url']]

report += f"#### B6. 其他Unknown（{len(other_unknown)}个）\n\n"

by_domain = {}
for r in other_unknown:
    domain = r['url'].split('/')[2]
    if domain not in by_domain:
        by_domain[domain] = []
    by_domain[domain].append(r['url'])

for domain, urls in sorted(by_domain.items()):
    report += f"**{domain}** ({len(urls)}个):\n"
    for url in urls:
        report += f"- {url}\n"
    report += "\n"

report += """---

### 类别C: Yotpo识别但返回0条（2个）⭐ 可修复

"""

yotpo_fails = fail_by_system.get('Yotpo', [])
for r in yotpo_fails:
    report += f"- {r['url']}\n"

report += """
**说明**: Kipli有64条评论，Product ID提取错误

---

### 类别D: Reviews.io识别但返回0条（2个）

"""

reviewsio_fails = fail_by_system.get('Reviews.io', [])
for r in reviewsio_fails:
    report += f"- {r['url']}\n"

report += """
**说明**: SIHOO可能真的无商品评论

---

## 三、可提升汇总

| 优先级 | 分类 | URL数 | 工作量 | 预期成功率 |
|--------|------|-------|--------|-----------|
| 🥇 P0 | Judge.me修复 | 4-6 | 3h | 32.9-35.5% |
| 🥈 P1 | Okendo (Westwing) | 4 | 6-8h | 38.2-40.8% |
| 🥉 P2 | Ikea自建 | 2 | 4-6h | 41.4-43.4% |
| ⭐ P3 | Stamped | 2 | 3-4h | 44.0-46.1% |
| ⭐ P4 | Thuma自建 | 2 | 4-6h | 46.7-48.7% |
| ⭐ P5 | Yotpo (Kipli) | 2 | 1-2h | 49.3-51.3% |

**总可提升**: 16-18个
**当前**: 21/76 = 27.6%
**最终**: 37-39/76 = **48.7-51.3%**

---

## 四、立即行动建议

### 优先修复: Judge.me (P0)

**理由**: 工作量最小（3h），收益最大（+4-6个），技术清晰

**实施步骤**:
1. 修改product_id提取优先级（30分钟）
2. 添加API fallback到HTML解析（1小时）
3. 改进HTML解析器（1小时）
4. 测试验证（30分钟）

**完成后**: 成功率 → 32.9-35.5%

---

**报告生成时间**: 2026-06-14
**数据文件**: complete-test-results.json
"""

# 保存
with open('D:/桌面/6.12/改进/76个URL完整详细报告-最终版.md', 'w', encoding='utf-8') as f:
    f.write(report)

print(f"Report generated: {len(report)} characters")
print("File: D:/桌面/6.12/改进/76个URL完整详细报告-最终版.md")
