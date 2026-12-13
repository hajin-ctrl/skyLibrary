$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
py -3.12 scripts/init_env.py
if ($LASTEXITCODE -ne 0) { throw 'Environment setup failed' }
docker compose config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Compose config failed' }
docker compose up -d --build
if ($LASTEXITCODE -ne 0) { throw 'Compose start failed' }
Write-Host 'Development liveness: http://127.0.0.1:8000/api/v1/health (or configured API_PORT)'
