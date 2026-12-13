$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
function Invoke-Native { param([string]$Exe,[string[]]$Arguments) & $Exe @Arguments; if ($LASTEXITCODE -ne 0) { throw "$Exe failed: $LASTEXITCODE" } }
Invoke-Native 'py' @('-3.12','-m','venv','.venv')
$Python = Join-Path (Get-Location) '.venv\Scripts\python.exe'
Invoke-Native $Python @('-m','pip','install','-r','backend/requirements-dev.txt')
Invoke-Native $Python @('-m','pip','check')
Invoke-Native $Python @('scripts/init_env.py')
Invoke-Native $Python @('-m','pytest','backend/tests','-q')
