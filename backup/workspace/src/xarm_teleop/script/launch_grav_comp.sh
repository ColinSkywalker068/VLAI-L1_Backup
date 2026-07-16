#!/bin/bash
#
# Copyright 2025 Enactic, Inc.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

# ======== Configuration ========
ARM_SIDE=${1:-right_arm}
CAN_ARG=${2:-}
ARM_TYPE=${3:-v10}
SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
PKG_DIR=$(cd "$SCRIPT_DIR/.." && pwd)
URDF_NAME="${ARM_TYPE}_bimanual.urdf"
XACRO_FILE="${ARM_TYPE}.urdf.xacro"
WS_DIR=${XARM_WS_DIR:-"$HOME/xarm_ros2_ws"}
XACRO_PATH="$WS_DIR/src/xarm_description/urdf/robot/$XACRO_FILE"
BIN_PATH="$PKG_DIR/bin/gravity_comp"
# ===============================

if [[ "$ARM_SIDE" != "right_arm" && "$ARM_SIDE" != "left_arm" ]]; then
    echo "[ERROR] Invalid arm_side: $ARM_SIDE"
    echo "Usage: $0 <arm_side: right_arm|left_arm> [leader|follower|can_if] [arm_type]"
    exit 1
fi

# Current verified VLAI L1 wiring:
#   leader right   -> can0
#   leader left    -> can1
#   follower right -> can2
#   follower left  -> can3
case "$ARM_SIDE:$CAN_ARG" in
    right_arm:""|right_arm:leader) CAN_IF="can0" ;;
    left_arm:""|left_arm:leader) CAN_IF="can1" ;;
    right_arm:follower) CAN_IF="can2" ;;
    left_arm:follower) CAN_IF="can3" ;;
    *) CAN_IF="$CAN_ARG" ;;
esac

TMPDIR="/tmp/xarm_urdf_gen_grav_${ARM_SIDE}_${CAN_IF}"
URDF_OUT="$TMPDIR/$URDF_NAME"

# Check workspace
if [ ! -d "$WS_DIR" ]; then
    echo "[ERROR] Could not find workspace at: $WS_DIR" >&2
    echo "We assume the default ROS 2 workspace is ~/xarm_ros2_ws." >&2
    echo "If you are using a different workspace, please update WS_DIR in this launch script." >&2
    exit 1
fi

# Check xarm_description package
if [ ! -d "$WS_DIR/src/xarm_description" ]; then
    echo "[ERROR] Could not find package: $WS_DIR/src/xarm_description" >&2
    echo "Please make sure to clone xarm_description into $WS_DIR/src/" >&2
    exit 1
fi

# Check xacro
if [ ! -f "$XACRO_PATH" ]; then
    echo "[ERROR] Could not find ${XACRO_FILE} under $WS_DIR/src/xarm_description/urdf/robot/" >&2
    exit 1
fi

# Check build binary
if [ ! -f "$BIN_PATH" ]; then
    echo "[ERROR] Compiled binary not found at: $BIN_PATH"
    exit 1
fi

# Generate URDF
echo "[INFO] Generating URDF using xacro..."
# shellcheck source=/dev/null
source "$WS_DIR/install/setup.bash"

mkdir -p "$TMPDIR"
if ! xacro "$XACRO_PATH" bimanual:=true -o "$URDF_OUT"; then
    echo "[ERROR] Failed to generate URDF."
    exit 1
fi

# Run gravity compensation binary
echo "[INFO] Launching gravity compensation..."
echo "[INFO] Arm side: $ARM_SIDE, CAN: $CAN_IF"
"$BIN_PATH" "$ARM_SIDE" "$CAN_IF" "$URDF_OUT"

# Cleanup
echo "[INFO] Cleaning up tmp dir..."
rm -rf "$TMPDIR"
