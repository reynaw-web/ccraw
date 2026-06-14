# Phase R2 完整测试集验证
# 测试所有45个站点，评估真实改进效果

Write-Host "=== Phase R2 完整测试集验证 ===" -ForegroundColor Cyan
Write-Host ""
Write-Host "测试目标: 验证 R2 改进的真实效果" -ForegroundColor Yellow
Write-Host "站点数量: 45 个" -ForegroundColor Yellow
Write-Host ""

# 完整测试集 (45个URL)
$testUrls = @(
    # 1. Desktronic (升降桌)
    "https://desktronic.de/products/hohenverstellbarer-schreibtisch",
    "https://desktronic.de/products/homepro",

    # 2. Ergotopia (升降桌)
    "https://www.ergotopia.de/ergonomie-shop/hoehenverstellbarer-schreibtisch/desktopia-pro-x",
    "https://www.ergotopia.de/ergonomie-shop/hoehenverstellbarer-schreibtisch/desktopia-one?productNumber=RGOONE-WE-160-80-EI-C&toggle=d2c",

    # 3. DPJ Workspace (升降桌)
    "https://www.dpj-workspace.com/at/hoehenverstellbare-schreibtische/15577-hoehenverstellbarer-schreibtisch-standard.html",
    "https://www.dpj-workspace.com/be/ergonomische-bureaustoel/2747-bureaustoel-hag-capisco-8107.html",

    # 4. Ergolutions (升降桌)
    "https://www.ergolutions.de/tische-tischgestelle/elektrisch-hoehenverstellbare-schreibtische/primus-schreibtisch",
    "https://www.ergolutions.de/tische-tischgestelle/tischgestelle/primus-schwerlast/primus-schwerlast-tischgestell",

    # 5. Vernalspace (升降桌)
    "https://www.vernalspace.de/products/vernal-henverstellbarer-schreibtisch",
    "https://www.vernalspace.de/products/l-elektrisch-hoehenverstellbarer-eckschreibtisch",

    # 6. Ikea (升降桌)
    "https://www.ikea.com/de/de/p/trotten-schreibtisch-sitz-steh-weiss-s99429578/",
    "https://www.ikea.com/de/de/p/mittzon-schreibtisch-sitz-steh-elektrisch-weiss-s59529966/",

    # 7. Inwerk (升降桌)
    "https://www.inwerk-bueromoebel.de/buerotische/hoehenverstellbare-schreibtische/hoehenverstellbarer-schreibtisch-imperio-lift-q2-weiss",
    "https://www.inwerk-bueromoebel.de/alle-bueromoebel/buerotische/arbeitsplatz/hoehenverstellbare-schreibtische/12863/masterlift-flex-hoehenverstellbarer-schreibtisch-schwarz",

    # 8. Musso (椅子)
    "https://musso.eu/products/musso-e600-se-ergonomic-office-women-chair",
    "https://musso.eu/products/musso-e80-muse-femmeposture-ergonomic-office-chair",

    # 9. Desktronic (椅子)
    "https://desktronic.de/products/schreibtischstuhl-sit-pro",
    "https://desktronic.de/products/schreibtischstuhl-sit-one",

    # 10. Ergotopia (椅子)
    "https://www.ergotopia.de/ergonomie-shop/gesund-sitzen/ergonomischer-buerostuhl/nextback-mit-kopfstuetze",
    "https://www.ergotopia.de/ergonomie-shop/gesund-sitzen/ergonomischer-buerostuhl/masterback",

    # 11. SIHOO (椅子)
    "https://sihoooffice.de/en/products/doro-s300-ergonomischer-buerostuehle",
    "https://sihoooffice.de/en/products/doro-s100-ergonomischer-buerostuehle",

    # 12. Clouvou (椅子)
    "https://www.clouvou.com/products/cleverseat",
    "https://www.clouvou.com/products/proseat",

    # 13. Westwing (沙发)
    "https://www.westwing.de/modulares-ecksofa-lennon-105582.html",
    "https://www.westwing.de/cord-ecksofa-melva-4-sitzer-in-beige-133299.html",

    # 14. Tikamoon (沙发)
    "https://www.tikamoon.de/art-sofa-aus-massives-palisanderholz-metric-2465.htm",
    "https://www.tikamoon.de/art-sofa-2-sitzer-woodnest-aus-massivem-eichenholz-und-leder-cheyenne-2617.htm",

    # 15. SKLUM (沙发)
    "https://www.sklum.com/de/kaufen-3-sitzer-sofa/149837-3-sitzer-sofa-aus-grace-leinen-und-baumwolle.html?id_c=334316",
    "https://www.sklum.com/de/kaufen-3-sitzer-gartensofas/176185-uleno-3-sitzer-gartensofa-aus-akazienholz.html",

    # 16. Livinda (沙发)
    "https://livinda.de/products/livinda%E2%84%A2-modulares-l-ecksofa-medium-sewilla-webstoff-rechts",
    "https://livinda.de/products/modulares-l-ecksofa-vento",

    # 17. WalkingPad (走步机)
    "https://de.walkingpad.com/products/walkingpad-z1-klappbares-laufband-fur-schreibtisch",
    "https://de.walkingpad.com/products/walkingpad-a1-pro-klappbares-laufband-schreibtisch",

    # 18. UREVO (走步机)
    "https://www.urevo.com/products/urevo-cyberpad-for-home-treadmill",
    "https://www.urevo.com/products/urevo-strol-2s-pro-treadmill",

    # 19. CITYSPORTS (走步机)
    "https://www.city-sports.eu/products/citysports-foldable-walking-treadmill-cs-wp3",
    "https://www.city-sports.eu/products/citysports-elektrisches-laufband-klappbares-laufband-fur-zuhause-bis-12-km-h-mit-led-anzeige-app-und-360-tablet-holder-kompakte-walking-pad-fur-zuhause-und-buro-cs-wp9",

    # 20. Thuma (床)
    "https://www.thuma.co/products/classic-bed",
    "https://www.thuma.co/products/signature-bed",

    # 21. Kipli (床)
    "https://kipli.com/de/product/die-taschenfederkernmatratze",
    "https://kipli.com/de/product/naturlatex-matratze/",

    # 22. ehrenkind (床)
    "https://www.ehrenkind.de/products/2er-pack-baby-schlafsack-wollfuellung-2-0-tog",
    "https://www.ehrenkind.de/products/2-er-pack-sommerschlafsack-mit-beinen-musselin",

    # 23. home24 (储物)
    "https://www.home24.de/produkt/sideboard-aracala",
    "https://www.home24.de/produkt/sideboard-dama-iii-beton-dekor"
)

