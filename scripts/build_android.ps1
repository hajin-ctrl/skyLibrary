$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '../android')
$Version = gradle --version
if ($LASTEXITCODE -ne 0 -or -not ($Version -match '^Gradle 8\.9$')) { throw 'Gradle 8.9 required' }
gradle --no-daemon assembleDebug
if ($LASTEXITCODE -ne 0) { throw 'Android build failed' }
