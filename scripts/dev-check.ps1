param(
    [string]$SmokeUrl = "https://eu.mustardmade.com/products/the-shorty-in-poppy",
    [int]$MaxReviews = 2,
    [switch]$SkipSmoke
)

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
$VenvPython = Join-Path $AppRoot ".venv\Scripts\python.exe"

function Get-PythonCommand {
    if (Test-Path $VenvPython) {
        return $VenvPython
    }
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) {
        return $py.Source
    }
    $python = Get-Command python -ErrorAction SilentlyContinue
    if ($python) {
        return $python.Source
    }
    $python3 = Get-Command python3 -ErrorAction SilentlyContinue
    if ($python3) {
        return $python3.Source
    }
    throw "Python was not found. Run scripts/dev-bootstrap.ps1 first."
}

$PythonCommand = Get-PythonCommand
$ScriptArgs = @(
    (Join-Path $RepoRoot "scripts\dev-check.py"),
    "--smoke-url", $SmokeUrl,
    "--max-reviews", $MaxReviews
)
if ($SkipSmoke) {
    $ScriptArgs += "--skip-smoke"
}

if ($PythonCommand -like "*\py.exe") {
    & $PythonCommand -3 @ScriptArgs
} else {
    & $PythonCommand @ScriptArgs
}
