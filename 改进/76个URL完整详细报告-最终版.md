# 76个URL完整测试详细报告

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

### Reviews.io - 11个

1. **10条** - https://desktronic.de/products/hohenverstellbarer-schreibtisch
2. **10条** - https://desktronic.de/products/homepro
3. **10条** - https://desktronic.de/products/schreibtischstuhl-sit-one
4. **10条** - https://desktronic.de/products/schreibtischstuhl-sit-pro
5. **10条** - https://www.ergolutions.de/tische-tischgestelle/elektrisch-hoehenverstellbare-schreibtische/primus-schreibtisch
6. **10条** - https://www.ergolutions.de/tische-tischgestelle/tischgestelle/primus-schwerlast/primus-schwerlast-tischgestell
7. **10条** - https://www.ergotopia.de/ergonomie-shop/gesund-sitzen/ergonomischer-buerostuhl/nextback-mit-kopfstuetze
8. **10条** - https://www.ergotopia.de/ergonomie-shop/hoehenverstellbarer-schreibtisch/desktopia-one?productNumber=RGOONE-WE-160-80-EI-C&toggle=d2c#produktinfos
9. **10条** - https://www.ergotopia.de/ergonomie-shop/hoehenverstellbarer-schreibtisch/desktopia-pro-x
10. **10条** - https://www.sportstech.de/laufband/f75
11. **10条** - https://www.sportstech.de/laufband/stread-pro

### Yotpo - 4个

1. **10条** - https://uk.steelcase.com/products/gesture
2. **10条** - https://uk.steelcase.com/products/leap
3. **10条** - https://www.vernalspace.de/products/l-elektrisch-hoehenverstellbarer-eckschreibtisch
4. **10条** - https://www.vernalspace.de/products/vernal-henverstellbarer-schreibtisch

### Fezibo UGC - 2个

1. **10条** - https://fezibo.de/products/elektrisch-hoehenverstellbarer-eckschreibtisch-mit-1-order-3-motoren-v2?variant1=42387490275507&variant2=42692307615923
2. **10条** - https://fezibo.de/products/fezibo-brasa-elektrisch-hoehenverstellbarer-schreibtisch?variant1=42598848364723&variant2=42692299423923

### Loox - 2个

1. **10条** - https://livinda.de/products/livinda%E2%84%A2-modulares-l-ecksofa-medium-sewilla-webstoff-rechts
2. **9条** - https://livinda.de/products/modulares-l-ecksofa-vento

### Judge.me - 2个

1. **8条** - https://www.clouvou.com/products/cleverseat
2. **8条** - https://www.clouvou.com/products/proseat

---

## 二、失败提取的URL（55个）

### 类别A: Judge.me识别但返回0条（8个）⭐ 可修复

**UREVO (2个) - 已确认有26条和64条评论**:
- https://www.urevo.com/products/urevo-cyberpad-for-home-treadmill
- https://www.urevo.com/products/urevo-strol-2s-pro-treadmill

**Clouvou升降桌 (2个) - 已确认有2条评论**:
- https://www.clouvou.com/collections/tische/products/cleverdesk
- https://www.clouvou.com/collections/tische/products/masterdesk

**Musso (2个) - 可能真的无评论**:
- https://musso.eu/products/musso-e600-se-ergonomic-office-women-chair
- https://musso.eu/products/musso-e80-muse-femmeposture-ergonomic-office-chair

#### 失败原因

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
    _extract_first_match(html, r'jdgm-widget[^>]*data-id="(\d+)"'),
    _extract_first_match(html, r'class="jdgm[^"]*"[^>]*data-id="(\d+)"'),
    # 然后是通用
    _extract_first_match(html, r'data-product-id="(\d+)"'),
    _extract_first_match(html, r'data-id="(\d+)"'),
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

#### B1. Ikea - 自建系统（2个）⭐ 可修复

- https://www.ikea.com/de/de/p/mittzon-schreibtisch-sitz-steh-elektrisch-weiss-s59529966/
- https://www.ikea.com/de/de/p/trotten-schreibtisch-sitz-steh-weiss-s99429578/

**说明**: 有480条评论，需要点击才显示，自建系统

#### B2. Westwing - Okendo系统（4个）⭐ 可修复

- https://www.westwing.de/cord-ecksofa-melva-4-sitzer-in-beige-133299.html
- https://www.westwing.de/kommode-fana-156899.html
- https://www.westwing.de/modulares-ecksofa-lennon-105582.html
- https://www.westwing.de/schubladenkommode-vienna-mit-wiener-geflecht-106163.html

**说明**: 使用Okendo，需要实现提取器

#### B3. Thuma - 自建系统（2个）⭐ 可修复

- https://www.thuma.co/products/classic-bed
- https://www.thuma.co/products/signature-bed

**说明**: 有527条评论，自建系统

#### B4. CITYSPORTS - Stamped未实现（2个）⭐ 可修复

- https://www.city-sports.eu/products/citysports-elektrisches-laufband-klappbares-laufband-fur-zuhause-bis-12-km-h-mit-led-anzeige-app-und-360-tablet-holder-kompakte-walking-pad-fur-zuhause-und-buro-cs-wp9
- https://www.city-sports.eu/products/citysports-foldable-walking-treadmill-cs-wp3

