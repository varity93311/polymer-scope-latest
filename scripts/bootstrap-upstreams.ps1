$ErrorActionPreference = "Stop"

Push-Location (Join-Path $PSScriptRoot "..")
try {
  git submodule sync --recursive
  git submodule update --init --recursive
  git submodule status --recursive
}
finally {
  Pop-Location
}
