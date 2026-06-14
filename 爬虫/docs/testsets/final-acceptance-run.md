# Final Acceptance Run

- Source main testset: `D:\桌面\6.12\完整测试集.md`
- Source derived testset: `D:\桌面\6.12\爬虫\docs\testsets\active-testset-derived.md`
- Rule: Do not edit the main testset. All results are recorded here.

## Batch Policy

- Batch A: Known product-and-reviews representative samples, at least one per major domain group.
- Batch B: Boundary samples, including no product reviews, company/brand reviews only, top-no-review/bottom-review, product-vs-brand separation.
- Batch C: Phase 10.3 continuation samples, including load more, pagination, iframe/popup/delayed-load risk where available from the derived testset.
- Batch D: Current hard-site regression seeds from `hard-site-rollout.md`.

## Selected Batch Table

| batch | row_id | category | domain | url | acceptance_mode | source_note | selection_reason | expected_risk |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | sheng-jiang-zhuo-desktronic:1 | 升降桌 | desktronic.de | https://desktronic.de/products/hohenverstellbarer-schreibtisch | product_and_reviews |  | representative desk product/review sample | external page/network or review mapping |
| A | sheng-jiang-zhuo-ergotopia:1 | 升降桌 | www.ergotopia.de | https://www.ergotopia.de/ergonomie-shop/hoehenverstellbarer-schreibtisch/desktopia-pro-x | product_and_reviews |  | representative desk product/review sample | dynamic reviews |
| A | sheng-jiang-zhuo-dpj-workspace:1 | 升降桌 | www.dpj-workspace.com | https://www.dpj-workspace.com/at/hoehenverstellbare-schreibtische/15577-hoehenverstellbarer-schreibtisch-standard.html | product_and_reviews |  | representative desk product/review sample | multi-locale product page |
| A | sheng-jiang-zhuo-vernalspace:1 | 升降桌 | www.vernalspace.de | https://www.vernalspace.de/products/vernal-henverstellbarer-schreibtisch | product_and_reviews |  | representative desk product/review sample | Shopify review widgets |
| A | sheng-jiang-zhuo-ikea:1 | 升降桌 | www.ikea.com | https://www.ikea.com/de/de/p/trotten-schreibtisch-sitz-steh-weiss-s99429578/ | product_and_reviews |  | large retailer desk sample | anti-bot or locale page |
| A | yi-zi-musso:1 | 椅子 | musso.eu | https://musso.eu/products/musso-e600-se-ergonomic-office-women-chair | product_and_reviews |  | representative chair product/review sample | Shopify review widgets |
| A | yi-zi-sihoo:1 | 椅子 | sihoooffice.de | https://sihoooffice.de/en/products/doro-s300-ergonomischer-buerostuehle | product_and_reviews |  | representative chair product/review sample | delayed review loading |
| A | yi-zi-clouvou:1 | 椅子 | www.clouvou.com | https://www.clouvou.com/products/cleverseat | product_and_reviews |  | representative chair product/review sample | Shopify review widgets |
| A | sha-fa-westwing:1 | 沙发 | www.westwing.de | https://www.westwing.de/modulares-ecksofa-lennon-105582.html | product_and_reviews |  | representative sofa product/review sample | anti-bot or structured data gaps |
| A | sha-fa-tikamoon:1 | 沙发 | www.tikamoon.de | https://www.tikamoon.de/art-sofa-aus-massives-palisanderholz-metric-2465.htm | product_and_reviews |  | representative sofa product/review sample | custom reviews or no visible widget |
| A | sha-fa-sklum:1 | 沙发 | www.sklum.com | https://www.sklum.com/de/kaufen-3-sitzer-sofa/149837-3-sitzer-sofa-aus-grace-leinen-und-baumwolle.html?id_c=334316 | product_and_reviews |  | representative sofa product/review sample | anti-bot or dynamic widget |
| A | zou-bu-ji-walkingpad:1 | 走步机 | de.walkingpad.com | https://de.walkingpad.com/products/walkingpad-z1-klappbares-laufband-fur-schreibtisch | product_and_reviews |  | representative walking-pad product/review sample | Shopify review widgets |
| C | zou-bu-ji-urevo:1 | 走步机 | www.urevo.com | https://www.urevo.com/products/urevo-cyberpad-for-home-treadmill | product_and_reviews | Loox 评论系统，真实页面可见 84 Reviews 和 load more continuation | hard-site continuation regression | load_more_failed / insufficient_full_crawl_evidence |
| A | zou-bu-ji-citysports:1 | 走步机 | www.city-sports.eu | https://www.city-sports.eu/products/citysports-foldable-walking-treadmill-cs-wp3 | product_and_reviews |  | representative walking-pad product/review sample | dynamic widget |
| A | chuang-thuma:1 | 床 | www.thuma.co | https://www.thuma.co/products/classic-bed | product_and_reviews |  | representative bed product/review sample | headless/browser access |
| A | chuang-kipli:1 | 床 | kipli.com | https://kipli.com/de/product/die-taschenfederkernmatratze | product_and_reviews |  | representative bed product/review sample | locale product data |
| A | chu-wu-home24:1 | 储物 | www.home24.de | https://www.home24.de/produkt/sideboard-aracala | product_and_reviews |  | representative storage product/review sample | anti-bot or structured data gaps |
| A | chu-wu-mustardmade:1 | 储物 | eu.mustardmade.com | https://eu.mustardmade.com/products/the-shorty-in-poppy | product_and_reviews |  | representative storage product/review sample | Shopify review widgets |
| A | chu-wu-tylko:1 | 储物 | tylko.com | https://tylko.com/de-de/mobel/regalsystem/4969598%2Cj%2C | product_and_reviews |  | representative storage product/review sample | SPA/dynamic product page |
| C | sheng-jiang-zhuo-fezibo:1 | 升降桌 | fezibo.de | https://fezibo.de/products/fezibo-brasa-elektrisch-hoehenverstellbarer-schreibtisch?variant1=42598848364723&variant2=42692299423923 | product_and_reviews | 网站最上面说无评论，实际最底下有评论 | continuation and bottom-review regression sample | delayed bottom reviews / pagination |
| C | sheng-jiang-zhuo-fezibo:2 | 升降桌 | fezibo.de | https://fezibo.de/products/elektrisch-hoehenverstellbarer-eckschreibtisch-mit-1-order-3-motoren-v2?variant1=42387490275507&variant2=42692307615923 | product_and_reviews | 网站最上面说无评论，实际最底下有评论 | second Fezibo continuation regression sample | delayed bottom reviews / pagination |
| B | chuang-karup:1 | 床 | karupdesign.com | https://karupdesign.com/en-us/products/japan-bed-carob-brown-full-size | product_only_boundary | 网站本身无商品评价 | no-product-review boundary; product endpoint is the core gate | no_product_reviews boundary |
| B | sha-fa-bolia:1 | 沙发 | www.bolia.com | https://www.bolia.com/de-de/produkte/orlando-sofa/ | product_only_boundary | 只有公司评价，无商品评价 | company-review-only boundary; product endpoint is the core gate | brand_reviews_only |
| B | chuang-futonwerk:1 | 床 | www.futonwerk.de | https://www.futonwerk.de/dw2.html | product_only_boundary | 网站本身无商品评论 | no-product-review boundary; product endpoint is the core gate | no_product_reviews boundary |
| B | sha-fa-kavehome:1 | 沙发 | kavehome.com | https://kavehome.com/de/de/p/ausziehbarer-outdoor-tisch-izola-aus-aluminium-mit-graphitfarbenem-finish-185-235-x-100-cm | product_only_boundary | 网站本身无商品评论 | no-product-review boundary; product endpoint is the core gate | no_product_reviews boundary |
| B | chuang-frohraum:1 | 床 | www.frohraum.de | https://www.frohraum.de/betten/b34-bett | product_only_boundary | 网站本身无商品评论 | no-product-review boundary; product endpoint is the core gate | no_product_reviews boundary |
| B | chu-wu-montana:1 | 储物 | www.montanafurniture.com | https://www.montanafurniture.com/de/paradigm-2-sitzer-sofa-mit-offener-seite-%E2%80%93rechts?product=par2or&upholstery=h764-hallingdal764 | product_only_boundary | 网站本身无商品评论 | no-product-review boundary; product endpoint is the core gate | no_product_reviews boundary |
| B | sha-fa-the-masie:1 | 沙发 | www.themasie.com | https://www.themasie.com/de/kaufen-barhocker/233009-esszimmerstuhl-mit-stoff-und-metallarmlehnen-stana.html?_gl=1*17wsmnm*_up*MQ..*_ga*MTY0NjQ0NzcxMi4xNzgxMjI4NjI4*_ga_B3XMBK9YJ6*czE3ODEyMjg2MjckbzEkZzAkdDE3ODEyMjg2ODQkajMkbDAkaDAkZF9BT3A5ZnlzTzk3NEdtX0dLNlhDczcyZTk1bmcwVy1uQ0E. | product_only_boundary | 网站本身无商品评价 | no-product-review boundary; product endpoint is the core gate | no_product_reviews boundary |
| B | woodica:1 | 储物 | www.woodica.de | https://www.woodica.de/mobel/couchtische-aus-eiche/couchtisch-aus-eiche-02-quadrat.html | product_and_reviews | 此网站既有商品评价又有品牌评价，你要区分开（不需要品牌评价） | product-vs-brand review separation sample | brand_reviews_only contamination |
| C | zou-bu-ji-sportstech:1 | 走步机 | www.sportstech.de | https://www.sportstech.de/laufband/stread-pro | product_and_reviews |  | continuation-risk walking-pad sample | dynamic reviews / delayed loading |
| C | sha-fa-sofacompany:1 | 沙发 | sofacompany.com | https://sofacompany.com/de-de/sofas/oscar | product_and_reviews |  | continuation-risk sofa sample | dynamic reviews / delayed loading |
| A | yi-zi-hermanmiller:1 | 椅子 | store.hermanmiller.com | https://store.hermanmiller.com/office-chairs-aeron/aeron-chair/2195348.html | product_and_reviews |  | major chair retailer product/review sample | anti-bot / structured data |
| A | yi-zi-steelcase:1 | 椅子 | uk.steelcase.com | https://uk.steelcase.com/products/leap | product_and_reviews |  | major chair retailer product/review sample | anti-bot / structured data |