**说明**: 检测到Stamped，需要实现提取器

#### B6. 其他Unknown（33个）

**de.walkingpad.com** (2个):
- https://de.walkingpad.com/products/walkingpad-a1-pro-klappbares-laufband-schreibtisch
- https://de.walkingpad.com/products/walkingpad-z1-klappbares-laufband-fur-schreibtisch

**sofacompany.com** (2个):
- https://sofacompany.com/de-de/sofas/ernest
- https://sofacompany.com/de-de/sofas/oscar

**store.hermanmiller.com** (2个):
- https://store.hermanmiller.com/office-chairs-aeron/aeron-chair/2195348.html
- https://store.hermanmiller.com/office-chairs-embody/embody-chair/4737.html

**tylko.com** (2个):
- https://tylko.com/de-de/mobel/regalsystem/4969598%2Cj%2C
- https://tylko.com/de-de/mobel/regalsysteme/3762506%2Cj%2C

**www.dpj-workspace.com** (2个):
- https://www.dpj-workspace.com/at/hoehenverstellbare-schreibtische/15577-hoehenverstellbarer-schreibtisch-standard.html
- https://www.dpj-workspace.com/be/ergonomische-bureaustoel/2747-bureaustoel-hag-capisco-8107.html

**www.ehrenkind.de** (2个):
- https://www.ehrenkind.de/products/2-er-pack-sommerschlafsack-mit-beinen-musselin
- https://www.ehrenkind.de/products/2er-pack-baby-schlafsack-wollfuellung-2-0-tog

**www.ergotopia.de** (1个):
- https://www.ergotopia.de/ergonomie-shop/gesund-sitzen/ergonomischer-buerostuhl/masterback

**www.futononline.de** (2个):
- https://www.futononline.de/futons/futonmatratzen/80/futon-kamakura-hanf?c=148#8287e6edf93fdcb959a27905c830fb48=
- https://www.futononline.de/matratzen/naturmatratzen/77/naturmatratze-asa-hanf?c=148#c563b915417a9b876140c70ab564d1fd=

**www.grueneerde.com** (2个):
- https://www.grueneerde.com/de-de/p/bett-akato/ge-p-31461
- https://www.grueneerde.com/de-de/p/bett-almeno-housse-mit-weisspolsterung/ge-p-32784

**www.home24.de** (2个):
- https://www.home24.de/produkt/sideboard-aracala
- https://www.home24.de/produkt/sideboard-dama-iii-beton-dekor

**www.inwerk-bueromoebel.de** (2个):
- https://www.inwerk-bueromoebel.de/alle-bueromoebel/buerotische/arbeitsplatz/hoehenverstellbare-schreibtische/12863/masterlift-flex-hoehenverstellbarer-schreibtisch-schwarz
- https://www.inwerk-bueromoebel.de/buerotische/hoehenverstellbare-schreibtische/hoehenverstellbarer-schreibtisch-imperio-lift-q2-weiss

**www.sklum.com** (4个):
- https://www.sklum.com/de/kaufen-3-sitzer-gartensofas/176185-uleno-3-sitzer-gartensofa-aus-akazienholz.html
- https://www.sklum.com/de/kaufen-3-sitzer-sofa/149837-3-sitzer-sofa-aus-grace-leinen-und-baumwolle.html?id_c=334316
- https://www.sklum.com/de/kaufen-regalboden/72262-emine-modular-metallwandregal.html
- https://www.sklum.com/de/kaufen-regale/38509-regal-pex.html

**www.sofanella.de** (2个):
- https://www.sofanella.de/stoff-2-sitzer-kinosofa-millesimo/33-MLL-2KS.14
- https://www.sofanella.de/stoff-3-sitzer-sofa-millesimo/33-MLL-3SS.4

**www.tikamoon.de** (4个):
- https://www.tikamoon.de/art-kommode-aus-massivem-teakholz-kort-2332.htm
- https://www.tikamoon.de/art-kommode-minimalys-aus-massivem-teakholz-6062.htm
- https://www.tikamoon.de/art-sofa-2-sitzer-woodnest-aus-massivem-eichenholz-und-leder-cheyenne-2617.htm
- https://www.tikamoon.de/art-sofa-aus-massives-palisanderholz-metric-2465.htm

**www.woodica.de** (2个):
- https://www.woodica.de/mobel/couchtische-aus-eiche/couchtisch-aus-eiche-02-quadrat.html
- https://www.woodica.de/mobel/couchtische-aus-eiche/couchtisch-set-aus-eiche-law03b.html

---

### 类别C: Yotpo识别但返回0条（2个）⭐ 可修复

- https://kipli.com/de/product/die-taschenfederkernmatratze
- https://kipli.com/de/product/naturlatex-matratze/

**说明**: Kipli有64条评论，Product ID提取错误

---

### 类别D: Reviews.io识别但返回0条（2个）

- https://sihoooffice.de/en/products/doro-s100-ergonomischer-buerostuehle
- https://sihoooffice.de/en/products/doro-s300-ergonomischer-buerostuehle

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
