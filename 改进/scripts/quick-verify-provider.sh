#!/bin/bash
# 直接使用Provider API进行快速测试验证

echo "=== Phase R3.2 快速验证（通过Provider API）==="
echo "开始时间: $(date)"
echo ""

URLS=(
    "https://www.clouvou.com/products/cleverseat"
    "https://musso.eu/products/musso-e600-se-ergonomic-office-women-chair"
    "https://fezibo.de/products/fezibo-brasa-elektrisch-hoehenverstellbarer-schreibtisch?variant1=42598848364723&variant2=42692299423923"
    "https://www.urevo.com/products/urevo-cyberpad-for-home-treadmill"
    "https://www.westwing.de/modulares-ecksofa-lennon-105582.html"
)

REPORT_FILE="D:/桌面/6.12/R3.2-Provider-快速验证报告.md"

echo "# Phase R3.2 Provider快速验证报告" > $REPORT_FILE
echo "" >> $REPORT_FILE
echo "**执行时间**: $(date)" >> $REPORT_FILE
echo "**测试方式**: 直接调用Provider API（绕过Backend）" >> $REPORT_FILE
echo "" >> $REPORT_FILE
echo "## 测试结果" >> $REPORT_FILE
echo "" >> $REPORT_FILE
echo "| # | URL | 状态 | 评论数 | 评论系统 | 提取方式 |" >> $REPORT_FILE
echo "|---|-----|------|--------|----------|----------|" >> $REPORT_FILE

SUCCESS=0
TOTAL=${#URLS[@]}

for i in "${!URLS[@]}"; do
    URL="${URLS[$i]}"
    echo "[$((i+1))/$TOTAL] 测试: $URL"

    RESULT=$(curl -s -X POST http://127.0.0.1:8765/extract-reviews \
        -H "Content-Type: application/json" \
        -d "{\"product_url\": \"$URL\", \"review_limit\": 10}" \
        --max-time 60 2>&1)

    if [ $? -eq 0 ] && [ -n "$RESULT" ]; then
        STATUS=$(echo "$RESULT" | python3 -c "import sys,json; print(json.load(sys.stdin).get('success', False))" 2>/dev/null)
        COUNT=$(echo "$RESULT" | python3 -c "import sys,json; print(json.load(sys.stdin).get('comments_count', 0))" 2>/dev/null)
        SYSTEM=$(echo "$RESULT" | python3 -c "import sys,json; print(json.load(sys.stdin).get('review_system', 'unknown'))" 2>/dev/null)
        METHOD=$(echo "$RESULT" | python3 -c "import sys,json; print(json.load(sys.stdin).get('diagnostics', {}).get('extraction_method', 'N/A'))" 2>/dev/null)

        if [ "$STATUS" = "True" ]; then
            STATUS_ICON="✅"
            if [ "$COUNT" -gt 0 ]; then
                SUCCESS=$((SUCCESS+1))
            fi
        else
            STATUS_ICON="❌"
        fi

        echo "  状态: $STATUS_ICON | 评论数: $COUNT | 系统: $SYSTEM | 方式: $METHOD"
        echo "| $((i+1)) | ${URL:0:50}... | $STATUS_ICON | $COUNT | $SYSTEM | $METHOD |" >> $REPORT_FILE
    else
        echo "  ❌ 请求失败"
        echo "| $((i+1)) | ${URL:0:50}... | ❌ | 0 | N/A | N/A |" >> $REPORT_FILE
    fi

    echo ""
    sleep 2
done

SUCCESS_RATE=$(python3 -c "print(round($SUCCESS / $TOTAL * 100, 1))" 2>/dev/null || echo "N/A")

echo "" >> $REPORT_FILE
echo "## 统计" >> $REPORT_FILE
echo "" >> $REPORT_FILE
echo "- 总测试数: $TOTAL" >> $REPORT_FILE
echo "- 有评论数: $SUCCESS" >> $REPORT_FILE
echo "- 成功率: ${SUCCESS_RATE}%" >> $REPORT_FILE
echo "" >> $REPORT_FILE
echo "## 结论" >> $REPORT_FILE
echo "" >> $REPORT_FILE
echo "通过Provider直接测试，绕过Backend阻塞问题。" >> $REPORT_FILE
echo "" >> $REPORT_FILE

echo "=== 测试完成 ==="
echo "成功率: ${SUCCESS_RATE}%"
echo "报告: $REPORT_FILE"
