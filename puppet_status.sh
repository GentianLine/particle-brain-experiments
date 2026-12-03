#!/usr/bin/env bash
# Quick status for the running puppet experiment (run from experiments/)
cd "$(dirname "$0")"
echo "=== process ==="
ps -p "$(cat puppet_run.pid 2>/dev/null)" -o pid,etime,rss,cmd --no-headers 2>/dev/null || echo "(not running — finished or stopped)"
echo ""
echo "=== raw progress per task (states/~4000) ==="
ls -d results/puppet_* results/auton_* results/deadbody_* 2>/dev/null | while read d; do
  n=$(ls "$d"/state_*.pbz 2>/dev/null | wc -l); shots=$(ls "$d"/screenshots/*.png 2>/dev/null | wc -l)
  printf "%-22s %5s/4000  shots=%s%s\n" "$(basename $d)" "$n" "$shots" "$([ -f "$d/metrics.npz" ] && echo ' [salvaged]')"
done
echo ""
echo "=== last log lines ==="; tail -6 puppet_run.log
