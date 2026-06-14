#!/bin/bash
# 强制用Playwright+click测试所有85个URL

echo "=== 强制Playwright模式测试 ==="

cd /d/桌面/6.12/爬虫

# 临时服务：接收URL，用Playwright渲染，返回HTML
python << 'PYSERVER' &
import sys
sys.path.insert(0, '/d/桌面/6.12/爬虫')
from http.server import HTTPServer, BaseHTTPRequestHandler
import json
import urllib.parse
from scraper_runtime.browser_renderer import render_page_with_playwright

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers['Content-Length'])
        data = json.loads(self.rfile.read(length))
        url = data['url']

        # 强制用Playwright渲染
        html = render_page_with_playwright(url, wait_time=5000, timeout=30000, click_reviews=True)

        # 返回HTML
        self.send_response(200)
        self.send_header('Content-Type', 'text/html')
        self.end_headers()
        self.wfile.write(html.encode('utf-8'))

HTTPServer(('127.0.0.1', 9999), Handler).serve_forever()
PYSERVER

PW_PID=$!
sleep 5

echo "Playwright server started (PID: $PW_PID)"

# 测试Ikea
echo ""
echo "Testing Ikea with forced Playwright..."

# 获取渲染后的HTML
HTML=$(curl -s -X POST http://127.0.0.1:9999 \
  -H "Content-Type: application/json" \
  -d '{"url": "https://www.ikea.com/de/de/p/trotten-schreibtisch-sitz-steh-weiss-s99429578/"}' \
  --max-time 60)

# 保存到临时文件
echo "$HTML" > /tmp/ikea-rendered.html

# 检查评论
REVIEWS=$(echo "$HTML" | grep -oi '\([0-9]\+\) bewertung' | head -1)
echo "Reviews found: $REVIEWS"

# 杀掉临时服务
kill $PW_PID

echo "Done"