## Run Table

| batch | row_id | url | acceptance_mode | task_id | task_result_status | product_endpoint_readable | reviews_required | captured_count | declared_count | target_reached | available_exhausted | full_crawl_reached | stop_reason | partial_reason | raw_error_count | failure_bucket | next_action |
| --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: | --- | --- | --- | --- | --- | ---: | --- | --- |
| A | sheng-jiang-zhuo-desktronic:1 | https://desktronic.de/products/hohenverstellbarer-schreibtisch | product_and_reviews | task-0003 | failed | true | true | 0 |  | False | False | False | analysis_not_ready | 页面请求或评论抓取超时，当前任务没有拿到稳定页面结果。 | 1 | page_unreachable | manual_open_url_and_inspect_network_or_anti_bot |
| A | sheng-jiang-zhuo-ergotopia:1 | https://www.ergotopia.de/ergonomie-shop/hoehenverstellbarer-schreibtisch/desktopia-pro-x | product_and_reviews | task-0004 | failed | true | true | 0 |  | False | False | False | analysis_not_ready | 已经识别到评论系统，但没有成功提取商品级配置参数。 | 1 | unknown_runtime_error | inspect_raw_errors_and_provider_logs |
| A | sheng-jiang-zhuo-dpj-workspace:1 | https://www.dpj-workspace.com/at/hoehenverstellbare-schreibtische/15577-hoehenverstellbarer-schreibtisch-standard.html | product_and_reviews | task-0005 | failed | true | true | 0 |  | False | False | False | analysis_not_ready | 已经识别到评论系统，但没有成功提取商品级配置参数。 | 1 | unknown_runtime_error | inspect_raw_errors_and_provider_logs |
| A | sheng-jiang-zhuo-vernalspace:1 | https://www.vernalspace.de/products/vernal-henverstellbarer-schreibtisch | product_and_reviews | task-0006 | failed | true | true | 0 |  | False | False | False | analysis_not_ready | 已经识别到评论系统，但没有成功提取商品级配置参数。 | 1 | unknown_runtime_error | inspect_raw_errors_and_provider_logs |
| A | sheng-jiang-zhuo-ikea:1 | https://www.ikea.com/de/de/p/trotten-schreibtisch-sitz-steh-weiss-s99429578/ | product_and_reviews | task-0007 | failed | true | true | 0 |  | False | False | False | analysis_not_ready | 已经识别到评论系统，但没有成功提取商品级配置参数。 | 1 | unknown_runtime_error | inspect_raw_errors_and_provider_logs |
| A | yi-zi-musso:1 | https://musso.eu/products/musso-e600-se-ergonomic-office-women-chair | product_and_reviews | task-0008 | failed | true | true | 0 |  | False | False | False | analysis_not_ready | 已经识别到评论系统，但没有成功提取商品级配置参数。 | 1 | unknown_runtime_error | inspect_raw_errors_and_provider_logs |
| A | yi-zi-sihoo:1 | https://sihoooffice.de/en/products/doro-s300-ergonomischer-buerostuehle | product_and_reviews | task-0009 | success_target_reached | true | true | 100 | 110 | True | False | False | target_reached | 用户目标已达到。 | 1 | product_mapping_failed | inspect_product_selectors_and_schema_evidence |
| A | yi-zi-clouvou:1 | https://www.clouvou.com/products/cleverseat | product_and_reviews | task-0010 | failed | true | true | 0 |  | False | False | False | analysis_not_ready | 已经识别到评论系统，但没有成功提取商品级配置参数。 | 1 | unknown_runtime_error | inspect_raw_errors_and_provider_logs |
| A | sha-fa-westwing:1 | https://www.westwing.de/modulares-ecksofa-lennon-105582.html | product_and_reviews | task-0011 | failed | true | true | 0 |  | False | False | False | analysis_not_ready | 已经识别到评论系统，但没有成功提取商品级配置参数。 | 1 | unknown_runtime_error | inspect_raw_errors_and_provider_logs |
| A | sha-fa-tikamoon:1 | https://www.tikamoon.de/art-sofa-aus-massives-palisanderholz-metric-2465.htm | product_and_reviews | task-0012 | failed | true | true | 0 |  | False | False | False | analysis_not_ready | 页面请求或评论抓取超时，当前任务没有拿到稳定页面结果。 | 1 | page_unreachable | manual_open_url_and_inspect_network_or_anti_bot |
| A | sha-fa-sklum:1 | https://www.sklum.com/de/kaufen-3-sitzer-sofa/149837-3-sitzer-sofa-aus-grace-leinen-und-baumwolle.html?id_c=334316 | product_and_reviews | task-0013 | failed | true | true | 0 |  | False | False | False | analysis_not_ready | 页面请求或评论抓取超时，当前任务没有拿到稳定页面结果。 | 1 | page_unreachable | manual_open_url_and_inspect_network_or_anti_bot |
| A | zou-bu-ji-walkingpad:1 | https://de.walkingpad.com/products/walkingpad-z1-klappbares-laufband-fur-schreibtisch | product_and_reviews | task-0014 | failed | true | true | 0 |  | False | False | False | analysis_not_ready | 页面请求或评论抓取超时，当前任务没有拿到稳定页面结果。 | 1 | page_unreachable | manual_open_url_and_inspect_network_or_anti_bot |
| C | zou-bu-ji-urevo:1 | https://www.urevo.com/products/urevo-cyberpad-for-home-treadmill | product_and_reviews | task-0015 | success_available_exhausted | true | true | 85 | 85 | False | True | True | site_visible_reviews_exhausted | 当前可见或可访问评论已穷尽。 | 1 | none | none |
| A | zou-bu-ji-citysports:1 | https://www.city-sports.eu/products/citysports-foldable-walking-treadmill-cs-wp3 | product_and_reviews | task-0016 | failed | true | true | 0 |  | False | False | False | analysis_not_ready | 已经识别到评论系统，但没有成功提取商品级配置参数。 | 1 | unknown_runtime_error | inspect_raw_errors_and_provider_logs |
| A | chuang-thuma:1 | https://www.thuma.co/products/classic-bed | product_and_reviews | task-0017 | failed | true | true | 0 |  | False | False | False | analysis_not_ready | 已经识别到评论系统，但没有成功提取商品级配置参数。 | 1 | unknown_runtime_error | inspect_raw_errors_and_provider_logs |
| A | chuang-kipli:1 | https://kipli.com/de/product/die-taschenfederkernmatratze | product_and_reviews | task-0018 | failed | true | true | 0 |  | False | False | False | analysis_not_ready | 已经识别到评论系统，但没有成功提取商品级配置参数。 | 1 | unknown_runtime_error | inspect_raw_errors_and_provider_logs |
| A | chu-wu-home24:1 | https://www.home24.de/produkt/sideboard-aracala | product_and_reviews | task-0019 | failed | true | true | 0 |  | False | False | False | analysis_not_ready | 页面请求或评论抓取超时，当前任务没有拿到稳定页面结果。 | 1 | page_unreachable | manual_open_url_and_inspect_network_or_anti_bot |
| A | chu-wu-mustardmade:1 | https://eu.mustardmade.com/products/the-shorty-in-poppy | product_and_reviews | task-0020 | failed | true | true | 0 |  | False | False | False | analysis_not_ready | 已经识别到评论系统，但没有成功提取商品级配置参数。 | 1 | unknown_runtime_error | inspect_raw_errors_and_provider_logs |
| A | chu-wu-tylko:1 | https://tylko.com/de-de/mobel/regalsystem/4969598%2Cj%2C | product_and_reviews | task-0021 | failed | true | true | 0 |  | False | False | False | analysis_not_ready | 页面请求或评论抓取超时，当前任务没有拿到稳定页面结果。 | 1 | page_unreachable | manual_open_url_and_inspect_network_or_anti_bot |
| C | sheng-jiang-zhuo-fezibo:1 | https://fezibo.de/products/fezibo-brasa-elektrisch-hoehenverstellbarer-schreibtisch?variant1=42598848364723&variant2=42692299423923 | product_and_reviews | task-0022 | success_available_exhausted | true | true | 59 | 59 | False | True | True | site_visible_reviews_exhausted | 当前可见或可访问评论已穷尽。 | 1 | none | none |
| C | sheng-jiang-zhuo-fezibo:2 | https://fezibo.de/products/elektrisch-hoehenverstellbarer-eckschreibtisch-mit-1-order-3-motoren-v2?variant1=42387490275507&variant2=42692307615923 | product_and_reviews | task-0023 | success_available_exhausted | true | true | 41 | 41 | False | True | True | site_visible_reviews_exhausted | 当前可见或可访问评论已穷尽。 | 1 | none | none |
| B | chuang-karup:1 | https://karupdesign.com/en-us/products/japan-bed-carob-brown-full-size | product_only_boundary | task-0024 | failed | true | false | 0 |  | False | False | False | analysis_not_ready | 已经识别到评论系统，但没有成功提取商品级配置参数。 | 1 | unknown_runtime_error | inspect_raw_errors_and_provider_logs |
| B | sha-fa-bolia:1 | https://www.bolia.com/de-de/produkte/orlando-sofa/ | product_only_boundary | task-0025 | failed | true | false | 0 |  | False | False | False | analysis_not_ready | 页面请求或评论抓取超时，当前任务没有拿到稳定页面结果。 | 1 | page_unreachable | manual_open_url_and_inspect_network_or_anti_bot |
| B | chuang-futonwerk:1 | https://www.futonwerk.de/dw2.html | product_only_boundary | task-0026 | failed | true | false | 0 |  | False | False | False | analysis_not_ready | 已经识别到评论系统，但没有成功提取商品级配置参数。 | 1 | unknown_runtime_error | inspect_raw_errors_and_provider_logs |
| B | sha-fa-kavehome:1 | https://kavehome.com/de/de/p/ausziehbarer-outdoor-tisch-izola-aus-aluminium-mit-graphitfarbenem-finish-185-235-x-100-cm | product_only_boundary | task-0027 | failed | true | false | 0 |  | False | False | False | analysis_not_ready | 页面请求或评论抓取超时，当前任务没有拿到稳定页面结果。 | 1 | page_unreachable | manual_open_url_and_inspect_network_or_anti_bot |
| B | chuang-frohraum:1 | https://www.frohraum.de/betten/b34-bett | product_only_boundary | task-0028 | failed | true | false | 0 |  | False | False | False | analysis_not_ready | 已经识别到评论系统，但没有成功提取商品级配置参数。 | 1 | unknown_runtime_error | inspect_raw_errors_and_provider_logs |
| B | chu-wu-montana:1 | https://www.montanafurniture.com/de/paradigm-2-sitzer-sofa-mit-offener-seite-%E2%80%93rechts?product=par2or&upholstery=h764-hallingdal764 | product_only_boundary | task-0029 | failed | true | false | 0 |  | False | False | False | analysis_not_ready | 已经识别到评论系统，但没有成功提取商品级配置参数。 | 1 | unknown_runtime_error | inspect_raw_errors_and_provider_logs |
| B | sha-fa-the-masie:1 | https://www.themasie.com/de/kaufen-barhocker/233009-esszimmerstuhl-mit-stoff-und-metallarmlehnen-stana.html?_gl=1*17wsmnm*_up*MQ..*_ga*MTY0NjQ0NzcxMi4xNzgxMjI4NjI4*_ga_B3XMBK9YJ6*czE3ODEyMjg2MjckbzEkZzAkdDE3ODEyMjg2ODQkajMkbDAkaDAkZF9BT3A5ZnlzTzk3NEdtX0dLNlhDczcyZTk1bmcwVy1uQ0E. | product_only_boundary | task-0030 | failed | true | false | 0 |  | False | False | False | analysis_not_ready | 已经识别到评论系统，但没有成功提取商品级配置参数。 | 1 | unknown_runtime_error | inspect_raw_errors_and_provider_logs |
| B | woodica:1 | https://www.woodica.de/mobel/couchtische-aus-eiche/couchtisch-aus-eiche-02-quadrat.html | product_and_reviews | task-0031 | failed | true | true | 0 |  | False | False | False | analysis_not_ready | 已经识别到评论系统，但没有成功提取商品级配置参数。 | 1 | unknown_runtime_error | inspect_raw_errors_and_provider_logs |
| C | zou-bu-ji-sportstech:1 | https://www.sportstech.de/laufband/stread-pro | product_and_reviews | task-0032 | failed | true | true | 0 |  | False | False | False | analysis_not_ready | 已经识别到评论系统，但没有成功提取商品级配置参数。 | 1 | unknown_runtime_error | inspect_raw_errors_and_provider_logs |
| C | sha-fa-sofacompany:1 | https://sofacompany.com/de-de/sofas/oscar | product_and_reviews | task-0033 | failed | true | true | 0 |  | False | False | False | analysis_not_ready | 已经识别到评论系统，但没有成功提取商品级配置参数。 | 1 | unknown_runtime_error | inspect_raw_errors_and_provider_logs |
| A | yi-zi-hermanmiller:1 | https://store.hermanmiller.com/office-chairs-aeron/aeron-chair/2195348.html | product_and_reviews | task-0034 | failed | true | true | 0 |  | False | False | False | analysis_not_ready | 页面请求或评论抓取超时，当前任务没有拿到稳定页面结果。 | 1 | page_unreachable | manual_open_url_and_inspect_network_or_anti_bot |
| A | yi-zi-steelcase:1 | https://uk.steelcase.com/products/leap | product_and_reviews | task-0035 | failed | true | true | 0 |  | False | False | False | analysis_not_ready | 已经识别到评论系统，但没有成功提取商品级配置参数。 | 1 | unknown_runtime_error | inspect_raw_errors_and_provider_logs |


## Summary

- Total URLs: 33
- success_target_reached: 1
- success_available_exhausted: 3
- no_product_reviews: 0
- partial_blocked: 0
- failed: 29
- Product snapshot readable: 33
- Reviews endpoint readable: 26
- Product-only boundary URLs: 7
- Product-only boundary product endpoint readable: 7
- Product-only boundary incorrectly failed due to zero reviews: 0
- Raw errors available for failed/partial tasks: 29
- Full-crawl claims with auditable evidence: 3
- Full-crawl claims without auditable evidence: 0
