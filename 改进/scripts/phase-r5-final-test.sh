#!/bin/bash
# Phase R5 最终验收 - 完整45个URL测试

echo "=== Phase R5 Final Validation - 45 URLs ==="
echo "Start time: $(date)"
echo ""

URLS=(
    # Desktronic (升降桌)
    "https://desktronic.de/products/hohenverstellbarer-schreibtisch"
    "https://desktronic.de/products/homepro"

    # Ergotopia (升降桌)
    "https://www.ergotopia.de/ergonomie-shop/hoehenverstellbarer-schreibtisch/desktopia-pro-x"
    "https://www.ergotopia.de/ergonomie-shop/hoehenverstellbarer-schreibtisch/desktopia-one?productNumber=RGOONE-WE-160-80-EI-C&toggle=d2c#produktinfos"

    # DPJ Workspace (升降桌)
    "https://www.dpj-workspace.com/at/hoehenverstellbare-schreibtische/15577-hoehenverstellbarer-schreibtisch-standard.html"
    "https://www.dpj-workspace.com/be/ergonomische-bureaustoel/2747-bureaustoel-hag-capisco-8107.html"

    # Ergolutions (升降桌)
    "https://www.ergolutions.de/tische-tischgestelle/elektrisch-hoehenverstellbare-schreibtische/primus-schreibtisch"
    "https://www.ergolutions.de/tische-tischgestelle/tischgestelle/primus-schwerlast/primus-schwerlast-tischgestell"

    # Vernalspace (升降桌)
    "https://www.vernalspace.de/products/vernal-henverstellbarer-schreibtisch"
    "https://www.vernalspace.de/products/l-elektrisch-hoehenverstellbarer-eckschreibtisch"

    # Ikea (升降桌)
    "https://www.ikea.com/de/de/p/trotten-schreibtisch-sitz-steh-weiss-s99429578/"
    "https://www.ikea.com/de/de/p/mittzon-schreibtisch-sitz-steh-elektrisch-weiss-s59529966/"

    # Inwerk (升降桌)
    "https://www.inwerk-bueromoebel.de/buerotische/hoehenverstellbare-schreibtische/hoehenverstellbarer-schreibtisch-imperio-lift-q2-weiss"
    "https://www.inwerk-bueromoebel.de/alle-bueromoebel/buerotische/arbeitsplatz/hoehenverstellbare-schreibtische/12863/masterlift-flex-hoehenverstellbarer-schreibtisch-schwarz"

    # Musso (椅子)
    "https://musso.eu/products/musso-e600-se-ergonomic-office-women-chair"
    "https://musso.eu/products/musso-e80-muse-femmeposture-ergonomic-office-chair"

    # Desktronic (椅子)
    "https://desktronic.de/products/schreibtischstuhl-sit-pro"
    "https://desktronic.de/products/schreibtischstuhl-sit-one"

    # Ergotopia (椅子)
    "https://www.ergotopia.de/ergonomie-shop/gesund-sitzen/ergonomischer-buerostuhl/nextback-mit-kopfstuetze"
    "https://www.ergotopia.de/ergonomie-shop/gesund-sitzen/ergonomischer-buerostuhl/masterback"

    # SIHOO (椅子)
    "https://sihoooffice.de/en/products/doro-s300-ergonomischer-buerostuehle"
    "https://sihoooffice.de/en/products/doro-s100-ergonomischer-buerostuehle"

    # Clouvou (椅子)
    "https://www.clouvou.com/products/cleverseat"
    "https://www.clouvou.com/products/proseat"

    # Westwing (沙发)
    "https://www.westwing.de/modulares-ecksofa-lennon-105582.html"
    "https://www.westwing.de/cord-ecksofa-melva-4-sitzer-in-beige-133299.html"

    # Tikamoon (沙发)
    "https://www.tikamoon.de/art-sofa-aus-massives-palisanderholz-metric-2465.htm"
    "https://www.tikamoon.de/art-sofa-2-sitzer-woodnest-aus-massivem-eichenholz-und-leder-cheyenne-2617.htm"

    # SKLUM (沙发)
    "https://www.sklum.com/de/kaufen-3-sitzer-sofa/149837-3-sitzer-sofa-aus-grace-leinen-und-baumwolle.html?id_c=334316"
    "https://www.sklum.com/de/kaufen-3-sitzer-gartensofas/176185-uleno-3-sitzer-gartensofa-aus-akazienholz.html"

    # Livinda (沙发)
    "https://livinda.de/products/livinda%E2%84%A2-modulares-l-ecksofa-medium-sewilla-webstoff-rechts"
    "https://livinda.de/products/modulares-l-ecksofa-vento"

    # WalkingPad (走步机)
    "https://de.walkingpad.com/products/walkingpad-z1-klappbares-laufband-fur-schreibtisch"
    "https://de.walkingpad.com/products/walkingpad-a1-pro-klappbares-laufband-schreibtisch"

    # UREVO (走步机)
    "https://www.urevo.com/products/urevo-cyberpad-for-home-treadmill"
    "https://www.urevo.com/products/urevo-strol-2s-pro-treadmill"

    # CITYSPORTS (走步机)
    "https://www.city-sports.eu/products/citysports-foldable-walking-treadmill-cs-wp3"
    "https://www.city-sports.eu/products/citysports-elektrisches-laufband-klappbares-laufband-fur-zuhause-bis-12-km-h-mit-led-anzeige-app-und-360-tablet-holder-kompakte-walking-pad-fur-zuhause-und-buro-cs-wp9"

    # Fezibo (测试集)
    "https://fezibo.de/products/fezibo-brasa-elektrisch-hoehenverstellbarer-schreibtisch?variant1=42598848364723&variant2=42692299423923"
)

