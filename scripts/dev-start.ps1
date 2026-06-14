param()

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

function Find-AppRoot([string]$repoRoot) {
    $candidates = Get-ChildItem -Path $repoRoot -Directory | Where-Object {
        (Test-Path (Join-Path $_.FullName "package.json")) -and
        (Test-Path (Join-Path $_.FullName "frontend\package.json")) -and
        (Test-Path (Join-Path $_.FullName "backend\server.py")) -and
        (Test-Path (Join-Path $_.FullName "scraper_runtime\server.py"))
    }
    if ($candidates.Count -eq 1) {
        return $candidates[0].FullName
    }
    throw "Could not uniquely determine app root under $repoRoot"
}

$AppRoot = Find-AppRoot $RepoRoot
$RuntimeDir = Join-Path $AppRoot ".dev-runtime"
$LogDir = Join-Path $RuntimeDir "logs"
$PidDir = Join-Path $RuntimeDir "pids"
$VenvPython = Join-Path $AppRoot ".venv\Scripts\python.exe"
$FrontendEnvPath = Join-Path $AppRoot "frontend\.env.local"
$FrontendEnvExample = Join-Path $AppRoot "frontend\.env.local.example"
$BackendEnvExample = Join-Path $AppRoot ".env.example"
$ComposeFile = Join-Path $RepoRoot "scripts\dev-redis-compose.yml"
$RedisState = Join-Path $RuntimeDir "redis-managed.txt"

New-Item -ItemType Directory -Force -Path $RuntimeDir, $LogDir, $PidDir | Out-Null

if (-not (Test-Path $VenvPython)) {
    throw "Python virtualenv not found at $VenvPython. Run scripts/dev-bootstrap.ps1 first."
}

if (-not (Test-Path $FrontendEnvPath) -and (Test-Path $FrontendEnvExample)) {
    Copy-Item -LiteralPath $FrontendEnvExample -Destination $FrontendEnvPath
}

function Ensure-PortFree([int]$port, [string]$name) {
    $listeners = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($listeners) {
        $pids = ($listeners | Select-Object -ExpandProperty OwningProcess -Unique) -join ", "
        throw "$name port $port is already in use by PID(s): $pids"
    }
}

function Ensure-Redis {
    $redisTcp = Test-NetConnection -ComputerName "127.0.0.1" -Port 6379 -WarningAction SilentlyContinue
    if ($redisTcp.TcpTestSucceeded) {
        return
    }
    $docker = Get-Command docker -ErrorAction SilentlyContinue
    if (-not $docker) {
        throw "Redis is not available on 127.0.0.1:6379 and Docker is not installed."
    }
    docker compose -f $ComposeFile up -d | Out-Null
    "managed" | Set-Content -Path $RedisState -Encoding ascii
    Start-Sleep -Seconds 3
    $redisTcp = Test-NetConnection -ComputerName "127.0.0.1" -Port 6379 -WarningAction SilentlyContinue
    if (-not $redisTcp.TcpTestSucceeded) {
        throw "Redis failed to start on 127.0.0.1:6379"
    }
}

function Start-ServiceProcess(
    [string]$name,
    [string]$filePath,
    [string[]]$argumentList,
    [string]$workingDirectory,
    [hashtable]$environment
) {
    $outLog = Join-Path $LogDir "$name.out.log"
    $errLog = Join-Path $LogDir "$name.err.log"
    if (Test-Path $outLog) { Remove-Item -LiteralPath $outLog -Force }
    if (Test-Path $errLog) { Remove-Item -LiteralPath $errLog -Force }

    $command = @()
    foreach ($entry in $environment.GetEnumerator()) {
        $escaped = [string]$entry.Value
        $command += "`$env:$($entry.Key)='$escaped'"
    }
    $quotedArgs = $argumentList | ForEach-Object { "'$_'" }
    $command += "& '$filePath' " + ($quotedArgs -join " ")
    $fullCommand = $command -join "; "

    $process = Start-Process -FilePath "powershell.exe" `
        -ArgumentList @("-NoProfile", "-Command", $fullCommand) `
        -WorkingDirectory $workingDirectory `
        -RedirectStandardOutput $outLog `
        -RedirectStandardError $errLog `
        -WindowStyle Hidden `
        -PassThru

    Set-Content -Path (Join-Path $PidDir "$name.pid") -Value $process.Id -Encoding ascii
}

Ensure-PortFree 8765 "provider"
Ensure-PortFree 8011 "backend"
Ensure-PortFree 3011 "frontend"
Ensure-Redis

$backendEnv = @{
    REVIEW_CRAWLER_PROVIDER_MODE = "docker"
    REVIEW_CRAWLER_DOCKER_API_BASE = "http://127.0.0.1:8765"
    REVIEW_CRAWLER_ACTIVE_TESTSET_PATH = "docs/testsets/active-testset-derived.md"
    REVIEW_CRAWLER_ARCHIVE_VALIDATED_TESTSET_PATH = "docs/testsets/hard-site-rollout.md"
    REVIEW_CRAWLER_REDIS_URL = "redis://127.0.0.1:6379/15"
    REVIEW_CRAWLER_TIMEOUT_SECONDS = "45"
    REVIEW_CRAWLER_INCLUDE_DIAGNOSTICS = "1"
    REVIEW_CRAWLER_ALLOW_BROWSER_FALLBACK = "1"
    REVIEW_CRAWLER_AUTO_START_DOCKER_API = "0"
    LOG_LEVEL = "INFO"
}

$providerEnv = @{
    SCRAPER_RUNTIME_PORT = "8765"
}

$frontendEnv = @{
    NEXT_PUBLIC_API_BASE = "http://127.0.0.1:8011"
}

Start-ServiceProcess -name "provider" -filePath $VenvPython -argumentList @("-m", "scraper_runtime.server") -workingDirectory $AppRoot -environment $providerEnv
Start-ServiceProcess -name "backend" -filePath $VenvPython -argumentList @("backend/server.py") -workingDirectory $AppRoot -environment $backendEnv
Start-ServiceProcess -name "frontend" -filePath "npm.cmd" -argumentList @("--workspace", "frontend", "run", "dev") -workingDirectory $AppRoot -environment $frontendEnv

Start-Sleep -Seconds 5

Write-Host "Provider: http://127.0.0.1:8765"
Write-Host "Backend:  http://127.0.0.1:8011"
Write-Host "Frontend: http://127.0.0.1:3011"
Write-Host "Logs:     $LogDir"
