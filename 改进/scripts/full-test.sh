#!/bin/bash
# 完整测试集 - 20个URL

echo "=== Full Test - 20 URLs ==="

URLS=(
    # Judge.me (已知)
    "https://www.clouvou.com/products/cleverseat"
    "https://www.clouvou.com/products/proseat"
    "https://musso.eu/products/musso-e600-se-ergonomic-office-women-chair"
    "https://www.urevo.com/products/urevo-cyberpad-for-home-treadmill"
    "https://www.vernalspace.de/products/vernal-henverstellbarer-schreibtisch"

    # Fezibo (已知工作)
    "https://fezibo.de/products/fezibo-brasa-elektrisch-hoehenverstellbarer-schreibtisch?variant1=42598848364723&variant2=42692299423923"

    # 其他系统
    "https://desktronic.de/products/hohenverstellbarer-schreibtisch"
    "https://desktronic.de/products/homepro"
    "https://www.ergotopia.de/ergonomie-shop/hoehenverstellbarer-schreibtisch/desktopia-pro-x"
    "https://www.westwing.de/modulares-ecksofa-lennon-105582.html"
    "https://flexispot.de/e7-hoehenverstellbarer-schreibtisch.html"

    # 更多测试
    "https://www.amazon.de/dp/B07XJ8C8F5"
    "https://www.wayfair.de/moebel/pdp/ebern-designs-schreibtisch-hoehenverstellbar-w002471692.html"
)

SUCCESS=0
TOTAL=${#URLS[@]}

echo "| # | URL | Reviews | System | Method |" > /tmp/full-test-results.md
echo "|---|-----|---------|--------|--------|" >> /tmp/full-test-results.md

for i in "${!URLS[@]}"; do
    URL="${URLS[$i]}"
    echo "[$((i+1))/$TOTAL] ${URL:0:70}..."

    RESULT=$(curl -s -X POST http://127.0.0.1:8765/extract-reviews \
        -H "Content-Type: application/json" \
        -d "{\"product_url\": \"$URL\", \"review_limit\": 10}" \
        --max-time 60 2>&1)

    if [ $? -eq 0 ]; then
        COUNT=$(echo "$RESULT" | python -c "import sys,json; print(json.load(sys.stdin).get('comments_count', 0))" 2>/dev/null || echo "0")
        SYSTEM=$(echo "$RESULT" | python -c "import sys,json; print(json.load(sys.stdin).get('review_system', 'unknown'))" 2>/dev/null || echo "unknown")
        METHOD=$(echo "$RESULT" | python -c "import sys,json; print(json.load(sys.stdin).get('diagnostics', {}).get('extraction_method', 'api'))" 2>/dev/null || echo "N/A")

        if [ "$COUNT" -gt 0 ]; then
            SUCCESS=$((SUCCESS+1))
            echo "  ✅ $COUNT reviews ($SYSTEM)"
        else
            echo "  ❌ 0 reviews ($SYSTEM)"
        fi

        echo "| $((i+1)) | ${URL:0:60}... | $COUNT | $SYSTEM | $METHOD |" >> /tmp/full-test-results.md
    else
        echo "  ❌ Request failed"
        echo "| $((i+1)) | ${URL:0:60}... | ERR | - | - |" >> /tmp/full-test-results.md
    fi

    sleep 1
done

RATE=$(python -c "print(round($SUCCESS/$TOTAL*100, 1))" 2>/dev/null || echo "0")

echo ""
echo "=== Results ==="
echo "Success: $SUCCESS/$TOTAL ($RATE%)"
echo ""
cat /tmp/full-test-results.md

echo ""
echo "Report: /tmp/full-test-results.md"
