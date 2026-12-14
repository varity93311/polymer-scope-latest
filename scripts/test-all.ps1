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

Push-Location (Join-Path $PSScriptRoot "..")
try {
  pnpm lint
  pnpm exec tsc --noEmit
  pnpm build
  pnpm test:e2e

  Push-Location "services\api"
  try {
    & $uvPath sync --frozen
    & $uvPath run --frozen ruff check .
    & $uvPath run --frozen pytest -q
  }
  finally {
    Pop-Location
  }

  Push-Location "services\vision"
  try {
    & $uvPath sync --frozen
    & $uvPath run --frozen ruff check .
    & $uvPath run --frozen pytest -q
  }
  finally {
    Pop-Location
  }

  Push-Location "services\modeling"
  try {
    & $uvPath sync --frozen
    & $uvPath run --frozen ruff check .
    & $uvPath run --frozen pytest -q
  }
  finally {
    Pop-Location
  }
}
finally {
  Pop-Location
}
