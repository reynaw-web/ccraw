#!/bin/bash
# 诊断70个有效URL的失败原因

echo "=== 诊断70个有效URL ==="

SUCCESS=0
FAILED=0
DETAILS_FILE="D:/桌面/6.12/改进/详细诊断.txt"

> $DETAILS_FILE

while IFS= read -r URL; do
    TOTAL=$((SUCCESS + FAILED))
    echo ""
    echo "[$((TOTAL+1))/70] Testing: ${URL:0:70}..."

    RESULT=$(curl -s -X POST http://127.0.0.1:8765/extract-reviews \
        -H "Content-Type: application/json" \
        -d "{\"product_url\": \"$URL\", \"review_limit\": 5}" \
        --max-time 60 2>&1)

    COUNT=$(echo "$RESULT" | python -c "import sys,json; print(json.load(sys.stdin).get('comments_count', 0))" 2>/dev/null || echo "0")
    SYSTEM=$(echo "$RESULT" | python -c "import sys,json; print(json.load(sys.stdin).get('review_system', 'unknown'))" 2>/dev/null || echo "unknown")

    if [ "$COUNT" -gt 0 ]; then
        SUCCESS=$((SUCCESS+1))
        echo "  ✓ $COUNT reviews ($SYSTEM)"
        echo "SUCCESS: $URL | $SYSTEM | $COUNT" >> $DETAILS_FILE
    else
        FAILED=$((FAILED+1))
        echo "  ✗ 0 reviews ($SYSTEM)"

        # 获取详细诊断
        DIAG=$(echo "$RESULT" | python -c "import sys,json; d=json.load(sys.stdin).get('diagnostics',{}); print(d.get('detected_systems', ['none']))" 2>/dev/null || echo "none")

        echo "FAILED: $URL | $SYSTEM | detected: $DIAG" >> $DETAILS_FILE
    fi

    sleep 1
done < "D:/桌面/6.12/改进/有效URL列表.txt"

echo ""
echo "=== 结果 ==="
echo "成功: $SUCCESS/70"
echo "失败: $FAILED/70"
echo "成功率: $(python -c "print(round($SUCCESS/70*100, 1))")%"
echo ""
echo "详细诊断已保存: $DETAILS_FILE"
