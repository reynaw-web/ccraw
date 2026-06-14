#!/bin/bash
# Phase R5 完整84个URL测试

echo "=== Phase R5 Complete Test - 84 URLs ==="
echo "Start: $(date)"

URLS=(
    # 1. Desktronic (升降桌)
    "https://desktronic.de/products/hohenverstellbarer-schreibtisch"
    "https://desktronic.de/products/homepro"

    # 2. Ergotopia (升降桌)
    "https://www.ergotopia.de/ergonomie-shop/hoehenverstellbarer-schreibtisch/desktopia-pro-x"
    "https://www.ergotopia.de/ergonomie-shop/hoehenverstellbarer-schreibtisch/desktopia-one?productNumber=RGOONE-WE-160-80-EI-C&toggle=d2c#produktinfos"

    # 3. DPJ Workspace (升降桌)
    "https://www.dpj-workspace.com/at/hoehenverstellbare-schreibtische/15577-hoehenverstellbarer-schreibtisch-standard.html"
    "https://www.dpj-workspace.com/be/ergonomische-bureaustoel/2747-bureaustoel-hag-capisco-8107.html"

    # 4. Ergolutions (升降桌)
    "https://www.ergolutions.de/tische-tischgestelle/elektrisch-hoehenverstellbare-schreibtische/primus-schreibtisch"
    "https://www.ergolutions.de/tische-tischgestelle/tischgestelle/primus-schwerlast/primus-schwerlast-tischgestell"

    # 5. Vernalspace (升降桌)
    "https://www.vernalspace.de/products/vernal-henverstellbarer-schreibtisch"
    "https://www.vernalspace.de/products/l-elektrisch-hoehenverstellbarer-eckschreibtisch"

    # 6. Ikea (升降桌)
    "https://www.ikea.com/de/de/p/trotten-schreibtisch-sitz-steh-weiss-s99429578/"
    "https://www.ikea.com/de/de/p/mittzon-schreibtisch-sitz-steh-elektrisch-weiss-s59529966/"

    # 7. Inwerk (升降桌)
    "https://www.inwerk-bueromoebel.de/buerotische/hoehenverstellbare-schreibtische/hoehenverstellbarer-schreibtisch-imperio-lift-q2-weiss"
    "https://www.inwerk-bueromoebel.de/alle-bueromoebel/buerotische/arbeitsplatz/hoehenverstellbare-schreibtische/12863/masterlift-flex-hoehenverstellbarer-schreibtisch-schwarz"

    # 8. Musso (椅子)
    "https://musso.eu/products/musso-e600-se-ergonomic-office-women-chair"
    "https://musso.eu/products/musso-e80-muse-femmeposture-ergonomic-office-chair"

    # 9. Desktronic (椅子)
    "https://desktronic.de/products/schreibtischstuhl-sit-pro"
    "https://desktronic.de/products/schreibtischstuhl-sit-one"

    # 10. Ergotopia (椅子)
    "https://www.ergotopia.de/ergonomie-shop/gesund-sitzen/ergonomischer-buerostuhl/nextback-mit-kopfstuetze"
    "https://www.ergotopia.de/ergonomie-shop/gesund-sitzen/ergonomischer-buerostuhl/masterback"

    # 11. SIHOO (椅子)
    "https://sihoooffice.de/en/products/doro-s300-ergonomischer-buerostuehle"
    "https://sihoooffice.de/en/products/doro-s100-ergonomischer-buerostuehle"

    # 12. Clouvou (椅子)
    "https://www.clouvou.com/products/cleverseat"
    "https://www.clouvou.com/products/proseat"

    # 13. Westwing (沙发)
    "https://www.westwing.de/modulares-ecksofa-lennon-105582.html"
    "https://www.westwing.de/cord-ecksofa-melva-4-sitzer-in-beige-133299.html"

    # 14. Tikamoon (沙发)
    "https://www.tikamoon.de/art-sofa-aus-massives-palisanderholz-metric-2465.htm"
    "https://www.tikamoon.de/art-sofa-2-sitzer-woodnest-aus-massivem-eichenholz-und-leder-cheyenne-2617.htm"

    # 15. SKLUM (沙发)
    "https://www.sklum.com/de/kaufen-3-sitzer-sofa/149837-3-sitzer-sofa-aus-grace-leinen-und-baumwolle.html?id_c=334316"
    "https://www.sklum.com/de/kaufen-3-sitzer-gartensofas/176185-uleno-3-sitzer-gartensofa-aus-akazienholz.html"

    # 16. Livinda (沙发)
    "https://livinda.de/products/livinda%E2%84%A2-modulares-l-ecksofa-medium-sewilla-webstoff-rechts"
    "https://livinda.de/products/modulares-l-ecksofa-vento"

    # 17. WalkingPad (走步机)
    "https://de.walkingpad.com/products/walkingpad-z1-klappbares-laufband-fur-schreibtisch"
    "https://de.walkingpad.com/products/walkingpad-a1-pro-klappbares-laufband-schreibtisch"

    # 18. UREVO (走步机)
    "https://www.urevo.com/products/urevo-cyberpad-for-home-treadmill"
    "https://www.urevo.com/products/urevo-strol-2s-pro-treadmill"

    # 19. CITYSPORTS (走步机)
    "https://www.city-sports.eu/products/citysports-foldable-walking-treadmill-cs-wp3"
    "https://www.city-sports.eu/products/citysports-elektrisches-laufband-klappbares-laufband-fur-zuhause-bis-12-km-h-mit-led-anzeige-app-und-360-tablet-holder-kompakte-walking-pad-fur-zuhause-und-buro-cs-wp9"

    # 20. Thuma (床)
    "https://www.thuma.co/products/classic-bed"
    "https://www.thuma.co/products/signature-bed"

    # 21. Kipli (床)
    "https://kipli.com/de/product/die-taschenfederkernmatratze"
    "https://kipli.com/de/product/naturlatex-matratze/"

    # 22. ehrenkind (床)
    "https://www.ehrenkind.de/products/2er-pack-baby-schlafsack-wollfuellung-2-0-tog"
    "https://www.ehrenkind.de/products/2-er-pack-sommerschlafsack-mit-beinen-musselin"

    # 23. home24 (储物)
    "https://www.home24.de/produkt/sideboard-aracala"
    "https://www.home24.de/produkt/sideboard-dama-iii-beton-dekor"

    # 24. mustardmade (储物)
    "https://eu.mustardmade.com/products/the-shorty-in-poppy"
    "https://eu.mustardmade.com/products/the-midi-in-blush"

    # 25. SKLUM (储物)
    "https://www.sklum.com/de/kaufen-regale/38509-regal-pex.html"
    "https://www.sklum.com/de/kaufen-regalboden/72262-emine-modular-metallwandregal.html"

    # 26. tikamoon (储物)
    "https://www.tikamoon.de/art-kommode-minimalys-aus-massivem-teakholz-6062.htm"
    "https://www.tikamoon.de/art-kommode-aus-massivem-teakholz-kort-2332.htm"

    # 27. Tylko (储物)
    "https://tylko.com/de-de/mobel/regalsystem/4969598%2Cj%2C"
    "https://tylko.com/de-de/mobel/regalsysteme/3762506%2Cj%2C"

    # 28. Westwing (储物)
    "https://www.westwing.de/schubladenkommode-vienna-mit-wiener-geflecht-106163.html"
    "https://www.westwing.de/kommode-fana-156899.html"

    # 29. Clouvou (升降桌)
    "https://www.clouvou.com/collections/tische/products/cleverdesk"
    "https://www.clouvou.com/collections/tische/products/masterdesk"

    # 30. Herman Miller (椅子)
    "https://store.hermanmiller.com/office-chairs-aeron/aeron-chair/2195348.html"
    "https://store.hermanmiller.com/office-chairs-embody/embody-chair/4737.html"

    # 31. Steelcase (椅子)
    "https://uk.steelcase.com/products/leap"
    "https://uk.steelcase.com/products/gesture"

    # 32. Sofacompany (沙发)
    "https://sofacompany.com/de-de/sofas/oscar"
    "https://sofacompany.com/de-de/sofas/ernest"

    # 33. Karup (床) - 备注无评论
    "https://karupdesign.com/en-us/products/japan-bed-carob-brown-full-size"

    # 34. Bolia (沙发) - 备注无商品评论
    "https://www.bolia.com/de-de/produkte/orlando-sofa/"
    "https://www.bolia.com/de-de/produkte/copenhagen-sofa/"

    # 35. Sportstech (走步机)
    "https://www.sportstech.de/laufband/stread-pro"
    "https://www.sportstech.de/laufband/f75"

    # 36. The Masie (沙发) - 备注无评论
    "https://www.themasie.com/de/kaufen-barhocker/233009-esszimmerstuhl-mit-stoff-und-metallarmlehnen-stana.html"

    # 37. Grüne Erde (床)
    "https://www.grueneerde.com/de-de/p/bett-almeno-housse-mit-weisspolsterung/ge-p-32784"
    "https://www.grueneerde.com/de-de/p/bett-akato/ge-p-31461"

    # 38. Futonwerk (床) - 备注无评论
    "https://www.futonwerk.de/dw2.html"
    "https://www.futonwerk.de/dw5.html"

    # 39. Fezibo (升降桌)
    "https://fezibo.de/products/fezibo-brasa-elektrisch-hoehenverstellbarer-schreibtisch?variant1=42598848364723&variant2=42692299423923"
    "https://fezibo.de/products/elektrisch-hoehenverstellbarer-eckschreibtisch-mit-1-order-3-motoren-v2?variant1=42387490275507&variant2=42692307615923"

    # 40. Kavehome (沙发) - 备注无评论
    "https://kavehome.com/de/de/p/ausziehbarer-outdoor-tisch-izola-aus-aluminium-mit-graphitfarbenem-finish-185-235-x-100-cm"

    # 41. Frohraum (床) - 备注无评论
    "https://www.frohraum.de/betten/b34-bett"

    # 42. Sofanella (储物)
    "https://www.sofanella.de/stoff-2-sitzer-kinosofa-millesimo/33-MLL-2KS.14"
    "https://www.sofanella.de/stoff-3-sitzer-sofa-millesimo/33-MLL-3SS.4"

    # 43. Montana (储物) - 备注无评论
    "https://www.montanafurniture.com/de/paradigm-2-sitzer-sofa-mit-offener-seite-%E2%80%93rechts?product=par2or&upholstery=h764-hallingdal764"

    # 44. futon online
    "https://www.futononline.de/futons/futonmatratzen/80/futon-kamakura-hanf?c=148"
    "https://www.futononline.de/matratzen/naturmatratzen/77/naturmatratze-asa-hanf?c=148"

    # 45. Woodica - 需区分商品评论和品牌评论
    "https://www.woodica.de/mobel/couchtische-aus-eiche/couchtisch-aus-eiche-02-quadrat.html"
    "https://www.woodica.de/mobel/couchtische-aus-eiche/couchtisch-set-aus-eiche-law03b.html"
)

