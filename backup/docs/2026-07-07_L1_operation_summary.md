# VLAI L1 2026-07-07 调试总结

本文整理 2026-07-07 在 onboard 主机 `/home/sunrise` 上对 VLAI L1 / xArm 双臂系统的主要发现、配置、可用命令和风险点。

## 1. 当前核心结论

- 本机本地控制不依赖 `roboticscenter` SDK。
- 已确认本地可用路线是 `CAN + xarm_teleop + ROS2/xarm_ros2_ws`。
- 官方 `roboticscenter` 文档写了 `pip install roboticscenter` / `pip install roboticscenter[l1]`，但当前公开 PyPI 查不到该包。
- RViz 可以用，但原物理桌面 `x11vnc :0` 下 RViz 会 OpenGL/XCB 崩溃，需要用 TigerVNC 虚拟桌面 `:1`。
- MoveIt 和 unilateral teleop 是两套不同控制链路。
- 真实硬件 MoveIt 还不建议直接执行，因为当前硬件接口激活时会 `enable_all()` 并调用 `return_to_zero()`。

## 2. CAN 映射和本地 teleop

当前验证后的 CAN 映射：

```text
can0 = leader right arm
can1 = leader left arm
can2 = follower right arm
can3 = follower left arm
tmp_can0 = onboard SPI CAN, 不用于 L1 双臂 teleop
```

系统服务使用的 teleop 映射：

```text
left teleop  = leader can1 -> follower can3
right teleop = leader can0 -> follower can2
```

首选启动方式是 systemd 服务：

```bash
sudo systemctl start xarm-teleop-left.service
sudo systemctl start xarm-teleop-right.service
```

停止：

```bash
sudo systemctl stop xarm-teleop-left.service xarm-teleop-right.service
```

健康检查：

```bash
systemctl is-active xarm-teleop-left.service xarm-teleop-right.service

for i in can0 can1 can2 can3; do
  echo "### $i"
  ip -details -statistics link show "$i" | sed -n '1,18p'
done
```

健康状态应为：

```text
teleop service = active
CAN state = ERROR-ACTIVE
bus-off counter 不持续增加
```

如果出现 `ERROR-PASSIVE`、`bus-off`、抖动、异响或异常力，应先停止 teleop，再检查 wiring/power/log。

## 3. unilateral teleop 和 MoveIt 的区别

`unilateral` 是本地遥操作：

```text
leader arm CAN -> unilateral_control -> follower arm CAN
```

特点：

- 人手拖 leader 臂。
- follower 臂实时跟随。
- 直接走 SocketCAN / CAN-FD。
- 不依赖 RViz。
- 不依赖 MoveIt。
- 不依赖 `roboticscenter`。

MoveIt 是 ROS2 运动规划：

```text
RViz / MoveGroup target
-> MoveIt 规划轨迹
-> JointTrajectoryController
-> ros2_control hardware interface
-> CAN hardware
-> real follower arm
```

特点：

- 软件给目标位姿或目标关节角。
- MoveIt 计算轨迹。
- 通过 `joint_trajectory_controller` 执行。
- 适合规划、避障、姿态目标、轨迹执行。
- 不等于手拖遥操作。

## 4. RViz / VNC 发现

最初安装并启动了 `x11vnc` 共享当前物理桌面 `:0`：

```text
VNC physical desktop: 10.209.94.143:5900
password: [REDACTED from public backup]
```

但 RViz 在 `x11vnc :0` 下会因为 X/OpenGL/XCB 问题崩溃，典型日志：

```text
qt.qpa.xcb: QXcbConnection: XCB error: 148
rviz2 exit code -11
```

解决方法是使用 TigerVNC 虚拟桌面 `:1`：

```text
VNC RViz desktop: 10.209.94.143:5901
password: [REDACTED from public backup]
```

TigerVNC 下确认 OpenGL 使用软件渲染：

```text
OpenGL renderer string: llvmpipe
OpenGL version: 4.5
```

启动 RViz/URDF 纯显示时使用：

```bash
cd ~/xarm_ros2_ws
source /opt/ros/humble/setup.bash
source install/setup.bash

export DISPLAY=:1
export XAUTHORITY=/home/sunrise/.Xauthority
export XDG_RUNTIME_DIR=/run/user/1000
export LIBGL_ALWAYS_SOFTWARE=1
export QT_X11_NO_MITSHM=1
export QT_OPENGL=software

ros2 launch xarm_description display_xarm.launch.py arm_type:=v10 bimanual:=true
```

这个 RViz 纯显示模式只做模型可视化：

- 显示 URDF 双臂模型。
- 可用 `joint_state_publisher_gui` 滑条移动虚拟模型。
- 可以看 TF、link、joint、TCP 方向。
- 不连接 CAN。
- 不 enable 电机。
- 不会让真实机械臂运动。

## 5. RoboticsCenter SDK 发现

官方文档确实写了 SDK 安装命令：

```bash
pip install roboticscenter
pip install roboticscenter[l1]
rc connect --device l1
```

官方页面还描述了：

```python
from roboticscenter import L1Robot

robot = L1Robot.connect()
print(robot.session_url)
```

但在本机和公开 PyPI 上的实际验证结果：

```bash
pip index versions roboticscenter
# ERROR: No matching distribution found for roboticscenter

pip download --no-deps 'roboticscenter[l1]'
# ERROR: No matching distribution found for roboticscenter[l1]

curl https://pypi.org/simple/roboticscenter/
# 404 Not Found

curl https://pypi.org/pypi/roboticscenter/json
# {"message": "Not Found"}
```

