#!/bin/bash
# 用Playwright+点击重新测试所有失败URL

echo "=== Testing with Playwright Click ==="

cd /d/桌面/6.12/爬虫
python -m scraper_runtime.server > /tmp/provider-click.log 2>&1 &
sleep 6

# 测试已知需要点击的站点
URLS=(
"https://www.ikea.com/de/de/p/trotten-schreibtisch-sitz-steh-weiss-s99429578/"
"https://www.ikea.com/de/de/p/mittzon-schreibtisch-sitz-steh-elektrisch-anpassbar-weiss-s79513088/"
)

for URL in "${URLS[@]}"; do
    echo "Testing: ${URL:30:50}..."
    
    # 用Playwright渲染(with click)
    HTML=$(python << EOF
import sys
sys.path.insert(0, '/d/桌面/6.12/爬虫')
from scraper_runtime.browser_renderer import render_page_with_playwright
html = render_page_with_playwright('$URL', wait_time=5000, timeout=30000, click_reviews=True)
print(len(html))
EOF
)
    
    if [ "$HTML" -gt 100000 ]; then
        echo "  Rendered: ${HTML}KB"
    fi
done
