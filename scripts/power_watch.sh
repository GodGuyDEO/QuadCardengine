#!/bin/bash
# QuadCardengine: flushed power/thermal logger. Run DURING any GPU load.
# Usage: ./power_watch.sh [seconds]   (default 120)
# Output: results/power.log -- survives a hard reset, unlike a live monitor.
SECS=${1:-120}
LOG="$(cd "$(dirname "$0")/.." && pwd)/results/power.log"
mkdir -p "$(dirname "$LOG")"
echo "=== power_watch start $(date -Is) duration=${SECS}s ===" >> "$LOG"
echo "Current limits (verify after ANY reboot):" >> "$LOG"
nvidia-smi --query-gpu=index,power.limit --format=csv,noheader >> "$LOG"
END=$(( $(date +%s) + SECS ))
while [ "$(date +%s)" -lt "$END" ]; do
  printf '%s ' "$(date -Is)" >> "$LOG"
  nvidia-smi --query-gpu=index,power.draw,temperature.gpu,utilization.gpu,memory.used \
    --format=csv,noheader,nounits | tr '\n' ';' >> "$LOG"
  printf '\n' >> "$LOG"
  sync
  sleep 2
done
echo "=== power_watch end $(date -Is) ===" >> "$LOG"
echo "Log: $LOG"
