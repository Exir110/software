$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if (-not (Test-Path ".venv\Scripts\python.exe")) {
  throw "未找到 .venv，请先创建虚拟环境并安装 backend\requirements.txt"
}
& .\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --port 8000
