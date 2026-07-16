#!/bin/bash
# Rename VLAI L1 CAN interfaces based on USB port location.
# Expected peak_usb mapping:
#   1-1.4.1 -> can0  leader right
#   1-1.4.2 -> can1  leader left
#   1-1.4.3 -> can2  follower right
#   1-1.4.4 -> can3  follower left

set -eu

ip_cmd() {
    if [ "$(id -u)" -eq 0 ]; then
        ip "$@"
    else
        sudo ip "$@"
    fi
}

get_usb_path() {
    local iface=$1
    udevadm info -q property -p "/sys/class/net/$iface" 2>/dev/null | grep "^ID_PATH=" | cut -d= -f2
}

target_name_for_path() {
    case "$1" in
        "platform-xhci-hcd.2.auto-usb-0:1.4.1:1.0") echo can0 ;;
        "platform-xhci-hcd.2.auto-usb-0:1.4.2:1.0") echo can1 ;;
        "platform-xhci-hcd.2.auto-usb-0:1.4.3:1.0") echo can2 ;;
        "platform-xhci-hcd.2.auto-usb-0:1.4.4:1.0") echo can3 ;;
        "platform-34050000.spi-cs-0") echo tmp_can0 ;;
        *) echo "" ;;
    esac
}

wait_seconds=${XARM_CAN_RENAME_WAIT:-3}
sleep "$wait_seconds"

echo "=== VLAI L1 CAN Interface Renaming ==="

workdir=$(mktemp -d /tmp/xarm-can-rename.XXXXXX)
trap 'rm -rf "$workdir"' EXIT
plan="$workdir/plan"
: > "$plan"

idx=0
for iface in $(ls /sys/class/net/ | grep -E '^(can|tmp_can)' || true); do
    usb_path=$(get_usb_path "$iface" || true)
    target=$(target_name_for_path "$usb_path")
    echo "Found: $iface at $usb_path target=${target:-unmanaged}"
    if [ -n "$target" ]; then
        temp="xctmp$idx"
        echo "$iface $temp $target" >> "$plan"
        idx=$((idx + 1))
    fi
done

if [ ! -s "$plan" ]; then
    echo "No managed CAN interfaces found."
    exit 0
fi

echo "Step 1: move managed interfaces to temporary names"
while read -r iface temp target; do
    if [ -e "/sys/class/net/$iface" ]; then
        ip_cmd link set "$iface" down 2>/dev/null || true
        ip_cmd link set "$iface" name "$temp"
        echo "  $iface -> $temp"
    fi
done < "$plan"

echo "Step 2: move temporary names to final names"
while read -r iface temp target; do
    if [ -e "/sys/class/net/$temp" ]; then
        ip_cmd link set "$temp" down 2>/dev/null || true
        ip_cmd link set "$temp" name "$target"
        echo "  $temp -> $target"
    fi
done < "$plan"

echo "=== Final CAN interface status ==="
ip -d link show | grep -E '^[0-9]+: (can|tmp_can)' || true
