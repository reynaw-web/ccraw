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
$VenvDir = Join-Path $AppRoot ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"

function Get-CommandPath([string]$name) {
    $cmd = Get-Command $name -ErrorAction SilentlyContinue
    if (-not $cmd) {
        throw "Required command not found: $name"
    }
    return $cmd.Source
}

function Get-PythonLauncher {
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) {
        return @($py.Source, @("-3"))
    }
    $python = Get-Command python -ErrorAction SilentlyContinue
    if ($python) {
        return @($python.Source, @())
    }
    throw "Python 3.12+ was not found."
}

$null = Get-CommandPath "npm"
$pythonLauncher = Get-PythonLauncher
$pythonCommand = $pythonLauncher[0]
$pythonPrefix = $pythonLauncher[1]

if (-not (Test-Path $VenvPython)) {
    Write-Host "Creating virtual environment at $VenvDir"
    & $pythonCommand @pythonPrefix -m venv $VenvDir
}

Write-Host "Installing Python dependencies"
& $VenvPython -m pip install --upgrade pip
& $VenvPython -m pip install -r (Join-Path $AppRoot "requirements.txt")

Write-Host "Installing Playwright Chromium"
& $VenvPython -m playwright install chromium

Write-Host "Installing Node dependencies"
Push-Location $AppRoot
try {
    npm install
} finally {
    Pop-Location
}

Write-Host "Bootstrap complete"
