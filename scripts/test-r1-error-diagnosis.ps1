# R1 错误诊断修复验证脚本

Write-Host "=== Phase R1: 错误诊断修复验证 ===" -ForegroundColor Cyan
Write-Host ""

# 检查服务是否运行
Write-Host "[Step 1] 检查服务健康状态" -ForegroundColor Yellow
try {
    $health = Invoke-RestMethod "http://127.0.0.1:8011/health" -ErrorAction Stop
    Write-Host "✓ Backend 服务运行正常" -ForegroundColor Green
} catch {
    Write-Host "✗ Backend 服务未运行，请先启动: python backend\server.py" -ForegroundColor Red
    exit 1
}

Write-Host ""

# 测试URL列表 - 选择之前失败的URL
$testUrls = @(
    @{
        url = "https://www.ergotopia.de/ergonomie-shop/hoehenverstellbarer-schreibtisch/desktopia-pro-x"
        expected_issue = "CONFIG_EXTRACTION_FAILED"
        site = "Ergotopia"
    },
    @{
        url = "https://www.clouvou.com/products/cleverseat"
        expected_issue = "CONFIG_EXTRACTION_FAILED"
        site = "Clouvou"
    },
    @{
        url = "https://www.westwing.de/modulares-ecksofa-lennon-105582.html"
        expected_issue = "CONFIG_EXTRACTION_FAILED"
        site = "Westwing"
    }
)

Write-Host "[Step 2] 测试错误信息增强 (3个URL)" -ForegroundColor Yellow
Write-Host ""

$results = @()

foreach ($test in $testUrls) {
    Write-Host "测试站点: $($test.site)" -ForegroundColor Cyan
    Write-Host "  URL: $($test.url)"

    $body = @{
        url = $test.url
        review_limit = 10
        include_diagnostics = $true
    } | ConvertTo-Json

    try {
        # 创建任务
        $task = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8011/review-crawler/tasks" `
            -ContentType "application/json" -Body $body -ErrorAction Stop

        $taskId = $task.task_id
        Write-Host "  任务ID: $taskId" -ForegroundColor Gray

        # 等待任务完成（最多60秒）
        $maxWait = 60
        $waited = 0
        $detail = $null

        do {
            Start-Sleep -Seconds 5
            $waited += 5
            try {
                $detail = Invoke-RestMethod "http://127.0.0.1:8011/review-crawler/tasks/$taskId" -ErrorAction Stop
                $status = $detail.task_result_status

                if ($status -in @("success_target_reached", "success_available_exhausted", "no_product_reviews", "partial_blocked", "failed")) {
                    break
                }
            } catch {
                Write-Host "  警告: 获取任务详情失败: $_" -ForegroundColor Yellow
            }
        } while ($waited -lt $maxWait)

        if (-not $detail) {
            Write-Host "  ✗ 任务超时或无法获取详情" -ForegroundColor Red
            $results += [PSCustomObject]@{
                Site = $test.site
                Status = "timeout"
                FailureBucket = "N/A"
                HasDetailedError = $false
                HasNextAction = $false
            }
            continue
        }

        # 分析错误信息
        $rawErrors = $detail.raw_errors
        $failureRecord = $detail.failure_record

        $hasDetailedError = $false
        $detectedSystems = @()
        $missingParams = @()

        if ($rawErrors) {
            # 检查是否有详细的错误信息
            if ($rawErrors.detected_systems) {
                $hasDetailedError = $true
                $detectedSystems = $rawErrors.detected_systems
            }
            if ($rawErrors.loox_context -or $rawErrors.fezibo_context) {
                $hasDetailedError = $true
            }
            if ($rawErrors.attempted_fields -or $rawErrors.missing_params) {
                $hasDetailedError = $true
                $missingParams = $rawErrors.attempted_fields -or $rawErrors.missing_params
            }
        }

        $failureBucket = $failureRecord.failure_bucket
        $nextAction = $failureRecord.next_action

        # 输出结果
        Write-Host "  状态: $($detail.task_result_status)" -ForegroundColor $(if ($detail.task_result_status -like "success*") { "Green" } else { "Yellow" })
        Write-Host "  Failure Bucket: $failureBucket" -ForegroundColor $(if ($failureBucket -ne "unknown_runtime_error") { "Green" } else { "Red" })
        Write-Host "  Next Action: $nextAction" -ForegroundColor Gray

        if ($hasDetailedError) {
            Write-Host "  ✓ 包含详细错误信息" -ForegroundColor Green
            if ($detectedSystems.Count -gt 0) {
                Write-Host "    检测到评论系统: $($detectedSystems -join ', ')" -ForegroundColor Gray
            }
            if ($missingParams.Count -gt 0) {
                Write-Host "    缺失参数: $($missingParams -join ', ')" -ForegroundColor Gray
            }
        } else {
            Write-Host "  ✗ 缺少详细错误信息" -ForegroundColor Red
        }

        $results += [PSCustomObject]@{
            Site = $test.site
            TaskId = $taskId
            Status = $detail.task_result_status
            FailureBucket = $failureBucket
            NextAction = $nextAction
            HasDetailedError = $hasDetailedError
            DetectedSystems = ($detectedSystems -join ', ')
            RawErrorKeys = ($rawErrors.PSObject.Properties.Name -join ', ')
        }

    } catch {
        Write-Host "  ✗ 请求失败: $_" -ForegroundColor Red
        $results += [PSCustomObject]@{
            Site = $test.site
            Status = "error"
            FailureBucket = "N/A"
            HasDetailedError = $false
            Error = $_.Exception.Message
        }
    }

    Write-Host ""
}

