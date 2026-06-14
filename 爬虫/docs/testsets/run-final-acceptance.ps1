param(
  [int]$StartIndex = 0,
  [int]$Count = 8
)

$ErrorActionPreference = 'Continue'
$runPath = 'D:\桌面\6.12\爬虫\docs\testsets\final-acceptance-run.md'
$terminal = @('success_target_reached','success_available_exhausted','no_product_reviews','partial_blocked','failed')
$bucketMap = @{
  'PAGINATION_FAILED' = 'pagination_failed'
  'LOAD_MORE_FAILED' = 'load_more_failed'
  'INCOMPLETE_FULL_REVIEW_CRAWL' = 'insufficient_full_crawl_evidence'
  'DOCKER_PROVIDER_UNAVAILABLE' = 'provider_unavailable'
  'DOCKER_PROVIDER_CONFIG_ERROR' = 'provider_unavailable'
  'TIMEOUT_OR_NETWORK_ERROR' = 'page_unreachable'
  'PRODUCT_DATA_EXTRACTION_FAILED' = 'product_mapping_failed'
  'NO_PRODUCT_REVIEWS_AVAILABLE' = 'no_product_reviews'
  'REVIEW_SYSTEM_NOT_DETECTED' = 'review_mapping_failed'
  'SCROLL_TRIGGER_MISSING' = 'review_mapping_failed'
  'TASK_WORKER_FAILED' = 'unknown_runtime_error'
}

function Escape-Cell($value) {
  if ($null -eq $value) { return '' }
  $s = [string]$value
  $s = $s -replace '\|','/'
  $s = $s -replace "`r?`n", ' '
  return $s.Trim()
}

function Get-SelectedRows {
  $rows = @()
  foreach ($line in Get-Content -Path $runPath -Encoding UTF8) {
    if ($line -match '^\|\s*(A|B|C|D)\s*\|') {
      $cells = $line.Trim('|').Split('|') | ForEach-Object { $_.Trim() }
      if ($cells.Count -ge 9) {
        $rows += [pscustomobject]@{
          batch = $cells[0]
          row_id = $cells[1]
          category = $cells[2]
          domain = $cells[3]
          url = $cells[4]
          acceptance_mode = $cells[5]
          source_note = $cells[6]
          selection_reason = $cells[7]
          expected_risk = $cells[8]
        }
      }
    }
  }
  return $rows
}

function Get-FailureType($detail) {
  if ($detail.failure_record -and $detail.failure_record.failure_type) { return [string]$detail.failure_record.failure_type }
  if ($detail.raw_errors -and $detail.raw_errors.Count -gt 0) {
    $first = $detail.raw_errors[0]
    if ($first.failure_type) { return [string]$first.failure_type }
    if ($first.error_type) { return [string]$first.error_type }
  }
  return ''
}

function Map-Bucket($detail, $row, [int]$captured) {
  $status = [string]$detail.task_result_status
  $failureType = Get-FailureType $detail
  if ($row.acceptance_mode -eq 'product_only_boundary') {
    if ($status -in @('success_target_reached','success_available_exhausted','no_product_reviews')) { return 'product_only_boundary' }
  }
  if ($status -in @('success_target_reached','success_available_exhausted') -and $failureType -eq '') { return 'none' }
  if ($bucketMap.ContainsKey($failureType)) { return $bucketMap[$failureType] }
  if ($row.acceptance_mode -eq 'product_and_reviews' -and $captured -eq 0 -and $status -eq 'no_product_reviews' -and [string]::IsNullOrWhiteSpace($row.source_note)) { return 'review_mapping_failed' }
  if ($status -eq 'no_product_reviews') { return 'no_product_reviews' }
  if ($status -in @('partial_blocked','failed')) { return 'unknown_runtime_error' }
  return 'none'
}

function Next-Action($bucket, $detail, $row) {
  switch ($bucket) {
    'none' { return 'none' }
    'product_only_boundary' { return 'verify_product_snapshot_fields' }
    'provider_unavailable' { return 'inspect_provider_runtime_health_and_backend_env' }
    'page_unreachable' { return 'manual_open_url_and_inspect_network_or_anti_bot' }
    'product_mapping_failed' { return 'inspect_product_selectors_and_schema_evidence' }
    'review_mapping_failed' { return 'manual_inspect_review_source' }
    'load_more_failed' { return 'inspect_load_more_or_continuation_strategy' }
    'pagination_failed' { return 'inspect_pagination_strategy' }
    'insufficient_full_crawl_evidence' { return 'add_auditable_full_crawl_evidence' }
    'no_product_reviews' { return 'verify_no_product_review_evidence' }
    default { return 'inspect_raw_errors_and_provider_logs' }
  }
}

