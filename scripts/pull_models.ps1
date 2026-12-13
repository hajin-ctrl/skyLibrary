$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
docker compose --profile ai up -d ollama
if ($LASTEXITCODE -ne 0) { throw 'Ollama startup failed' }
$Ready = $false
for ($i = 0; $i -lt 30; $i++) {
    docker compose exec -T ollama ollama list 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) { $Ready = $true; break }
    Start-Sleep -Seconds 2
}
if (-not $Ready) { throw 'Ollama not ready' }
foreach ($Model in @('qwen2.5:7b','bge-m3')) {
    docker compose exec -T ollama ollama pull $Model
    if ($LASTEXITCODE -ne 0) { throw 'Model pull failed' }
}
docker compose exec -T ollama ollama list
if ($LASTEXITCODE -ne 0) { throw 'Model list failed' }