SUCCESS=0
FAILED=0
TOTAL=${#URLS[@]}

REPORT_FILE="D:/桌面/6.12/Phase-R5-Final-Test-Report.md"

echo "# Phase R5 最终验收测试报告" > $REPORT_FILE
echo "" >> $REPORT_FILE
echo "**执行时间**: $(date)" >> $REPORT_FILE
echo "**测试URL数**: $TOTAL" >> $REPORT_FILE
echo "" >> $REPORT_FILE
echo "## 详细结果" >> $REPORT_FILE
echo "" >> $REPORT_FILE
echo "| # | URL | 评论数 | 系统 | 方法 | 状态 |" >> $REPORT_FILE
echo "|---|-----|--------|------|------|------|" >> $REPORT_FILE

for i in "${!URLS[@]}"; do
    URL="${URLS[$i]}"
    NUM=$((i+1))

    echo "[$NUM/$TOTAL] Testing: ${URL:0:80}..."

    RESULT=$(curl -s -X POST http://127.0.0.1:8765/extract-reviews \
        -H "Content-Type: application/json" \
        -d "{\"product_url\": \"$URL\", \"review_limit\": 10}" \
        --max-time 90 2>&1)

    if [ $? -eq 0 ]; then
        COUNT=$(echo "$RESULT" | python -c "import sys,json; print(json.load(sys.stdin).get('comments_count', 0))" 2>/dev/null || echo "0")
        SYSTEM=$(echo "$RESULT" | python -c "import sys,json; print(json.load(sys.stdin).get('review_system', 'unknown'))" 2>/dev/null || echo "unknown")
        METHOD=$(echo "$RESULT" | python -c "import sys,json; print(json.load(sys.stdin).get('diagnostics', {}).get('extraction_method', 'api'))" 2>/dev/null || echo "N/A")

        if [ "$COUNT" -gt 0 ]; then
            SUCCESS=$((SUCCESS+1))
            STATUS="✅"
            echo "  ✅ $COUNT reviews ($SYSTEM)"
        else
            FAILED=$((FAILED+1))
            STATUS="❌"
            echo "  ❌ 0 reviews ($SYSTEM)"
        fi

        echo "| $NUM | ${URL:0:70}... | $COUNT | $SYSTEM | $METHOD | $STATUS |" >> $REPORT_FILE
    else
        FAILED=$((FAILED+1))
        echo "  ❌ Request failed"
        echo "| $NUM | ${URL:0:70}... | ERR | - | - | ❌ |" >> $REPORT_FILE
    fi

    sleep 2
done

SUCCESS_RATE=$(python -c "print(round($SUCCESS/$TOTAL*100, 1))" 2>/dev/null || echo "0.0")

echo "" >> $REPORT_FILE
echo "## 统计汇总" >> $REPORT_FILE
echo "" >> $REPORT_FILE
echo "- **总测试数**: $TOTAL" >> $REPORT_FILE
echo "- **成功数**: $SUCCESS" >> $REPORT_FILE
echo "- **失败数**: $FAILED" >> $REPORT_FILE
echo "- **成功率**: **${SUCCESS_RATE}%**" >> $REPORT_FILE
echo "" >> $REPORT_FILE

echo ""
echo "=== Test Complete ==="
echo "Success: $SUCCESS/$TOTAL (${SUCCESS_RATE}%)"
echo "Failed: $FAILED"
echo ""
echo "Report saved to: $REPORT_FILE"
