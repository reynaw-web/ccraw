# Judge.me调试脚本 - Phase R3高优先级任务1

Write-Host "=== Judge.me 调试测试 ===" -ForegroundColor Cyan

# 测试URL (来自Phase R2报告)
$testUrls = @(
    "https://www.clouvou.com/products/cleverseat",
    "https://musso.eu/products/musso-e600-se-ergonomic-office-women-chair"
)

foreach ($url in $testUrls) {
    Write-Host "`n[测试] $url" -ForegroundColor Yellow

    $body = @{
        url = $url
        review_limit = 50
        include_diagnostics = $true
    } | ConvertTo-Json

    try {
        $task = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8011/review-crawler/tasks" -ContentType "application/json" -Body $body
        $taskId = $task.task_id
        Write-Host "Task ID: $taskId" -ForegroundColor Green

        # 等待任务完成
        Start-Sleep -Seconds 60

        # 获取任务详情
        $detail = Invoke-RestMethod "http://127.0.0.1:8011/review-crawler/tasks/$taskId"

        Write-Host "`n--- 结果 ---"
        Write-Host "Status: $($detail.task_result_status)" -ForegroundColor $(if ($detail.task_result_status -like "success*") { "Green" } else { "Red" })
        Write-Host "Review System: $($detail.diagnostics.review_system)"
        Write-Host "Captured Count: $($detail.completeness.captured_count)"
        Write-Host "Declared Count: $($detail.completeness.declared_count)"

        if ($detail.diagnostics) {
            Write-Host "`n--- Diagnostics ---"
            Write-Host "Shop Domain: $($detail.diagnostics.shop_domain)"
            Write-Host "Product ID: $($detail.diagnostics.source_product_id)"
            Write-Host "API URLs: $($detail.diagnostics.intercepted_api_urls -join ', ')"
            Write-Host "Pagination Attempts: $($detail.diagnostics.pagination_attempts)"
            Write-Host "Pagination Successes: $($detail.diagnostics.pagination_successes)"
            Write-Host "Stop Reason: $($detail.diagnostics.stop_reason)"
        }

        if ($detail.raw_errors) {
            Write-Host "`n--- Raw Errors ---" -ForegroundColor Red
            Write-Host ($detail.raw_errors | ConvertTo-Json -Depth 5)
        }

        # 尝试手动调用Judge.me API
        if ($detail.diagnostics.shop_domain -and $detail.diagnostics.source_product_id) {
            Write-Host "`n--- 手动测试Judge.me API ---" -ForegroundColor Cyan

            # 提取product handle
            $productHandle = ""
            if ($url -match '/products/([^/?#]+)') {
                $productHandle = $matches[1]
            }

            Write-Host "Product Handle: $productHandle"

            if ($productHandle) {
                $apiUrl = "https://judge.me/reviews/reviews_for_widget?shop_domain=$([uri]::EscapeDataString($detail.diagnostics.shop_domain))&handle=$productHandle&per_page=50&page=1"
                Write-Host "API URL: $apiUrl"

                try {
                    $apiResponse = Invoke-WebRequest -Uri $apiUrl -Method Get -UserAgent "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                    Write-Host "API Status: $($apiResponse.StatusCode)" -ForegroundColor Green
                    Write-Host "Response Length: $($apiResponse.Content.Length) bytes"
                    Write-Host "Content Preview: $($apiResponse.Content.Substring(0, [Math]::Min(500, $apiResponse.Content.Length)))"
                } catch {
                    Write-Host "API调用失败: $_" -ForegroundColor Red
                }
            }
        }

    } catch {
        Write-Host "错误: $_" -ForegroundColor Red
    }

    Write-Host "`n" + ("=" * 80)
}

Write-Host "`n=== 测试完成 ===" -ForegroundColor Cyan
