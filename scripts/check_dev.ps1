$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$Python = Join-Path (Get-Location) '.venv\Scripts\python.exe'
& $Python -m pip check
if ($LASTEXITCODE -ne 0) { throw 'pip check failed' }
& $Python -m pytest backend/tests -q
if ($LASTEXITCODE -ne 0) { throw 'tests failed' }
& $Python scripts/validate_api_contract.py
if ($LASTEXITCODE -ne 0) { throw 'API contract validation failed' }
& $Python -m alembic -c backend/alembic.ini heads
if ($LASTEXITCODE -ne 0) { throw 'Alembic check failed' }
