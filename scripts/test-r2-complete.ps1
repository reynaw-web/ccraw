# 批量测试 Phase R2 改进效果
# 测试 R2.1 (错误诊断) + R2.2 (多策略商品ID提取) 的实际效果

Write-Host "=== Phase R2 完整测试 ===" -ForegroundColor Cyan
Write-Host ""
Write-Host "测试目标: 验证 R2.1 + R2.2 的改进效果" -ForegroundColor Yellow
Write-Host "预期成功率: 20-25% (从当前的 3%)" -ForegroundColor Yellow
Write-Host ""

# 从完整测试集中选择代表性样本（10个站点，覆盖不同类别）
$testUrls = @(
    "https://desktronic.de/products/hohenverstellbarer-schreibtisch",
    "https://www.ergotopia.de/ergonomie-shop/hoehenverstellbarer-schreibtisch/desktopia-pro-x",
    "https://musso.eu/products/musso-e600-se-ergonomic-office-women-chair",
    "https://www.clouvou.com/products/cleverseat",
    "https://www.westwing.de/modulares-ecksofa-lennon-105582.html",
    "https://www.tikamoon.de/art-sofa-aus-massives-palisanderholz-metric-2465.htm",
    "https://de.walkingpad.com/products/walkingpad-z1-klappbares-laufband-fur-schreibtisch",
    "https://www.thuma.co/products/classic-bed",
    "https://kipli.com/de/product/die-taschenfederkernmatratze",
    "https://www.home24.de/produkt/sideboard-aracala"
)

$results = @()
$startTime = Get-Date

Write-Host "开始测试 $($testUrls.Count) 个站点..." -ForegroundColor Cyan
Write-Host ""

$index = 1
foreach ($url in $testUrls) {
    Write-Host "[$index/$($testUrls.Count)] 测试: $url" -ForegroundColor Yellow

    try {
        # 创建任务
        $body = @{
            url = $url
            review_limit = 5
            include_diagnostics = $true
        } | ConvertTo-Json

        $task = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8011/review-crawler/tasks" -ContentType "application/json" -Body $body
        Write-Host "  任务ID: $($task.task_id)" -ForegroundColor Gray

        # 等待完成（最多60秒）
        $maxWait = 60
        $waited = 0
        $detail = $null

        while ($waited -lt $maxWait) {
            Start-Sleep -Seconds 3
            $waited += 3

            $detail = Invoke-RestMethod "http://127.0.0.1:8011/review-crawler/tasks/$($task.task_id)"

            if ($detail.status -in @("success", "failed")) {
                break
            }
        }

        # 收集结果
        $domain = ([System.Uri]$url).Host
        $result = @{
            Index = $index
            Domain = $domain
            URL = $url
            TaskId = $task.task_id
            Status = $detail.status
            ReviewSystem = $detail.review_system
            Strategy = $detail.strategy_used
            Reviews = $detail.reviews.Count
            FailureType = $detail.primary_failure_type
            FailureBucket = $detail.failure_record.failure_bucket
            NextAction = $detail.failure_record.next_action
            ProductId = $detail.product.product_id
            DetectedSystems = ($detail.raw_errors.detected_systems -join ", ")
        }

        $results += New-Object PSObject -Property $result

        # 显示结果
        if ($detail.status -eq "success") {
            Write-Host "  ✅ 成功" -ForegroundColor Green
            Write-Host "     评论系统: $($detail.review_system)" -ForegroundColor White
            Write-Host "     评论数: $($detail.reviews.Count)" -ForegroundColor White
        } else {
            Write-Host "  ❌ 失败" -ForegroundColor Red
            Write-Host "     失败类型: $($detail.primary_failure_type)" -ForegroundColor Yellow
            Write-Host "     Failure Bucket: $($detail.failure_record.failure_bucket)" -ForegroundColor Yellow
            if ($detail.raw_errors.detected_systems) {
                Write-Host "     检测到系统: $($detail.raw_errors.detected_systems -join ', ')" -ForegroundColor Cyan
            }
        }

    } catch {
        Write-Host "  ❌ 错误: $_" -ForegroundColor Red

        $result = @{
            Index = $index
            Domain = ([System.Uri]$url).Host
            URL = $url
            Status = "error"
            Error = $_.Exception.Message
        }
        $results += New-Object PSObject -Property $result
    }

    Write-Host ""
    $index++
}

