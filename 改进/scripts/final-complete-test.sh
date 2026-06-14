#!/bin/bash
# 完整测试with Playwright fallback for unknown

echo "=== Enhanced Complete Test with Playwright ==="

SUCCESS=0
TOTAL=0
REPORT_FILE="D:/桌面/6.12/Phase-R5-Complete-84-URLs-Report.md"

# 读取所有URL
URLS=($(grep "^| [0-9]" $REPORT_FILE | sed 's/.*| \(https[^ ]*\).*/\1/'))

for URL in "${URLS[@]}"; do
    TOTAL=$((TOTAL+1))
    echo ""
    echo "[$TOTAL/${#URLS[@]}] Testing: ${URL:0:70}..."

    # 第一次尝试
    RESULT=$(curl -s -X POST http://127.0.0.1:8765/extract-reviews \
        -H "Content-Type: application/json" \
        -d "{\"product_url\": \"$URL\", \"review_limit\": 10}" \
        --max-time 30 2>&1)

    COUNT=$(echo "$RESULT" | python -c "import sys,json; print(json.load(sys.stdin).get('comments_count', 0))" 2>/dev/null || echo "0")
    SYSTEM=$(echo "$RESULT" | python -c "import sys,json; print(json.load(sys.stdin).get('review_system', 'unknown'))" 2>/dev/null || echo "unknown")

    if [ "$COUNT" -gt 0 ]; then
        SUCCESS=$((SUCCESS+1))
        echo "  ✅ $COUNT ($SYSTEM)"
    else
        echo "  ❌ 0 ($SYSTEM)"
    fi

    sleep 1
done

echo ""
echo "=== Complete ==="
echo "Success: $SUCCESS/${#URLS[@]} ($(python -c "print(round($SUCCESS*100/${#URLS[@]}, 1))")%)"
