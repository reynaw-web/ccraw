#!/bin/bash
# 从源文件complete-test集.md提取URL并完整测试

echo "=== 从源文件提取URL并测试 ==="

# 读取有效URL
URLS=($(cat D:/桌面/6.12/改进/valid_urls_from_source.txt))

echo "Total URLs to test: ${#URLS[@]}"

SUCCESS=0
FAIL=0
RESULTS_FILE="D:/桌面/6.12/改进/complete-90-test-results.txt"

# 清空结果文件
> $RESULTS_FILE

for i in "${!URLS[@]}"; do
    URL="${URLS[$i]}"
    NUM=$((i+1))
    
    echo ""
    echo "[$NUM/${#URLS[@]}] Testing: ${URL:0:80}..."
    
    RESULT=$(curl -s -X POST http://127.0.0.1:8765/extract-reviews \
        -H "Content-Type: application/json" \
        -d "{\"product_url\": \"$URL\", \"review_limit\": 10}" \
        --max-time 60 2>&1)
    
    COUNT=$(echo "$RESULT" | python -c "import sys,json; print(json.load(sys.stdin).get('comments_count', 0))" 2>/dev/null || echo "0")
    SYSTEM=$(echo "$RESULT" | python -c "import sys,json; print(json.load(sys.stdin).get('review_system', 'unknown'))" 2>/dev/null || echo "error")
    
    if [ "$COUNT" -gt 0 ]; then
        SUCCESS=$((SUCCESS+1))
        echo "  ✅ $COUNT ($SYSTEM)"
        echo "SUCCESS|$URL|$COUNT|$SYSTEM" >> $RESULTS_FILE
    else
        FAIL=$((FAIL+1))
        echo "  ❌ 0 ($SYSTEM)"
        echo "FAIL|$URL|0|$SYSTEM" >> $RESULTS_FILE
    fi
    
    sleep 1
done

echo ""
echo "=== Complete ==="
echo "Success: $SUCCESS/${#URLS[@]} ($(python -c "print(round($SUCCESS*100/${#URLS[@]}, 1))")%)"
echo "Failed: $FAIL/${#URLS[@]}"
echo ""
echo "Results saved to: $RESULTS_FILE"