SUCCESS=0
TOTAL=${#URLS[@]}
REPORT="D:/桌面/6.12/Phase-R5-Complete-84-URLs-Report.md"

echo "# Phase R5 完整84个URL测试报告" > $REPORT
echo "" >> $REPORT
echo "**执行时间**: $(date)" >> $REPORT
echo "**测试URL数**: $TOTAL" >> $REPORT
echo "" >> $REPORT
echo "| # | URL | 评论数 | 系统 | 状态 |" >> $REPORT
echo "|---|-----|--------|------|------|" >> $REPORT

for i in "${!URLS[@]}"; do
    URL="${URLS[$i]}"
    NUM=$((i+1))

    echo "[$NUM/$TOTAL] ${URL:0:70}..."

    RESULT=$(curl -s -X POST http://127.0.0.1:8765/extract-reviews \
        -H "Content-Type: application/json" \
        -d "{\"product_url\": \"$URL\", \"review_limit\": 10}" \
        --max-time 90 2>&1)

    if [ $? -eq 0 ]; then
        COUNT=$(echo "$RESULT" | python -c "import sys,json; print(json.load(sys.stdin).get('comments_count', 0))" 2>/dev/null || echo "0")
        SYSTEM=$(echo "$RESULT" | python -c "import sys,json; print(json.load(sys.stdin).get('review_system', 'unknown'))" 2>/dev/null || echo "unknown")

        if [ "$COUNT" -gt 0 ]; then
            SUCCESS=$((SUCCESS+1))
            echo "  ✅ $COUNT ($SYSTEM)"
            STATUS="✅"
        else
            echo "  ❌ 0 ($SYSTEM)"
            STATUS="❌"
        fi

        echo "| $NUM | ${URL:0:60}... | $COUNT | $SYSTEM | $STATUS |" >> $REPORT
    else
        echo "  ❌ ERR"
        echo "| $NUM | ${URL:0:60}... | ERR | - | ❌ |" >> $REPORT
    fi

    sleep 2
done

RATE=$(python -c "print(round($SUCCESS/$TOTAL*100, 1))")

echo "" >> $REPORT
echo "## 统计" >> $REPORT
echo "- 总数: $TOTAL" >> $REPORT
echo "- 成功: $SUCCESS" >> $REPORT
echo "- 成功率: **${RATE}%**" >> $REPORT

echo ""
echo "=== Complete ==="
echo "Success: $SUCCESS/$TOTAL ($RATE%)"
echo "Report: $REPORT"
