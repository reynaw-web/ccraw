# Test Judge.me Implementation
# This script tests the newly implemented Judge.me support

Write-Host "=== Testing Judge.me Implementation ===" -ForegroundColor Cyan
Write-Host ""

# Test URL with Judge.me reviews
$testUrl = "https://www.clouvou.com/products/cleverseat"

Write-Host "Testing URL: $testUrl" -ForegroundColor Yellow
Write-Host ""

# Create task
Write-Host "Creating test task..." -ForegroundColor Cyan
$body = @{
    url = $testUrl
    review_limit = 10
    include_diagnostics = $true
} | ConvertTo-Json

try {
    $task = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8011/review-crawler/tasks" -ContentType "application/json" -Body $body
    Write-Host "Task created: $($task.task_id)" -ForegroundColor Green
    Write-Host ""

    # Wait for completion
    Write-Host "Waiting for task to complete (max 90 seconds)..." -ForegroundColor Cyan
    $maxWait = 90
    $waited = 0
    $detail = $null

    while ($waited -lt $maxWait) {
        Start-Sleep -Seconds 3
        $waited += 3

        $detail = Invoke-RestMethod "http://127.0.0.1:8011/review-crawler/tasks/$($task.task_id)"

        if ($detail.status -in @("completed", "failed")) {
            break
        }

        Write-Host "  Status: $($detail.status) (${waited}s)" -ForegroundColor Gray
    }

    Write-Host ""
    Write-Host "=== Task Result ===" -ForegroundColor Cyan
    Write-Host "Status: $($detail.status)" -ForegroundColor $(if ($detail.status -eq "completed") { "Green" } else { "Yellow" })
    Write-Host "Review System: $($detail.review_system)" -ForegroundColor White
    Write-Host "Strategy Used: $($detail.strategy_used)" -ForegroundColor White
    Write-Host "Reviews Captured: $($detail.reviews.Count)" -ForegroundColor White
    Write-Host ""

    if ($detail.status -eq "completed" -and $detail.review_system -eq "Judge.me") {
        Write-Host "=== SUCCESS: Judge.me Implementation Working! ===" -ForegroundColor Green
        Write-Host ""
        Write-Host "Sample Review:" -ForegroundColor Cyan
        if ($detail.reviews.Count -gt 0) {
            $review = $detail.reviews[0]
            Write-Host "  Author: $($review.author)" -ForegroundColor White
            Write-Host "  Rating: $($review.rating)" -ForegroundColor White
            Write-Host "  Title: $($review.title)" -ForegroundColor White
            Write-Host "  Content: $($review.content.Substring(0, [Math]::Min(100, $review.content.Length)))..." -ForegroundColor Gray
        }
    }
    elseif ($detail.status -eq "failed") {
        Write-Host "=== Task Failed ===" -ForegroundColor Red
        Write-Host ""
        Write-Host "Failure Type: $($detail.primary_failure_type)" -ForegroundColor Yellow
        Write-Host ""
        Write-Host "Raw Errors:" -ForegroundColor Cyan
        $detail.raw_errors | ConvertTo-Json -Depth 5
        Write-Host ""
        Write-Host "Diagnostics:" -ForegroundColor Cyan
        $detail.diagnostics | ConvertTo-Json -Depth 3
    }

} catch {
    Write-Host "Error: $_" -ForegroundColor Red
}
