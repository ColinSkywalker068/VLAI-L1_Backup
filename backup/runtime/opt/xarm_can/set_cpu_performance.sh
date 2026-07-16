#!/bin/bash
set -euo pipefail

if command -v cpupower >/dev/null 2>&1; then
    cpupower frequency-set -g performance >/dev/null 2>&1 || true
fi

for governor in /sys/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_governor; do
    [ -f "$governor" ] || continue
    echo performance > "$governor" 2>/dev/null || true
done

for governor in /sys/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_governor; do
    [ -f "$governor" ] || continue
    cpu=${governor%/cpufreq/scaling_governor}
    echo "$(basename "$cpu") $(cat "$governor")"
done
