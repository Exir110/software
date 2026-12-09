$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$db = Join-Path $root "backend\data\app.db"
if (-not (Test-Path $db)) { throw "数据库不存在: $db" }
$dir = Join-Path $root "backups"
New-Item -ItemType Directory -Force $dir | Out-Null
$name = "app-" + (Get-Date -Format "yyyyMMdd-HHmmss") + ".db"
$target = Join-Path $dir $name
Copy-Item -LiteralPath $db -Destination $target
Write-Host "备份完成: $target"
