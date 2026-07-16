# XArm ROS 2 Workspace

A comprehensive ROS 2 workspace for controlling UFACTORY XArm robotic arms with support for bilateral and unilateral teleoperation control.

## Project Overview

This workspace provides a complete integration of UFACTORY XArm robotic arms with ROS 2, featuring:

- **Hardware Integration**: CAN-based communication with XArm controllers
- **Motion Planning**: MoveIt 2 integration for bimanual arm manipulation
- **Teleoperation**: Bilateral and unilateral control modes for remote operation
- **Description**: URDF models with configurable parameters for arm variants
- **Hardware Interface**: ROS 2 hardware abstraction layer for arm control

## Workspace Structure

```
x_air/
├── src/                          # ROS 2 source packages
│   ├── xarm_can/                # CAN communication library (C++)
│   ├── openarm_description/     # Imported OpenArm URDF definitions and models
│   ├── xarm_description/        # URDF definitions and arm models
│   ├── xarm_teleop/             # Teleoperation control nodes
│   │   ├── bin/                 # Compiled control binaries
│   │   ├── config/              # Leader/follower YAML configs
│   │   └── script/              # Launch scripts
│   └── xarm_ros2/               # ROS 2 packages
│       ├── xarm/                # Metapackage
│       ├── xarm_bringup/        # System startup configurations
│       ├── xarm_hardware/       # Hardware interface plugin
│       └── xarm_bimanual_moveit_config/  # MoveIt 2 configuration
├── build/                        # CMake build outputs
├── install/                      # Installed packages
└── log/                          # Build logs
```

## Packages

### openarm_description
**Imported OpenArm URDF definitions and model files**
- Parametric URDF generation via Xacro
- OpenArm-specific meshes and robot configuration
- Imported from `D:\openarm_description` on 2026-07-16

### xarm_description
**Robot URDF definitions and model files**
- Parametric URDF generation via Xacro
- Support for single and bimanual configurations
- XArm v10 arm models with configurable parameters

### xarm_hardware
**ROS 2 Hardware Interface Plugin**
- Implements `hardware_interface::SystemInterface`
- CAN-based communication with XArm controllers
- Joint state publishing and command handling
- Software safe limits enforcement

### xarm_bringup
**System startup and controller management**
- ROS 2 controller configurations
- Joint state broadcaster setup
- Robot state publisher configuration
- Launch utilities for system initialization

### xarm_teleop
**Teleoperation control system**
- **Bilateral Control**: Real-time mirroring between leader and follower arms
- **Unilateral Control**: One-way command transmission from leader to follower
- **Gravity Compensation**: Torque-based gravity compensation
- CAN interface configuration for dual-arm systems

### xarm_can
**Low-level CAN communication library**
- C++ library for XArm CAN protocol
- Message packing/unpacking utilities
- Example code and setup scripts

## Prerequisites

- **OS**: Ubuntu 22.04
- **ROS 2**: Humble 
- **Hardware**: XArm v10 robotic arm(s) with CAN interface
- **Dependencies**: 
  - `ament_cmake` (build system)
  - `rclcpp` (ROS 2 C++ client library)
  - `hardware_interface` (hardware abstraction)
  - `ros2_controllers` (controller framework)
  - `moveit_core` (motion planning)

## Installation

### 1. Clone the Workspace

```bash
git clone <repository_url> ~/xarm_ros2_ws
```

### 2. Install Dependencies

Build and install the CAN library first:

```bash
cd ~/xarm_ros2_ws/src/xarm_can
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build
sudo cmake --install build
```

### 3. Build the Workspace

```bash
cd ~/xarm_ros2_ws
colcon build 
```

### 4. Source the Setup Script

```bash
source ~/xarm_ros2_ws/install/setup.bash
```

## Configuration

### CAN Interface Setup

Configure CAN interfaces on your system:

```bash
ip link show
cd ./src/xarm_can/setup
./setup_can_interfaces.sh
```
```bash
CAN接口配置完成
当前CAN接口状态:
380: can0: <NOARP,UP,LOWER_UP> mtu 72 qdisc pfifo_fast state UP mode DEFAULT group default qlen 10
    link/can 
381: can1: <NOARP,UP,LOWER_UP> mtu 72 qdisc pfifo_fast state UP mode DEFAULT group default qlen 10
    link/can 
382: can2: <NOARP,UP,LOWER_UP> mtu 72 qdisc pfifo_fast state UP mode DEFAULT group default qlen 10
    link/can 
383: can3: <NOARP,UP,LOWER_UP> mtu 72 qdisc pfifo_fast state UP mode DEFAULT group default qlen 10
    link/can 
```
### Leader/Follower Configuration

Edit configuration files in `src/xarm_teleop/config/`:
- `leader.yaml`: Leader arm parameters and calibration
- `follower.yaml`: Follower arm parameters and control gains


## Usage

### Launching Unilateral Control

Launch unilateral teleoperation control for a single arm:

```bash
cd ./src/xarm_teleop
./script/launch_unilateral.sh <arm_side> [leader_can_if] [follower_can_if]
```

**Parameters**:
- `arm_side`: `right_arm` or `left_arm` (required)
- `leader_can_if`: CAN interface for leader arm (optional, defaults: right_arm→can0, left_arm→can2)
- `follower_can_if`: CAN interface for follower arm (optional, defaults: right_arm→can1, left_arm→can3)

**Example**:
```bash
./script/launch_unilateral.sh right_arm can0 can1
```

### Launching Bilateral Control

To be implemented - bilateral control setup with synchronized leader-follower motion.
```bash
./script/launch_unilateral.sh right_arm can0 can1
```
```bash
./script/launch_unilateral.sh left_arm can2 can3
```


## Hardware Connection

### XArm CAN Interface

Each XArm arm requires a CAN interface connection:

```
Physical Setup:
├── Leader Arm → CAN Interface (can0/can2)
└── Follower Arm → CAN Interface (can1/can3)
```

The system supports up to 4 simultaneous CAN connections for bimanual dual-arm configuration

## Troubleshooting

### CAN Interface Not Found

- Check physical CAN connections
- Verify interface is brought up: `ip link show`


### URDF Generation Failed

- Verify `xarm_description` package is installed,  `source install/setup.bash`
- Check Xacro syntax: `xacro --check <xacro_file>`
- Ensure all referenced mesh files exist

## Declaration

This project is modified from [openarm](https://github.com/enactic/OpenArm), [mobile-aloha](https://github.com/MarkFzp/mobile-aloha), and [lerobot](https://github.com/huggingface/lerobot.git). We appreciate their open-source contributions.


