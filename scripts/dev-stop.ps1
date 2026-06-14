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
$PidDir = Join-Path $RuntimeDir "pids"
$RedisState = Join-Path $RuntimeDir "redis-managed.txt"
$ComposeFile = Join-Path $RepoRoot "scripts\dev-redis-compose.yml"

function Stop-PidFile([string]$name) {
    $path = Join-Path $PidDir "$name.pid"
    if (-not (Test-Path $path)) {
        return
    }
    $pidText = (Get-Content -Path $path -ErrorAction SilentlyContinue | Select-Object -First 1)
    if ($pidText -and $pidText -match '^\d+$') {
        $proc = Get-Process -Id ([int]$pidText) -ErrorAction SilentlyContinue
        if ($proc) {
            Stop-Process -Id $proc.Id -Force
        }
    }
    Remove-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue
}

function Stop-PortListeners([int[]]$ports) {
    foreach ($port in $ports) {
        $listeners = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
        if (-not $listeners) {
            continue
        }
        $processIds = $listeners | Select-Object -ExpandProperty OwningProcess -Unique
        foreach ($processId in $processIds) {
            $proc = Get-Process -Id $processId -ErrorAction SilentlyContinue
            if ($proc) {
                Stop-Process -Id $proc.Id -Force
            }
        }
    }
}

Stop-PidFile "frontend"
Stop-PidFile "backend"
Stop-PidFile "provider"
Stop-PortListeners @(3011, 8011, 8765)

if ((Test-Path $RedisState) -and (Test-Path $ComposeFile)) {
    docker compose -f $ComposeFile down | Out-Null
    Remove-Item -LiteralPath $RedisState -Force -ErrorAction SilentlyContinue
}

Write-Host "Stopped local dev services"
