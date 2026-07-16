#!/bin/bash
# Rename CAN interfaces based on USB port location
# This script should run after USB CAN devices are initialized

set -eu

echo "=== xArm CAN Interface Renaming Script ==="
echo ""

# Function to get the USB port path for a CAN interface
get_usb_path() {
    local iface=$1
    udevadm info -q property -p /sys/class/net/$iface 2>/dev/null | grep "^ID_PATH=" | cut -d= -f2
}

# Wait for interfaces to appear
sleep 2

# Find the target interfaces
LEFT_IFACE=""
RIGHT_IFACE=""
SPI_IFACE=""

for iface in $(ls /sys/class/net/ | grep can); do
    usb_path=$(get_usb_path "$iface" 2>/dev/null || echo "")
    echo "Found: $iface at $usb_path"
    
    case "$usb_path" in
        "platform-xhci-hcd.2.auto-usb-0:1.4.1:1.0")
            LEFT_IFACE="$iface"
            ;;
        "platform-xhci-hcd.2.auto-usb-0:1.4.2:1.0")
            RIGHT_IFACE="$iface"
            ;;
        "platform-34050000.spi-cs-0")
            SPI_IFACE="$iface"
            ;;
    esac
done

echo ""
echo "Target interfaces:"
echo "  Left arm (should be can0): $LEFT_IFACE"
echo "  Right arm (should be can1): $RIGHT_IFACE"
echo "  SPI device: $SPI_IFACE"
echo ""

# Step 1: Rename ALL interfaces to temp names first
echo "Step 1: Renaming all interfaces to temporary names..."
for iface in $(ls /sys/class/net/ | grep can); do
    sudo ip link set "$iface" down 2>/dev/null || true
    sudo ip link set "$iface" name "tmp_$iface" 2>/dev/null || echo "  Warning: Could not rename $iface"
done

sleep 1

# Step 2: Rename target interfaces to can0 and can1
echo "Step 2: Renaming target interfaces..."

if [ -n "$LEFT_IFACE" ]; then
    sudo ip link set "tmp_$LEFT_IFACE" down 2>/dev/null || true
    sudo ip link set "tmp_$LEFT_IFACE" name can0 2>/dev/null && echo "  $LEFT_IFACE -> can0" || echo "  Failed to rename $LEFT_IFACE to can0"
fi

if [ -n "$RIGHT_IFACE" ]; then
    sudo ip link set "tmp_$RIGHT_IFACE" down 2>/dev/null || true
    sudo ip link set "tmp_$RIGHT_IFACE" name can1 2>/dev/null && echo "  $RIGHT_IFACE -> can1" || echo "  Failed to rename $RIGHT_IFACE to can1"
fi

# Step 3: Rename remaining temp interfaces back to original names
echo "Step 3: Restoring remaining interfaces..."
for tmp_iface in $(ls /sys/class/net/ | grep tmp_can); do
    original_name="${tmp_iface#tmp_}"
    sudo ip link set "$tmp_iface" down 2>/dev/null || true
    sudo ip link set "$tmp_iface" name "$original_name" 2>/dev/null || echo "  Warning: Could not restore $tmp_iface"
done

echo ""
echo "=== Final CAN interface status ==="
ip link show | grep can