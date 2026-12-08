# Run project checks (pytest). From repo root: .\scripts\check.ps1
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

$py = "python"
if (Test-Path ".\venv\Scripts\python.exe") {
  $py = ".\venv\Scripts\python.exe"
}

Write-Host "== pytest ==" -ForegroundColor Cyan
& $py -m pytest -q
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "All checks passed." -ForegroundColor Green
