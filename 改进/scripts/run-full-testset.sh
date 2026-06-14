#!/bin/bash
# 完整测试集批量验证脚本 - Phase R3.2

echo "=== Phase R3.2: 完整测试集验证 ==="
echo "开始时间: $(date)"
echo ""

# 测试URL列表（从完整测试集.md提取）
URLS=(
    # 1. Desktronic
    "https://desktronic.de/products/hohenverstellbarer-schreibtisch"
    "https://desktronic.de/products/homepro"

    # 2. Ergotopia
    "https://www.ergotopia.de/ergonomie-shop/hoehenverstellbarer-schreibtisch/desktopia-pro-x"

    # 3. Vernalspace
    "https://www.vernalspace.de/products/vernal-henverstellbarer-schreibtisch"

    # 4. Clouvou
    "https://www.clouvou.com/products/cleverseat"
    "https://www.clouvou.com/products/proseat"

    # 5. Musso
    "https://musso.eu/products/musso-e600-se-ergonomic-office-women-chair"

    # 6. Westwing
    "https://www.westwing.de/modulares-ecksofa-lennon-105582.html"

    # 7. UREVO
    "https://www.urevo.com/products/urevo-cyberpad-for-home-treadmill"

    # 8. Fezibo
    "https://fezibo.de/products/fezibo-brasa-elektrisch-hoehenverstellbarer-schreibtisch?variant1=42598848364723&variant2=42692299423923"
)

RESULT_FILE="/tmp/r3.2-test-results.json"
REPORT_FILE="D:/桌面/6.12/R3.2-完整测试集验证报告.md"

echo "[" > $RESULT_FILE

SUCCESS_COUNT=0
FAIL_COUNT=0
TOTAL_COUNT=${#URLS[@]}

for i in "${!URLS[@]}"; do
    URL="${URLS[$i]}"
    echo "[$((i+1))/$TOTAL_COUNT] 测试: $URL"

    # 创建任务
    TASK_JSON=$(curl -s -X POST http://127.0.0.1:8011/review-crawler/tasks \
        -H "Content-Type: application/json" \
        -d "{\"url\": \"$URL\", \"review_limit\": 50, \"include_diagnostics\": true}")

    TASK_ID=$(echo "$TASK_JSON" | python3 -c "import sys,json; print(json.load(sys.stdin).get('task_id', ''))")

    if [ -z "$TASK_ID" ]; then
        echo "  ❌ 任务创建失败"
        FAIL_COUNT=$((FAIL_COUNT+1))
        continue
    fi

    echo "  Task ID: $TASK_ID"

    # 等待完成（最多90秒）
    WAIT_TIME=0
    MAX_WAIT=90
    while [ $WAIT_TIME -lt $MAX_WAIT ]; do
        sleep 5
        WAIT_TIME=$((WAIT_TIME+5))

        DETAIL=$(curl -s "http://127.0.0.1:8011/review-crawler/tasks/$TASK_ID")
        STATUS=$(echo "$DETAIL" | python3 -c "import sys,json; print(json.load(sys.stdin).get('task_result_status', 'pending'))")

        if [[ "$STATUS" != "pending" && "$STATUS" != "running" ]]; then
            break
        fi
    done

    # 获取结果
    DETAIL=$(curl -s "http://127.0.0.1:8011/review-crawler/tasks/$TASK_ID")

    STATUS=$(echo "$DETAIL" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('task_result_status', 'unknown'))")
    CAPTURED=$(echo "$DETAIL" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('completeness', {}).get('captured_count', 0))")
    SYSTEM=$(echo "$DETAIL" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('diagnostics', {}).get('review_system', 'unknown'))")

    echo "  状态: $STATUS"
    echo "  评论数: $CAPTURED"
    echo "  系统: $SYSTEM"

    # 判断成功/失败
    if [[ "$STATUS" == "success_target_reached" || "$STATUS" == "success_available_exhausted" ]]; then
        echo "  ✅ 成功"
        SUCCESS_COUNT=$((SUCCESS_COUNT+1))
    else
        echo "  ❌ 失败"
        FAIL_COUNT=$((FAIL_COUNT+1))
    fi

    # 保存结果
    if [ $i -gt 0 ]; then
        echo "," >> $RESULT_FILE
    fi
    echo "$DETAIL" >> $RESULT_FILE

    echo ""
done

echo "]" >> $RESULT_FILE

# 生成报告
SUCCESS_RATE=$(python3 -c "print(round($SUCCESS_COUNT / $TOTAL_COUNT * 100, 1))")

cat > $REPORT_FILE << EOF
# Phase R3.2: 完整测试集验证报告

**执行时间**: $(date)
**测试范围**: 前10个URL（快速验证）

---

## 📊 测试结果

| 指标 | 结果 |
|------|------|
| 总URL数 | $TOTAL_COUNT |
| 成功数 | $SUCCESS_COUNT |
| 失败数 | $FAIL_COUNT |
| **成功率** | **${SUCCESS_RATE}%** |

---

## 详细结果

详细JSON结果保存在: \`$RESULT_FILE\`

---

## 结论

$(if [ $SUCCESS_RATE -ge 60 ]; then
    echo "✅ **通过**: 成功率 $SUCCESS_RATE% ≥ 60% (目标)"
else
    echo "❌ **未通过**: 成功率 $SUCCESS_RATE% < 60% (目标)"
fi)

**下一步**:
$(if [ $SUCCESS_RATE -ge 60 ]; then
    echo "- 继续执行完整45个URL测试"
    echo "- 进入Phase R3.3（逐站攻坚）"
else
    echo "- 分析失败原因"
    echo "- 优先修复高频失败模式"
    echo "- 重新测试"
fi)

EOF

echo "=== 测试完成 ==="
echo "成功率: $SUCCESS_RATE%"
echo "报告已生成: $REPORT_FILE"
