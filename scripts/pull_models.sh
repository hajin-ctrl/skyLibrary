#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose --profile ai up -d ollama
ready=false
for attempt in $(seq 1 30); do
    if docker compose exec -T ollama ollama list >/dev/null 2>&1; then ready=true; break; fi
    sleep 2
done
[[ "$ready" == true ]] || { echo 'Ollama not ready'; exit 1; }
for model in qwen2.5:7b bge-m3; do docker compose exec -T ollama ollama pull "$model"; done
docker compose exec -T ollama ollama list
