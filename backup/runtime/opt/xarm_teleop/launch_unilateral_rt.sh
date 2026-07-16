#!/bin/bash
set -eo pipefail

ARM_SIDE=${1:-right_arm}
LEADER_CAN_IF=${2:-}
FOLLOWER_CAN_IF=${3:-}
RT_PRIORITY=${XARM_RT_PRIORITY:-20}

case "$ARM_SIDE" in
    right_arm)
        LEADER_CAN_IF=${LEADER_CAN_IF:-can0}
        FOLLOWER_CAN_IF=${FOLLOWER_CAN_IF:-can2}
        ;;
    left_arm)
        LEADER_CAN_IF=${LEADER_CAN_IF:-can1}
        FOLLOWER_CAN_IF=${FOLLOWER_CAN_IF:-can3}
        ;;
    *)
        echo "Usage: $0 <right_arm|left_arm> [leader_can] [follower_can]" >&2
        exit 2
        ;;
esac

/opt/xarm_can/set_cpu_performance.sh >/dev/null 2>&1 || true

for iface in "$LEADER_CAN_IF" "$FOLLOWER_CAN_IF"; do
    ip link set "$iface" down 2>/dev/null || true
    ip link set "$iface" type can bitrate 1000000 dbitrate 5000000 fd on restart-ms 100
    ip link set "$iface" up
done

cd /home/sunrise/xarm_ros2_ws/src/xarm_teleop
source /home/sunrise/xarm_ros2_ws/install/setup.bash
exec chrt -f "$RT_PRIORITY" ./script/launch_unilateral.sh "$ARM_SIDE" "$LEADER_CAN_IF" "$FOLLOWER_CAN_IF"