本机也没有配置私有 pip 源：

```bash
pip config debug
# /etc/pip.conf 不存在
# ~/.pip/pip.conf 不存在
# ~/.config/pip/pip.conf 不存在
```

结论：

- 官网文档和公开 PyPI 发布状态不一致。
- `roboticscenter` 很可能需要厂家提供私有 package index、wheel 文件或账号 token。
- 这个 SDK 不是本地 CAN teleop、RViz、ROS2 MoveIt 的必要条件。
- 如果要用官方 browser teleop / cloud session / SDK data streaming，需要向 RoboticsCenter / SVRC 要安装方式。

可能需要向厂家索取：

```text
private pip index URL
pip extra-index-url
roboticscenter-*.whl
Developer SDK access token
```

## 6. ROS2 MoveIt 怎么用

工作区里已有 MoveIt 配置：

```text
/home/sunrise/xarm_ros2_ws/src/xarm_ros2/xarm_bimanual_moveit_config
/home/sunrise/xarm_ros2_ws/src/xarm_ros2/xarm_moveit_tools
/home/sunrise/xarm_ros2_ws/src/xarm_ros2/xarm_bringup
/home/sunrise/xarm_ros2_ws/src/xarm_ros2/xarm_hardware
```

MoveIt fake hardware 推荐先用：

```bash
cd ~/xarm_ros2_ws
source /opt/ros/humble/setup.bash
source install/setup.bash

export DISPLAY=:1
export XAUTHORITY=/home/sunrise/.Xauthority
export XDG_RUNTIME_DIR=/run/user/1000
export LIBGL_ALWAYS_SOFTWARE=1
export QT_X11_NO_MITSHM=1
export QT_OPENGL=software

ros2 launch xarm_bimanual_moveit_config demo.launch.py use_fake_hardware:=true
```

在 RViz MoveIt 界面里可以：

- 选择 planning group：`left_arm` 或 `right_arm`。
- 设置目标位姿或拖 interactive marker。
- 先点 `Plan` 只看规划。
- fake 模式下可点 `Execute`，只移动虚拟模型。

`xarm_moveit_tools` 提供命令行控制工具。例子：

```bash
ros2 run xarm_moveit_tools move_to_pose --group right_arm --mode relative --dx 0.05 --dz -0.02

ros2 run xarm_moveit_tools move_to_pose --group left_arm --mode cartesian --dx 0.05 --dy -0.03 --dz -0.02

ros2 run xarm_moveit_tools move_to_pose --group right_arm --mode joints --joints 0,0,0,1.5,0,0,0
```

这些工具依赖 `move_group` 已经启动。

## 7. MoveIt 真实硬件风险

真实硬件理论启动命令应指定 follower CAN：

```bash
ros2 launch xarm_bimanual_moveit_config demo.launch.py \
  use_fake_hardware:=false \
  right_can_interface:=can2 \
  left_can_interface:=can3
```

不要直接用默认值，因为默认是：

```text
right_can_interface = can0
left_can_interface = can1
```

这会连接 leader 臂，而不是 follower 臂。

当前不建议直接跑真实硬件 MoveIt，原因是硬件接口：

```text
/home/sunrise/xarm_ros2_ws/src/xarm_ros2/xarm_hardware/src/v10_simple_hardware.cpp
```

在 `on_activate()` 中会执行：

```cpp
xarm_->enable_all();
return_to_zero();
```

这意味着启动 controller 时可能会：

- enable 电机。
- 尝试回零。
- 在未确认方向/零点/安全状态时造成真实机械臂运动。

建议后续先做：

1. 修改或参数化 `return_to_zero()`，默认不要自动回零。
2. 先单臂、低速、短距离、follower-only 测试。
3. 启动前确认 CAN 为 follower：right=`can2`，left=`can3`。
4. 准备好 stop / power cut。
5. 在 RViz 中只 `Plan`，确认轨迹后再考虑 `Execute`。

## 8. 已安装/调整的软件

已确认/使用：

```text
ROS2 Humble
rviz2
x11vnc
TigerVNC
mesa-utils / glxinfo
joint_state_publisher_gui
```

安装 `joint_state_publisher_gui` 后，`display_xarm.launch.py` 可以启动完整的：

```text
robot_state_publisher
joint_state_publisher_gui
rviz2
```

TigerVNC 用于 RViz 虚拟桌面，密码统一设置为：

```text
openarm
```

## 9. 当前进程状态

在写本文档时检查：

```text
没有 unilateral_control 进程
没有 rviz2 进程
没有 robot_state_publisher 进程
没有 joint_state_publisher_gui 进程
没有 move_group / ros2_control_node 进程
没有 x11vnc / Xtigervnc 进程
```

如需重新打开 RViz，需要重新启动 VNC/RViz。

## 10. 推荐下一步

安全优先顺序：

1. 用 `use_fake_hardware:=true` 跑 MoveIt，熟悉 RViz 里的 `Plan` / `Execute`。
2. 不要先跑真实硬件 MoveIt。
3. 先审查并修改 `xarm_hardware` 的自动回零逻辑。
4. 再做 follower-only 的真实硬件 MoveIt 单臂测试。
5. 如果需要 RoboticsCenter cloud/browser SDK，联系厂家索要私有安装方式。

本地 teleop 继续使用 systemd 服务，不需要 RoboticsCenter SDK。
