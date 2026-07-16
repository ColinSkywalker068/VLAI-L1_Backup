# xarm_moveit_tools

MoveIt2 笛卡尔坐标控制工具，用于 xarm 机械臂。

通过 MoveIt2 的 MoveGroupInterface 实现以下控制模式：
- **pose**: 移动到绝对笛卡尔位姿（位置 + 四元数姿态）
- **relative**: 相对笛卡尔位移移动（Δx, Δy, Δz, Δroll, Δpitch, Δyaw）
- **cartesian**: 沿笛卡尔直线路径移动（computeCartesianPath，保证末端走直线）
- **named**: 移动到 SRDF 中定义的命名状态（如 "home", "hands_up"）
- **joints**: 移动到指定关节角度

## 控制链路

```
move_to_pose (本工具) → MoveIt2 MoveGroup (笛卡尔/关节规划)
    → JointTrajectoryController (轨迹按时步分解)
    → XArm_v10HW (硬件接口: position命令 → MIT控制参数)
    → xarm_can (CAN通信)
    → 达妙电机 (物理执行)
```

## 编译方法

### 前提条件

确保已安装以下 ROS2 包：
```bash
# Install MoveIt2 (if not already installed)
sudo apt install ros-${ROS_DISTRO}-moveit
sudo apt install ros-${ROS_DISTRO}-moveit_ros_planning_interface
sudo apt install ros-${ROS_DISTRO}-moveit_ros_move_group
```

### 编译

```bash
# 进入工作空间
cd ~/xarm_ros2_ws

# Source ROS2 environment
source /opt/ros/${ROS_DISTRO}/setup.bash

# 编译 (仅编译 xarm_moveit_tools 包及其依赖)
colcon build --packages-select xarm_moveit_tools

# Source 编译结果
source install/setup.bash
```

如果编译整个工作空间：
```bash
colcon build
source install/setup.bash
```

## 使用方法

### 第1步：启动 MoveIt2 + ros2_control

必须先启动 MoveIt2 demo，它会同时启动 MoveGroup、ros2_control 和控制器：

```bash
# 启动双臂 MoveIt2 demo（真实硬件）
ros2 launch xarm_bimanual_moveit_config demo.launch.py

# 或者使用 fake hardware（仿真模式，无需真实机械臂）
ros2 launch xarm_bimanual_moveit_config demo.launch.py use_fake_hardware:=true
```

### 第2步：运行控制命令

等 MoveIt2 demo 启动完成后（约 5-10 秒），即可运行控制命令：

#### 相对位移（关节空间规划，路径可能不是直线）
```bash
# 右臂向前移动 5cm，向下移动 2cm
ros2 run xarm_moveit_tools move_to_pose --group right_arm --mode relative --dx 0.05 --dz -0.02

# 左臂向右移动 3cm，旋转 yaw 10度(0.1745 rad)
ros2 run xarm_moveit_tools move_to_pose --group left_arm --mode relative --dy 0.03 --dyaw 0.1745
```

#### 笛卡尔直线路径（末端走直线）
```bash
# 右臂沿直线向前移动 10cm
ros2 run xarm_moveit_tools move_to_pose --group right_arm --mode cartesian --dx 0.1

# 左臂沿直线向右下方移动
ros2 run xarm_moveit_tools move_to_pose --group left_arm --mode cartesian --dx 0.05 --dy -0.03 --dz -0.02
```

#### 绝对位姿
```bash
# 右臂移动到指定笛卡尔坐标 (x=0.3, y=0.2, z=0.5)，姿态为单位四元数
ros2 run xarm_moveit_tools move_to_pose --group right_arm --mode pose \
    --x 0.3 --y 0.2 --z 0.5 --qx 0 --qy 0 --qz 0 --qw 1
```

#### 命名状态
```bash
# 移动到 home 位置
ros2 run xarm_moveit_tools move_to_pose --group right_arm --mode named --state home

# 移动到 hands_up 位置
ros2 run xarm_moveit_tools move_to_pose --group left_arm --mode named --state hands_up
```

#### 关节角度
```bash
# 直接指定7个关节角度（弧度，逗号分隔）
ros2 run xarm_moveit_tools move_to_pose --group right_arm --mode joints \
    --joints 0,0,0,1.5,0,0,0
```

#### 调整速度
```bash
# 使用更高的速度和加速度（注意安全！）
ros2 run xarm_moveit_tools move_to_pose --group right_arm --mode relative \
    --dx 0.05 --velocity 0.5 --acceleration 0.3
```

### 参数说明

| 参数 | 说明 | 默认值 |
|---|---|---|
| `--group` | 规划组：`left_arm` 或 `right_arm` | `right_arm` |
| `--mode` | 控制模式：`pose`, `relative`, `cartesian`, `named`, `joints` | `relative` |
| `--x/y/z` | 绝对目标位置 (米) | `0.0` |
| `--qx/qy/qz/qw` | 绝对目标姿态 (四元数) | `0/0/0/1` |
| `--dx/dy/dz` | 相对位移 (米) | `0.0` |
| `--droll/dpitch/dyaw` | 相对旋转 (弧度) | `0.0` |
| `--state` | 命名状态名 | `home` |
| `--joints` | 关节角度 (弧度，逗号分隔) | - |
| `--velocity` | 速度缩放因子 0.0-1.0 | `0.3` |
| `--acceleration` | 加速度缩放因子 0.0-1.0 | `0.2` |

### 查看帮助
```bash
ros2 run xarm_moveit_tools move_to_pose --help
```

## 注意事项

1. **安全第一**：默认速度和加速度缩放因子较低（0.3 和 0.2），确保安全运行。只有在确认环境安全后才可提高速度。

2. **启动顺序**：必须先启动 MoveIt2 demo（`demo.launch.py`），然后才能运行本工具。本工具依赖 MoveGroup 节点进行规划。

3. **相对位移 vs 笛卡尔直线路径**：
   - `--mode relative`：使用关节空间规划，MoveIt2 会找到一条关节路径到达目标位姿，但末端轨迹**可能不是直线**
   - `--mode cartesian`：使用 `computeCartesianPath()` 规划，保证末端执行器沿**直线**运动，但如果路径中有碰撞或不可达区域，可能只完成部分路径

4. **IK求解**：如果规划失败提示"No IK solution"，说明目标位姿超出了机械臂的工作空间，请调整目标位置。

5. **碰撞检测**：MoveIt2 默认启用碰撞检测。如果规划失败，可能是目标位姿会导致自碰撞或与环境碰撞。

6. **仿关节角度模式**（`--mode joints`）是绕过笛卡尔规划的直接关节控制方式，适合调试和精确定位。
