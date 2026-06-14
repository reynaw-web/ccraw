# Test Multi-Strategy Product ID Extraction
# This script tests the enhanced product ID extraction

Write-Host "=== Testing Multi-Strategy Product ID Extraction ===" -ForegroundColor Cyan
Write-Host ""

# Test URLs that previously failed due to product ID issues
$testUrls = @(
    @{
        name = "Clouvou (Judge.me)"
        url = "https://www.clouvou.com/products/cleverseat"
    },
    @{
        name = "Ergotopia (Fezibo partial)"
        url = "https://www.ergotopia.de/ergonomie-shop/hoehenverstellbarer-schreibtisch/desktopia-pro-x"
    },
    @{
        name = "Westwing"
        url = "https://www.westwing.de/sessel-lennon-105582"
    }
)

$results = @()

foreach ($test in $testUrls) {
    Write-Host "Testing: $($test.name)" -ForegroundColor Yellow
    Write-Host "URL: $($test.url)" -ForegroundColor Gray
    Write-Host ""

    try {
        # Create task
        $body = @{
            url = $test.url
            review_limit = 5
            include_diagnostics = $true
        } | ConvertTo-Json

        $task = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8011/review-crawler/tasks" -ContentType "application/json" -Body $body
        Write-Host "  Task created: $($task.task_id)" -ForegroundColor Green

        # Wait for completion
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

            Write-Host "  Waiting... (${waited}s)" -ForegroundColor Gray
        }

        # Collect results
        $result = @{
            Name = $test.name
            URL = $test.url
            Status = $detail.status
            ReviewSystem = $detail.review_system
            Strategy = $detail.strategy_used
            Reviews = $detail.reviews.Count
            FailureType = $detail.primary_failure_type
            ProductId = $detail.product.product_id
        }

        $results += New-Object PSObject -Property $result

        Write-Host "  Status: $($detail.status)" -ForegroundColor $(if ($detail.status -eq "success") { "Green" } else { "Yellow" })
        Write-Host "  Review System: $($detail.review_system)" -ForegroundColor White
        Write-Host "  Product ID: $($detail.product.product_id)" -ForegroundColor White
        Write-Host "  Reviews: $($detail.reviews.Count)" -ForegroundColor White

        if ($detail.status -eq "failed") {
            Write-Host "  Failure: $($detail.primary_failure_type)" -ForegroundColor Red
        }

        Write-Host ""

    } catch {
        Write-Host "  Error: $_" -ForegroundColor Red
        Write-Host ""
    }
}

Write-Host ""
Write-Host "=== Summary ===" -ForegroundColor Cyan
Write-Host ""

$successCount = ($results | Where-Object { $_.Status -eq "success" }).Count
$totalCount = $results.Count

Write-Host "Success Rate: $successCount / $totalCount ($([math]::Round($successCount / $totalCount * 100, 1))%)" -ForegroundColor $(if ($successCount -gt 0) { "Green" } else { "Red" })
Write-Host ""

Write-Host "Details:" -ForegroundColor Cyan
$results | Format-Table Name, Status, ReviewSystem, ProductId, Reviews -AutoSize

Write-Host ""
Write-Host "=== Product ID Extraction Analysis ===" -ForegroundColor Cyan
$withProductId = ($results | Where-Object { $_.ProductId -and $_.ProductId -ne "0" }).Count
Write-Host "Sites with Product ID extracted: $withProductId / $totalCount" -ForegroundColor $(if ($withProductId -gt 0) { "Green" } else { "Yellow" })

Write-Host ""
Write-Host "Test complete!" -ForegroundColor Green
