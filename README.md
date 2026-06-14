# 6.12 项目仓库

这个仓库以 `D:\桌面\6.12` 为根目录。

主要内容：

- `爬虫/`：实际可运行的前端、后端、provider 代码。
- `完整测试集.md`：主测试集，保留原始内容。
- `完整测试集-真实抓取报告-*.md`：真实抓取报告。
- `改进/`：修复过程文档、阶段报告、分析脚本、补充材料。
- `scripts/`：仓库级启动、检查和辅助脚本。

## 开发前提

Windows 和 macOS 都按下面的前提准备：

- Node.js 20+
- npm 10+
- Python 3.12+
- Redis 7
  - 已本机安装并监听 `127.0.0.1:6379`，或者
  - 安装 Docker Desktop，让启动脚本自动拉起开发用 Redis

Provider 运行依赖 Playwright Chromium。首次初始化脚本会自动安装。

## 首次初始化

在仓库根目录执行。

Windows:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\dev-bootstrap.ps1
```

macOS:

```bash
bash ./scripts/dev-bootstrap.sh
```

初始化会做这几件事：

1. 在 `爬虫/.venv` 创建 Python 虚拟环境
2. 安装 `爬虫/requirements.txt`
3. 安装 Playwright Chromium
4. 在 `爬虫/` 下执行 `npm install`

## 启动开发服务

Windows:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\dev-start.ps1
```

macOS:

```bash
bash ./scripts/dev-start.sh
```

默认会启动：

- Redis：如果本机 `6379` 未启动，且本机有 Docker，则自动拉起 `scripts/dev-redis-compose.yml`
- Provider：`http://127.0.0.1:8765`
- Backend：`http://127.0.0.1:8011`
- Frontend：`http://127.0.0.1:3011`

运行日志和 PID 文件会写到：

- `爬虫/.dev-runtime/logs/`
- `爬虫/.dev-runtime/pids/`

## 启动后检查

Windows:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\dev-check.ps1
```

macOS:

```bash
bash ./scripts/dev-check.sh
```

默认检查内容：

1. Provider `/health`
2. Backend `/health`
3. Frontend 首页
4. Backend `/review-crawler/testsets/active`
5. 一个真实 URL 的轻量 smoke task

如果只想检查服务存活，不跑真实 smoke：

Windows:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\dev-check.ps1 -SkipSmoke
```

macOS:

```bash
bash ./scripts/dev-check.sh --skip-smoke
```

## 停止开发服务

Windows:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\dev-stop.ps1
```

macOS:

```bash
bash ./scripts/dev-stop.sh
```

如果 Redis 是由开发启动脚本自动用 Docker 拉起的，停止脚本也会自动关闭它。

## 手动环境变量

默认启动脚本会直接注入所需环境变量；如果手动启动，可以参考：

- `爬虫/.env.example`
- `爬虫/frontend/.env.local.example`

## 说明

- `完整测试集.md` 是项目资料的一部分，不应在开发脚本里被自动改写。
- `改进/` 下的大量文档、阶段报告和分析脚本会随仓库一起保存。
- `爬虫/README.md` 仍保留运行时结构和接口说明；这里的 README 负责仓库级启动说明。
