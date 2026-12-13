#!/usr/bin/env bash
# No request URLs, headers, credentials, raw logs, or user data in monitor output.
set -euo pipefail
DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
: "${SKY_STAGE_DIR:?}"
port=$(awk -F= '$1=="STAGE_PORT" {print $2}' "$SKY_STAGE_DIR/compose.env")
[[ "$port" =~ ^[0-9]+$ ]] || exit 2
bad=0
for route in health ready; do
  code=$(curl --max-time 5 --silent --output /dev/null --write-out '%{http_code}' "http://127.0.0.1:$port/api/v1/$route") || code=000
  printf '%s=%s\n' "$route" "$code"; [[ $code == 200 ]] || bad=1
done
# Limit output to non-sensitive service names/status, not command or env.
"$DIR/stage.sh" ps -a --format '{{.Service}} {{.State}} {{.Health}}'
"$DIR/stage.sh" stats --no-stream --format '{{.Name}} CPU={{.CPUPerc}} MEM={{.MemUsage}}' || bad=1
printf 'host_load='; cut -d' ' -f1-3 /proc/loadavg
printf 'disk_percent='; df -P "$SKY_STAGE_DIR" | awk 'NR==2 {print $5}'
printf 'memory_kib='; awk '/^MemTotal:|^MemAvailable:/ {printf "%s%s ",$1,$2} END {print ""}' /proc/meminfo
if command -v nvidia-smi >/dev/null; then nvidia-smi --query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu --format=csv,noheader || bad=1; else echo 'gpu=unavailable'; fi
exit "$bad"