$rows = Get-SelectedRows
$selected = $rows | Select-Object -Skip $StartIndex -First $Count
$results = @()
foreach ($row in $selected) {
  Write-Host "Running $($row.row_id) $($row.url)"
  $bodyObject = @{ url = $row.url; include_diagnostics = $true }
  if ($row.acceptance_mode -eq 'product_only_boundary') {
    $bodyObject.crawl_target = 'product_only'
  } else {
    $bodyObject.crawl_target = 'product_and_reviews'
    $bodyObject.review_limit = 100
  }
  $created = $null
  try {
    $created = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8011/review-crawler/tasks' -ContentType 'application/json' -Body ($bodyObject | ConvertTo-Json)
  } catch {
    $msg = Escape-Cell $_.Exception.Message
    $line = "| $($row.batch) | $($row.row_id) | $($row.url) | $($row.acceptance_mode) | create_failed | failed | false | $($row.acceptance_mode -ne 'product_only_boundary') | 0 |  | false | false | false | task_create_failed | $msg | 1 | unknown_runtime_error | inspect_backend_create_task_error |"
    Add-Content -Path $runPath -Value $line -Encoding UTF8
    continue
  }
  $taskId = $created.task_id
  if (-not $taskId) { $taskId = $created.id }
  $detail = $null
  for ($i = 0; $i -lt 36; $i++) {
    Start-Sleep -Seconds 5
    try { $detail = Invoke-RestMethod "http://127.0.0.1:8011/review-crawler/tasks/$taskId" } catch { continue }
    if ($terminal -contains $detail.task_result_status) { break }
  }
  if ($null -eq $detail -or -not ($terminal -contains $detail.task_result_status)) {
    $line = "| $($row.batch) | $($row.row_id) | $($row.url) | $($row.acceptance_mode) | $taskId | failed | false | $($row.acceptance_mode -ne 'product_only_boundary') | 0 |  | false | false | false | task_timeout | task did not reach terminal status within 180 seconds | 1 | task_timeout | inspect_backend_provider_logs |"
    Add-Content -Path $runPath -Value $line -Encoding UTF8
    continue
  }

  $comp = $detail.review_completeness
  $captured = 0
  if ($comp -and $null -ne $comp.captured_count) { $captured = [int]$comp.captured_count }
  $declared = ''
  if ($comp -and $null -ne $comp.declared_count) { $declared = [string]$comp.declared_count }
  $targetReached = if ($comp -and $null -ne $comp.target_reached) { [string]$comp.target_reached } else { 'false' }
  $availableExhausted = if ($comp -and $null -ne $comp.available_exhausted) { [string]$comp.available_exhausted } else { 'false' }
  $fullCrawlReached = if ($comp -and $null -ne $comp.full_crawl_reached) { [string]$comp.full_crawl_reached } else { 'false' }
  $stopReason = if ($comp) { Escape-Cell $comp.stop_reason } else { '' }
  $partialReason = if ($comp) { Escape-Cell $comp.partial_reason } else { '' }
  $rawErrorCount = 0
  if ($detail.raw_errors) { $rawErrorCount = @($detail.raw_errors).Count }
  $bucket = Map-Bucket $detail $row $captured
  $next = Next-Action $bucket $detail $row

  $productReadable = 'false'
  try {
    $product = Invoke-RestMethod "http://127.0.0.1:8011/review-crawler/tasks/$taskId/product"
    if ($null -ne $product) { $productReadable = 'true' }
  } catch { $productReadable = 'false' }
  $reviewsRequired = if ($row.acceptance_mode -eq 'product_only_boundary') { 'false' } else { 'true' }
  $line = "| $($row.batch) | $($row.row_id) | $(Escape-Cell $row.url) | $($row.acceptance_mode) | $taskId | $($detail.task_result_status) | $productReadable | $reviewsRequired | $captured | $declared | $targetReached | $availableExhausted | $fullCrawlReached | $stopReason | $partialReason | $rawErrorCount | $bucket | $next |"
  Add-Content -Path $runPath -Value $line -Encoding UTF8
  $results += [pscustomobject]@{ row_id=$row.row_id; task_id=$taskId; status=$detail.task_result_status; captured=$captured; bucket=$bucket; raw_error_count=$rawErrorCount }
}
$results | ConvertTo-Json -Depth 8
