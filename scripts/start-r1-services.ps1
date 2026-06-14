# Phase R1 一键启动脚本
# 用于启动所有必需的服务

Write-Host "=== Phase R1 服务启动脚本 ===" -ForegroundColor Cyan
Write-Host ""

# 检查当前目录
$expectedPath = "D:\桌面\6.12"
if ((Get-Location).Path -ne $expectedPath) {
    Write-Host "切换到项目目录..." -ForegroundColor Yellow
    Set-Location $expectedPath
}

# 检查 Redis
Write-Host "[1/4] 检查 Redis..." -ForegroundColor Yellow
try {
    $redisPing = redis-cli -n 15 PING 2>&1
    if ($redisPing -eq "PONG") {
        Write-Host "  ✓ Redis 运行正常" -ForegroundColor Green
    } else {
        Write-Host "  ✗ Redis 未响应" -ForegroundColor Red
        Write-Host "  请先启动 Redis 服务" -ForegroundColor Yellow
        exit 1
    }
} catch {
    Write-Host "  ✗ Redis 不可用: $_" -ForegroundColor Red
    Write-Host "  请先启动 Redis 服务" -ForegroundColor Yellow
    exit 1
}

# 检查语法
Write-Host ""
Write-Host "[2/4] 检查 Python 语法..." -ForegroundColor Yellow
$syntaxCheck = python -m py_compile "爬虫\backend\provider.py" "爬虫\backend\task_contract.py" "爬虫\scraper_runtime\real_extractor.py" 2>&1
if ($LASTEXITCODE -eq 0) {
    Write-Host "  ✓ Python 语法检查通过" -ForegroundColor Green
} else {
    Write-Host "  ✗ Python 语法错误:" -ForegroundColor Red
    Write-Host $syntaxCheck
    exit 1
}

# 检查端口占用
Write-Host ""
Write-Host "[3/4] 检查端口占用..." -ForegroundColor Yellow

$port8011 = netstat -ano | findstr ":8011" | findstr "LISTENING"
$port8765 = netstat -ano | findstr ":8765" | findstr "LISTENING"

if ($port8011) {
    Write-Host "  ⚠ 端口 8011 已被占用 (Backend)" -ForegroundColor Yellow
    Write-Host "    Backend 可能已经在运行" -ForegroundColor Gray
} else {
    Write-Host "  ✓ 端口 8011 可用" -ForegroundColor Green
}

if ($port8765) {
    Write-Host "  ⚠ 端口 8765 已被占用 (Provider)" -ForegroundColor Yellow
    Write-Host "    Provider 可能已经在运行" -ForegroundColor Gray
} else {
    Write-Host "  ✓ 端口 8765 可用" -ForegroundColor Green
}

# 启动说明
Write-Host ""
Write-Host "[4/4] 服务启动说明" -ForegroundColor Yellow
Write-Host ""

if (-not $port8765) {
    Write-Host "请在新的 PowerShell 窗口中启动 Provider:" -ForegroundColor Cyan
    Write-Host "  cd `"D:\桌面\6.12\爬虫`"" -ForegroundColor White
    Write-Host "  python -m scraper_runtime.server" -ForegroundColor White
    Write-Host ""
}

if (-not $port8011) {
    Write-Host "请在新的 PowerShell 窗口中启动 Backend:" -ForegroundColor Cyan
    Write-Host "  cd `"D:\桌面\6.12\爬虫`"" -ForegroundColor White
    Write-Host "  `$env:REVIEW_CRAWLER_AUTO_START_DOCKER_API=`"0`"" -ForegroundColor White
    Write-Host "  python backend\server.py" -ForegroundColor White
    Write-Host ""
}

if ($port8011 -and $port8765) {
    Write-Host "✓ 所有服务已在运行！" -ForegroundColor Green
    Write-Host ""
    Write-Host "现在可以运行验证脚本:" -ForegroundColor Cyan
    Write-Host "  .\scripts\test-r1-error-diagnosis.ps1" -ForegroundColor White
    Write-Host ""

    # 询问是否立即运行验证
    $response = Read-Host "是否立即运行 R1 验证脚本? (Y/n)"
    if ($response -eq "" -or $response -eq "Y" -or $response -eq "y") {
        Write-Host ""
        & ".\scripts\test-r1-error-diagnosis.ps1"
    }
} else {
    Write-Host "⚠ 启动服务后，运行此脚本以验证:" -ForegroundColor Yellow
    Write-Host "  .\scripts\test-r1-error-diagnosis.ps1" -ForegroundColor White
    Write-Host ""
    Write-Host "或使用快速测试命令 (见 R1-完整验证指南.md)" -ForegroundColor Gray
}

Write-Host ""
Write-Host "═══════════════════════════════════════" -ForegroundColor Gray
Write-Host "提示: 保持 Provider 和 Backend 窗口运行" -ForegroundColor Gray
Write-Host "═══════════════════════════════════════" -ForegroundColor Gray
