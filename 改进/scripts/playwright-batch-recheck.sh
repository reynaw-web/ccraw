#!/bin/bash
# 用Playwright批量重新检测所有失败URL

echo "=== Playwright批量重检测失败URL ==="

FAILED_URLS=(
$(grep "| 0 | unknown |" D:/桌面/6.12/Phase-R5-Complete-84-URLs-Report.md | sed 's/.*| \(https[^ ]*\).*/\1/' | head -30)
)

SUCCESS=0
TOTAL=0

for URL in "${FAILED_URLS[@]}"; do
    TOTAL=$((TOTAL+1))
    echo "[$TOTAL] Testing: ${URL:30:50}..."

    # 用Playwright渲染
    RENDERED=$(cd /d/桌面/6.12/爬虫 && timeout 30 python -c "
import sys
sys.path.insert(0, 'D:/桌面/6.12/爬虫')
from scraper_runtime.browser_renderer import render_page_with_playwright
html = render_page_with_playwright('$URL', wait_time=5000, timeout=20000)
print(len(html))
" 2>/dev/null)

    if [ "$RENDERED" -gt 100000 ]; then
        # 重新测试
        RESULT=$(curl -s -X POST http://127.0.0.1:8765/extract-reviews \
            -H "Content-Type: application/json" \
            -d "{\"product_url\": \"$URL\", \"review_limit\": 5}" \
            --max-time 30)

        COUNT=$(echo "$RESULT" | python -c "import sys,json; print(json.load(sys.stdin).get('comments_count', 0))" 2>/dev/null || echo "0")

        if [ "$COUNT" -gt 0 ]; then
            SUCCESS=$((SUCCESS+1))
            echo "  ✓ $COUNT reviews"
        fi
    fi

    [ $TOTAL -ge 10 ] && break  # 先测试10个
done

echo ""
echo "Found: $SUCCESS new successes from $TOTAL tests"
