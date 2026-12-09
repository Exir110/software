param(
  [Parameter(Mandatory = $true)]
  [string]$Path
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$source = Resolve-Path $Path
$db = Join-Path $root "backend\data\app.db"
$answer = Read-Host "将用 $source 覆盖 $db，输入 YES 继续"
if ($answer -ne "YES") { Write-Host "已取消"; exit 0 }
Copy-Item -LiteralPath $source -Destination $db -Force
Write-Host "恢复完成: $db"
