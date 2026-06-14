# Simple Phase R2 Test
Write-Host "=== Phase R2 Test ===" -ForegroundColor Cyan
Write-Host ""

$testUrls = @(
    "https://www.clouvou.com/products/cleverseat",
    "https://musso.eu/products/musso-e600-se-ergonomic-office-women-chair",
    "https://desktronic.de/products/hohenverstellbarer-schreibtisch"
)

$results = @()
$index = 1

foreach ($url in $testUrls) {
    Write-Host "[$index] Testing: $url" -ForegroundColor Yellow
    
    try {
        $body = @{ url = $url; review_limit = 5 } | ConvertTo-Json
        $task = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8011/review-crawler/tasks" -ContentType "application/json" -Body $body
        
        Write-Host "  Task: $($task.task_id)" -ForegroundColor Gray
        
        Start-Sleep -Seconds 45
        
        $detail = Invoke-RestMethod "http://127.0.0.1:8011/review-crawler/tasks/$($task.task_id)"
        
        if ($detail.status -eq "success") {
            Write-Host "  SUCCESS" -ForegroundColor Green
            Write-Host "  System: $($detail.review_system)" -ForegroundColor White
            Write-Host "  Reviews: $($detail.reviews.Count)" -ForegroundColor White
        } else {
            Write-Host "  FAILED" -ForegroundColor Red
            Write-Host "  Type: $($detail.primary_failure_type)" -ForegroundColor Yellow
        }
        
        $results += @{
            URL = $url
            Status = $detail.status
            System = $detail.review_system
            Reviews = $detail.reviews.Count
        }
        
    } catch {
        Write-Host "  ERROR: $_" -ForegroundColor Red
    }
    
    Write-Host ""
    $index++
}

$successCount = ($results | Where-Object { $_.Status -eq "success" }).Count
Write-Host "Results: $successCount / $($results.Count) succeeded" -ForegroundColor Green