$results = @()
$startTime = Get-Date

Write-Host "开始测试 $($testUrls.Count) 个站点..." -ForegroundColor Cyan
Write-Host ""

$index = 1
foreach ($url in $testUrls) {
    $domain = ([System.Uri]$url).Host
    Write-Host "[$index/$($testUrls.Count)] $domain" -ForegroundColor Yellow

    try {
        # 创建任务
        $body = @{
            url = $url
            review_limit = 5
            include_diagnostics = $true
        } | ConvertTo-Json

        $task = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8011/review-crawler/tasks" -ContentType "application/json" -Body $body -TimeoutSec 120

        # 等待完成（最多90秒）
        $maxWait = 90
        $waited = 0
        $detail = $null

        while ($waited -lt $maxWait) {
            Start-Sleep -Seconds 3
            $waited += 3

            try {
                $detail = Invoke-RestMethod "http://127.0.0.1:8011/review-crawler/tasks/$($task.task_id)" -TimeoutSec 30

                if ($detail.status -in @("success", "failed")) {
                    break
                }
            } catch {
                Write-Host "  查询状态失败，继续等待..." -ForegroundColor Gray
            }
        }

        if ($null -eq $detail) {
            throw "任务超时"
        }

        # 收集结果
        $result = [PSCustomObject]@{
            Index = $index
            Domain = $domain
            URL = $url
            Status = $detail.status
            ReviewSystem = $detail.review_system
            Strategy = $detail.strategy_used
            Reviews = if ($detail.reviews) { $detail.reviews.Count } else { 0 }
            FailureType = $detail.primary_failure_type
            FailureBucket = $detail.failure_record.failure_bucket
            ProductId = $detail.product.product_id
            DetectedSystems = if ($detail.raw_errors.detected_systems) { $detail.raw_errors.detected_systems -join ", " } else { "" }
        }

        $results += $result

        # 显示结果
        if ($detail.status -eq "success") {
            Write-Host "  ✅ $($detail.review_system) | 评论: $($result.Reviews)" -ForegroundColor Green
        } else {
            Write-Host "  ❌ $($detail.primary_failure_type)" -ForegroundColor Red
            if ($detail.raw_errors.detected_systems) {
                Write-Host "     检测到: $($detail.raw_errors.detected_systems -join ', ')" -ForegroundColor Cyan
            }
        }

    } catch {
        Write-Host "  ❌ 错误: $_" -ForegroundColor Red

        $result = [PSCustomObject]@{
            Index = $index
            Domain = $domain
            URL = $url
            Status = "error"
            ReviewSystem = ""
            Strategy = ""
            Reviews = 0
            FailureType = "NETWORK_ERROR"
            FailureBucket = "network"
            ProductId = ""
            DetectedSystems = ""
        }
        $results += $result
    }

    $index++
    Start-Sleep -Milliseconds 500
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
Write-Host "成功: $successCount / $totalCount = $successRate`%" -ForegroundColor $(if ($successCount -gt 0) { "Green" } else { "Red" })
Write-Host "失败: $failedCount / $totalCount" -ForegroundColor Yellow
Write-Host "错误: $errorCount / $totalCount" -ForegroundColor Red
Write-Host ""

# 改进效果
Write-Host "=== 改进对比 ===" -ForegroundColor Cyan
Write-Host ""
Write-Host "R1 基线: 3`% (1/35)" -ForegroundColor Gray
Write-Host "R2 结果: $successRate`% ($successCount/$totalCount)" -ForegroundColor $(if ($successRate -gt 3) { "Green" } else { "Yellow" })
if ($successRate -gt 3) {
    $improvement = $successRate - 3
    Write-Host "提升: +$([math]::Round($improvement, 1))`%" -ForegroundColor Green
}
Write-Host ""

# 评论系统分布
Write-Host "=== 评论系统分布 ===" -ForegroundColor Cyan
$successResults = $results | Where-Object { $_.Status -eq "success" }
if ($successResults) {
    $systemGroups = $successResults | Group-Object ReviewSystem | Sort-Object Count -Descending
    foreach ($group in $systemGroups) {
        Write-Host "$($group.Name): $($group.Count)" -ForegroundColor Green
    }
} else {
    Write-Host "No success cases" -ForegroundColor Gray
}
Write-Host ""

# Failure Bucket 分析
Write-Host "=== 失败原因分析 ===" -ForegroundColor Cyan
$failedResults = $results | Where-Object { $_.Status -eq "failed" }
if ($failedResults) {
    $bucketGroups = $failedResults | Group-Object FailureBucket | Sort-Object Count -Descending
    foreach ($group in $bucketGroups) {
        $percentage = [math]::Round($group.Count / $failedCount * 100, 1)
        Write-Host "$($group.Name): $($group.Count) = $percentage`%" -ForegroundColor Yellow
    }
} else {
    Write-Host "No failures" -ForegroundColor Green
}
Write-Host ""

# 检测到的评论系统
Write-Host "=== 检测到但未提取的系统 ===" -ForegroundColor Cyan
$withDetectedSystems = $results | Where-Object { $_.DetectedSystems -and $_.Status -ne "success" }
if ($withDetectedSystems) {
    $detectedGroups = $withDetectedSystems | ForEach-Object { $_.DetectedSystems -split ", " } | Group-Object | Sort-Object Count -Descending
    foreach ($group in $detectedGroups) {
        Write-Host "$($group.Name): $($group.Count) times" -ForegroundColor Cyan
    }
} else {
    Write-Host "None" -ForegroundColor Gray
}
Write-Host ""

# 商品ID提取成功率
Write-Host "=== 商品ID提取分析 ===" -ForegroundColor Cyan
$withProductId = ($results | Where-Object { $_.ProductId -and $_.ProductId -ne "0" -and $_.ProductId -ne "" }).Count
$productIdRate = if ($totalCount -gt 0) { [math]::Round($withProductId / $totalCount * 100, 1) } else { 0 }
Write-Host "成功提取: $withProductId / $totalCount = $productIdRate`%" -ForegroundColor $(if ($withProductId -gt 0) { "Green" } else { "Yellow" })
Write-Host ""

# 保存详细结果
$timestamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$reportFile = "D:\桌面\6.12\R2-完整测试-$timestamp.json"
$results | ConvertTo-Json -Depth 10 | Out-File -FilePath $reportFile -Encoding UTF8

Write-Host "详细结果已保存: $reportFile" -ForegroundColor Gray
Write-Host ""

# CSV 格式
$csvFile = "D:\桌面\6.12\R2-完整测试-$timestamp.csv"
$results | Export-Csv -Path $csvFile -NoTypeInformation -Encoding UTF8
Write-Host "CSV 已保存: $csvFile" -ForegroundColor Gray
Write-Host ""

Write-Host "测试完成!" -ForegroundColor Green
