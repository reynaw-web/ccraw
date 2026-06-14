#!/bin/bash
# Judge.me诊断测试脚本

echo "=== Judge.me 调试测试 ==="

# 测试URL 1: Clouvou
echo ""
echo "[测试1] Clouvou"
TASK1=$(curl -s -X POST http://127.0.0.1:8011/review-crawler/tasks \
  -H "Content-Type: application/json" \
  -d '{"url": "https://www.clouvou.com/products/cleverseat", "review_limit": 50, "include_diagnostics": true}')

TASK_ID1=$(echo "$TASK1" | grep -o '"task_id":"[^"]*"' | cut -d'"' -f4)
echo "Task ID: $TASK_ID1"

# 等待60秒
echo "等待任务完成..."
sleep 60

# 获取结果
echo "获取任务结果..."
curl -s "http://127.0.0.1:8011/review-crawler/tasks/$TASK_ID1" > /tmp/judgeme-test-clouvou.json

echo ""
echo "--- 结果 ---"
cat /tmp/judgeme-test-clouvou.json | python3 -c "
import sys, json
data = json.load(sys.stdin)
print(f\"Status: {data.get('task_result_status')}\")
print(f\"Review System: {data.get('diagnostics', {}).get('review_system')}\")
print(f\"Captured Count: {data.get('completeness', {}).get('captured_count')}\")
print(f\"Declared Count: {data.get('completeness', {}).get('declared_count')}\")
print(f\"Shop Domain: {data.get('diagnostics', {}).get('shop_domain')}\")
print(f\"Product ID: {data.get('diagnostics', {}).get('source_product_id')}\")
print(f\"Pagination Attempts: {data.get('diagnostics', {}).get('pagination_attempts')}\")
print(f\"Stop Reason: {data.get('diagnostics', {}).get('stop_reason')}\")
if data.get('diagnostics', {}).get('intercepted_api_urls'):
    print(f\"API URLs: {data['diagnostics']['intercepted_api_urls']}\")
"

echo ""
echo "完整JSON保存在: /tmp/judgeme-test-clouvou.json"

# 测试URL 2: Musso
echo ""
echo "==============================================="
echo "[测试2] Musso"
TASK2=$(curl -s -X POST http://127.0.0.1:8011/review-crawler/tasks \
  -H "Content-Type: application/json" \
  -d '{"url": "https://musso.eu/products/musso-e600-se-ergonomic-office-women-chair", "review_limit": 50, "include_diagnostics": true}')

TASK_ID2=$(echo "$TASK2" | grep -o '"task_id":"[^"]*"' | cut -d'"' -f4)
echo "Task ID: $TASK_ID2"

echo "等待任务完成..."
sleep 60

echo "获取任务结果..."
curl -s "http://127.0.0.1:8011/review-crawler/tasks/$TASK_ID2" > /tmp/judgeme-test-musso.json

echo ""
echo "--- 结果 ---"
cat /tmp/judgeme-test-musso.json | python3 -c "
import sys, json
data = json.load(sys.stdin)
print(f\"Status: {data.get('task_result_status')}\")
print(f\"Review System: {data.get('diagnostics', {}).get('review_system')}\")
print(f\"Captured Count: {data.get('completeness', {}).get('captured_count')}\")
print(f\"Declared Count: {data.get('completeness', {}).get('declared_count')}\")
print(f\"Shop Domain: {data.get('diagnostics', {}).get('shop_domain')}\")
print(f\"Product ID: {data.get('diagnostics', {}).get('source_product_id')}\")
print(f\"Pagination Attempts: {data.get('diagnostics', {}).get('pagination_attempts')}\")
print(f\"Stop Reason: {data.get('diagnostics', {}).get('stop_reason')}\")
if data.get('diagnostics', {}).get('intercepted_api_urls'):
    print(f\"API URLs: {data['diagnostics']['intercepted_api_urls']}\")
"

echo ""
echo "完整JSON保存在: /tmp/judgeme-test-musso.json"
echo ""
echo "=== 测试完成 ==="
