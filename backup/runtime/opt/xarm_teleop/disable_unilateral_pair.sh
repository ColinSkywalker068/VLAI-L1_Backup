#!/bin/bash
set -eo pipefail

ARM_SIDE=${1:-right_arm}
LEADER_CAN_IF=${2:-}
FOLLOWER_CAN_IF=${3:-}

case "$ARM_SIDE" in
    right_arm)
        LEADER_CAN_IF=${LEADER_CAN_IF:-can0}
        FOLLOWER_CAN_IF=${FOLLOWER_CAN_IF:-can2}
        ;;
    left_arm)
        LEADER_CAN_IF=${LEADER_CAN_IF:-can1}
        FOLLOWER_CAN_IF=${FOLLOWER_CAN_IF:-can3}
        ;;
    *) exit 0 ;;
esac

for iface in "$LEADER_CAN_IF" "$FOLLOWER_CAN_IF"; do
    if ip link show "$iface" >/dev/null 2>&1; then
        ip link set "$iface" up 2>/dev/null || true
        for id in 1 2 3 4 5 6 7 8; do
            frame=$(printf "%03X##1FFFFFFFFFFFFFFFD" "$id")
            cansend "$iface" "$frame" >/dev/null 2>&1 || true
            sleep 0.03
        done
        ip link set "$iface" down 2>/dev/null || true
    fi
done