# 输出汇总
Write-Host "=== R1 验证结果汇总 ===" -ForegroundColor Cyan
$results | Format-Table -AutoSize

# 统计
$totalTests = $results.Count
$detailedErrors = ($results | Where-Object { $_.HasDetailedError -eq $true }).Count
$nonUnknownBuckets = ($results | Where-Object { $_.FailureBucket -ne "unknown_runtime_error" -and $_.FailureBucket -ne "N/A" }).Count
$withNextAction = ($results | Where-Object { $_.NextAction -and $_.NextAction -ne "N/A" }).Count

Write-Host ""
Write-Host "统计结果:" -ForegroundColor Cyan
Write-Host "  总测试数: $totalTests"
Write-Host "  包含详细错误: $detailedErrors / $totalTests ($([math]::Round(($detailedErrors / $totalTests) * 100, 1))%)" `
    -ForegroundColor $(if ($detailedErrors -ge $totalTests * 0.8) { "Green" } else { "Yellow" })
Write-Host "  非unknown_runtime_error: $nonUnknownBuckets / $totalTests ($([math]::Round(($nonUnknownBuckets / $totalTests) * 100, 1))%)" `
    -ForegroundColor $(if ($nonUnknownBuckets -ge $totalTests * 0.7) { "Green" } else { "Red" })
Write-Host "  有next_action指导: $withNextAction / $totalTests ($([math]::Round(($withNextAction / $totalTests) * 100, 1))%)" `
    -ForegroundColor $(if ($withNextAction -ge $totalTests * 0.8) { "Green" } else { "Yellow" })

# 判定结果
Write-Host ""
if ($detailedErrors -ge $totalTests * 0.8 -and $nonUnknownBuckets -ge $totalTests * 0.7) {
    Write-Host "✓ Phase R1 验证通过！" -ForegroundColor Green
    Write-Host "  - 错误信息已增强，包含详细的诊断数据" -ForegroundColor Green
    Write-Host "  - failure_bucket 映射有效，unknown_runtime_error 占比已降低" -ForegroundColor Green
    $exitCode = 0
} else {
    Write-Host "✗ Phase R1 验证未完全通过" -ForegroundColor Yellow
    if ($detailedErrors -lt $totalTests * 0.8) {
        Write-Host "  - 需要进一步增强错误信息的详细程度" -ForegroundColor Yellow
    }
    if ($nonUnknownBuckets -lt $totalTests * 0.7) {
        Write-Host "  - unknown_runtime_error 占比仍然过高，需要完善映射" -ForegroundColor Yellow
    }
    $exitCode = 1
}

Write-Host ""
Write-Host "详细结果已保存" -ForegroundColor Gray

# 保存结果到文件
$timestamp = Get-Date -Format "yyyy-MM-dd-HHmmss"
$results | ConvertTo-Json -Depth 8 | Out-File "D:\桌面\6.12\r1-validation-$timestamp.json" -Encoding UTF8
Write-Host "JSON结果: D:\桌面\6.12\r1-validation-$timestamp.json" -ForegroundColor Gray

exit $exitCode
