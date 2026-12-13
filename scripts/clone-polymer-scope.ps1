param(
  [string]$Destination = (Join-Path (Get-Location) "polymer-scope"),
  [string]$Repository = "https://github.com/varity93311/polymer-scope.git"
)

$ErrorActionPreference = "Stop"

if (Test-Path $Destination) {
  throw "Destination already exists: $Destination"
}

git clone --recurse-submodules $Repository $Destination

Push-Location $Destination
try {
  git submodule sync --recursive
  git submodule update --init --recursive
  git submodule status --recursive

  Write-Host "PolymerScope cloned to $Destination"
  Write-Host "Next: pnpm install; cd services/api; uv sync; cd ../vision; uv sync"
}
finally {
  Pop-Location
}