$endTime = Get-Date
$duration = ($endTime - $startTime).TotalMinutes

Write-Host ""
Write-Host "=== 测试完成 ===" -ForegroundColor Cyan
Write-Host "总耗时: $([math]::Round($duration, 1)) 分钟" -ForegroundColor Gray
Write-Host ""

# 统计分析
$successCount = ($results | Where-Object { $_.Status -eq "success" }).Count
$failedCount = ($results | Where-Object { $_.Status -eq "failed" }).Count
$errorCount = ($results | Where-Object { $_.Status -eq "error" }).Count
$totalCount = $results.Count

$successRate = if ($totalCount -gt 0) { [math]::Round($successCount / $totalCount * 100, 1) } else { 0 }

Write-Host "=== 统计摘要 ===" -ForegroundColor Cyan
Write-Host ""
Write-Host "成功: $successCount / $totalCount ($successRate%)" -ForegroundColor $(if ($successCount -gt 0) { "Green" } else { "Red" })
Write-Host "失败: $failedCount / $totalCount" -ForegroundColor Yellow
Write-Host "错误: $errorCount / $totalCount" -ForegroundColor Red
Write-Host ""

# R2 改进效果
Write-Host "=== R2 改进效果 ===" -ForegroundColor Cyan
Write-Host ""
Write-Host "R1 验证基线: 3% (1/35)" -ForegroundColor Gray
Write-Host "R2 实际结果: $successRate% ($successCount/$totalCount)" -ForegroundColor $(if ($successRate -gt 3) { "Green" } else { "Yellow" })
if ($successRate -gt 3) {
    $improvement = $successRate - 3
    Write-Host "改进幅度: +$([math]::Round($improvement, 1))%" -ForegroundColor Green
}
Write-Host ""

# 详细结果表格
Write-Host "=== 详细结果 ===" -ForegroundColor Cyan
$results | Select-Object Index, Domain, Status, ReviewSystem, Reviews, FailureBucket | Format-Table -AutoSize

# Failure Bucket 分析
Write-Host ""
Write-Host "=== Failure Bucket 分析 ===" -ForegroundColor Cyan
$failedResults = $results | Where-Object { $_.Status -eq "failed" }
if ($failedResults) {
    $bucketGroups = $failedResults | Group-Object FailureBucket | Sort-Object Count -Descending
    foreach ($group in $bucketGroups) {
        $percentage = [math]::Round($group.Count / $failedCount * 100, 1)
        Write-Host "$($group.Name): $($group.Count) ($percentage%)" -ForegroundColor Yellow
    }
} else {
    Write-Host "无失败记录" -ForegroundColor Green
}

# 检测到的评论系统
Write-Host ""
Write-Host "=== 检测到的评论系统 ===" -ForegroundColor Cyan
$withDetectedSystems = $results | Where-Object { $_.DetectedSystems }
if ($withDetectedSystems) {
    foreach ($r in $withDetectedSystems) {
        Write-Host "$($r.Domain): $($r.DetectedSystems)" -ForegroundColor Cyan
    }
} else {
    Write-Host "无检测到的系统" -ForegroundColor Gray
}

# 商品ID提取成功率
Write-Host ""
Write-Host "=== 商品ID提取分析 ===" -ForegroundColor Cyan
$withProductId = ($results | Where-Object { $_.ProductId -and $_.ProductId -ne "0" -and $_.ProductId -ne "" }).Count
$productIdRate = if ($totalCount -gt 0) { [math]::Round($withProductId / $totalCount * 100, 1) } else { 0 }
Write-Host "成功提取商品ID: $withProductId / $totalCount ($productIdRate%)" -ForegroundColor $(if ($withProductId -gt 0) { "Green" } else { "Yellow" })

# 保存结果到文件
$reportFile = "D:\桌面\6.12\R2-测试报告-$(Get-Date -Format 'yyyyMMdd-HHmmss').json"
$results | ConvertTo-Json -Depth 10 | Out-File -FilePath $reportFile -Encoding UTF8
Write-Host ""
Write-Host "详细结果已保存到: $reportFile" -ForegroundColor Gray

Write-Host ""
Write-Host "测试完成！" -ForegroundColor Green
