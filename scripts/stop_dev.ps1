$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
docker compose --profile ai --profile workers down
if ($LASTEXITCODE -ne 0) { throw 'Compose stop failed' }
