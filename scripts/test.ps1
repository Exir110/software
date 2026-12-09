$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
Write-Host "== backend tests =="
Push-Location backend
try {
  ..\.venv\Scripts\python.exe -m pytest -q
} finally {
  Pop-Location
}
Write-Host "== frontend typecheck/build =="
node node_modules\vue-tsc\bin\vue-tsc.js -b
if ($LASTEXITCODE -ne 0) { throw "vue-tsc failed" }
node node_modules\vite\bin\vite.js build
if ($LASTEXITCODE -ne 0) { throw "vite build failed" }
Write-Host "OK"
