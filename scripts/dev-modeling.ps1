$ErrorActionPreference = "Stop"

$uv = Get-Command uv -ErrorAction SilentlyContinue
if (-not $uv) {
  $candidate = Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Links\uv.exe"
  if (Test-Path $candidate) {
    $uv = Get-Item $candidate
  }
}

if (-not $uv) {
  throw "uv is not installed. Install it with: winget install --id astral-sh.uv -e"
}

$uvPath = if ($uv.PSObject.Properties.Name -contains "Path") { $uv.Path } else { $uv.FullName }

Push-Location (Join-Path $PSScriptRoot "..\services\modeling")
try {
  & $uvPath run uvicorn app.main:app --reload --host 127.0.0.1 --port 8101
}
finally {
  Pop-Location
}
