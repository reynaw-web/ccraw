#!/bin/bash
# 扩展测试 - 10个URL

echo "=== Extended Test - 10 URLs ==="

URLS=(
    "https://www.clouvou.com/products/cleverseat"
    "https://www.clouvou.com/products/proseat"
    "https://musso.eu/products/musso-e600-se-ergonomic-office-women-chair"
    "https://fezibo.de/products/fezibo-brasa-elektrisch-hoehenverstellbarer-schreibtisch?variant1=42598848364723&variant2=42692299423923"
    "https://www.urevo.com/products/urevo-cyberpad-for-home-treadmill"
    "https://desktronic.de/products/hohenverstellbarer-schreibtisch"
    "https://www.ergotopia.de/ergonomie-shop/hoehenverstellbarer-schreibtisch/desktopia-pro-x"
    "https://www.vernalspace.de/products/vernal-henverstellbarer-schreibtisch"
    "https://www.westwing.de/modulares-ecksofa-lennon-105582.html"
    "https://flexispot.de/e7-hoehenverstellbarer-schreibtisch.html"
)

SUCCESS=0
TOTAL=${#URLS[@]}

echo "| # | URL | Reviews | System | Method |" > /tmp/test-results.md
echo "|---|-----|---------|--------|--------|" >> /tmp/test-results.md

for i in "${!URLS[@]}"; do
    URL="${URLS[$i]}"
    echo "[$((i+1))/$TOTAL] Testing: ${URL:0:60}..."

    RESULT=$(curl -s -X POST http://127.0.0.1:8765/extract-reviews \
        -H "Content-Type: application/json" \
        -d "{\"product_url\": \"$URL\", \"review_limit\": 10}" \
        --max-time 60)

    COUNT=$(echo "$RESULT" | python -c "import sys,json; print(json.load(sys.stdin).get('comments_count', 0))" 2>/dev/null || echo "0")
    SYSTEM=$(echo "$RESULT" | python -c "import sys,json; print(json.load(sys.stdin).get('review_system', 'unknown'))" 2>/dev/null || echo "unknown")
    METHOD=$(echo "$RESULT" | python -c "import sys,json; print(json.load(sys.stdin).get('diagnostics', {}).get('extraction_method', 'api'))" 2>/dev/null || echo "N/A")

    if [ "$COUNT" -gt 0 ]; then
        SUCCESS=$((SUCCESS+1))
        echo "  ✅ $COUNT reviews ($SYSTEM, $METHOD)"
    else
        echo "  ❌ 0 reviews ($SYSTEM, $METHOD)"
    fi

    echo "| $((i+1)) | ${URL:0:50}... | $COUNT | $SYSTEM | $METHOD |" >> /tmp/test-results.md

    sleep 1
done

RATE=$(python -c "print(round($SUCCESS/$TOTAL*100, 1))")

echo ""
echo "=== Results ==="
echo "Success: $SUCCESS/$TOTAL ($RATE%)"
echo ""
echo "Report saved to: /tmp/test-results.md"
cat /tmp/test-results.md
