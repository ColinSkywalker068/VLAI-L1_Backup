# VLAI L1 control-stack backup

This repository preserves the control software and deployed runtime configuration
from the VLAI L1 onboard computer. The core snapshot was assembled on 2026-07-16
(Asia/Shanghai) from the live host at `/home/sunrise`, with one additional ROS 2
description package imported the same day from `D:\openarm_description`.

## Contents

- `backup/workspace/src/xarm_can`: SocketCAN and Damiao motor support code.
- `backup/workspace/src/openarm_description`: imported OpenArm URDF/Xacro, meshes, and configuration.
- `backup/workspace/src/xarm_description`: URDF/Xacro, meshes, and robot configuration.
- `backup/workspace/src/xarm_ros2`: ROS 2 hardware, bringup, and MoveIt support.
- `backup/workspace/src/xarm_teleop`: teleoperation launch scripts, configuration, and ARM64 binaries.
- `backup/workspace/hand`: RH56F1 hand-control utilities.
- `backup/runtime`: deployed `/opt` wrappers plus systemd, modprobe, and udev configuration.
- `backup/docs`: onboard operation and safety notes.

Generated `build`, `install`, and `log` trees are intentionally excluded. User
credentials, shell history, SSH data, ROS logs, editor state, and temporary files
are also excluded.

## Important source limitation

The live `xarm_teleop` package contains launch scripts and precompiled AArch64
binaries, but not the C++ source used to build `unilateral_control`,
`bilateral_control`, `gravity_comp`, or `unilateral_control_ros2`. Those binaries
are backed up here exactly as found. Recover the original controller source from
the vendor/development repository before attempting substantive controller
changes.

## Active unilateral teleoperation chain

The deployed systemd services call:

1. `backup/runtime/systemd/xarm-teleop-{left,right}.service`
2. `backup/runtime/opt/xarm_teleop/launch_unilateral_rt.sh`
3. `backup/workspace/src/xarm_teleop/script/launch_unilateral.sh`
4. `backup/workspace/src/xarm_teleop/bin/unilateral_control`

The safe stop hook is
`backup/runtime/opt/xarm_teleop/disable_unilateral_pair.sh`.

Do not deploy files from this repository directly onto a robot without reviewing
the onboard safety notes and confirming the CAN mapping for that machine.
