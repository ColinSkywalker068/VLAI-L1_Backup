#!/bin/bash
# Setup persistent CAN interface naming for xArm bimanual robot
# This script installs a systemd service that renames CAN interfaces at boot

set -eu

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=== xArm Persistent CAN Interface Setup ==="
echo ""

# Check if running as root
if [ "$EUID" -ne 0 ]; then 
    echo "Error: This script must be run as root (use sudo)"
    exit 1
fi

# Install rename script
echo "Installing rename script to /opt/xarm_can/..."
sudo mkdir -p /opt/xarm_can
sudo cp "$SCRIPT_DIR/rename_can_interfaces.sh" /opt/xarm_can/
sudo chmod +x /opt/xarm_can/rename_can_interfaces.sh
echo "  -> Installed /opt/xarm_can/rename_can_interfaces.sh"

# Install systemd service
echo "Installing systemd service..."
sudo cp "$SCRIPT_DIR/xarm-can-rename.service" /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable xarm-can-rename.service
echo "  -> Installed and enabled xarm-can-rename.service"

# Run the rename script now
echo ""
echo "Running CAN interface rename now..."
/opt/xarm_can/rename_can_interfaces.sh

echo ""
echo "=== Setup Complete ==="
echo ""
echo "The CAN interfaces will be automatically renamed at boot:"
echo "  - Left arm device (USB port 0:1.4.1) -> can0"
echo "  - Right arm device (USB port 0:1.4.2) -> can1"
echo ""
echo "To manually rename interfaces, run:"
echo "  sudo /opt/xarm_can/rename_can_interfaces.sh"