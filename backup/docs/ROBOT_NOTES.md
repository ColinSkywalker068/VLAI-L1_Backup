# VLAI Robotics AIR - 记录

> 创建日期: 2026-03-20
> 主控: sunrise@192.168.127.10 (RDK X5)
> 4条臂: 2套主从 (Leader+Follower) × 左右

---

## 硬件配置

### CAN 接口映射（USB 端口固定，CAN 编号重启后可能变）

| USB 端口 | 物理臂 |
|---------|--------|
| 1-1.4.1 | 主机右臂 (Leader Right) |
| 1-1.4.2 | 主机左臂 (Leader Left) |
| 1-1.4.3 | 从机右臂 (Follower Right) |
| 1-1.4.4 | 从机左臂 (Follower Left) |
| spi5.0  | 板载 CAN（未使用） |

**注意：** 每次重启后 CAN 编号可能偏移！spi5.0 有时占 can0 导致 USB 适配器从 can1 开始。必须用以下命令确认：
```bash
for i in 0 1 2 3 4; do echo -n "can$i → "; ip -d link show can$i 2>/dev/null | grep -o 'parentdev [^ ]*'; done
```

### 电机型号（v10_simple_hardware.hpp）

| 关节 | 电机 | vMax (rad/s) | tMax (Nm) |
|------|------|-------------|-----------|
| J1-J2 | DM8009 | 45 | 54 |
| J3-J4 | DM4340 | 8 | 28 |
| J5-J7 + Gripper | DM4310 | 30 | 10 |

### 关节方向

- J1 正方向 = 向前（所有臂相同）
- J2 正方向 = 向右（左臂会撞身体，左臂用负方向）

---

## 已知问题和解决方案

### 问题1: CAN 编号重启后偏移

- **现象**: 板载 SPI CAN 有时占 can0
- **影响**: 遥操/测试的 CAN 参数全错
- **解决**: 每次重启后先确认映射再操作
- **长期**: 应设置 udev 规则固定绑定

### 问题2: 电机故障状态 (bit7 置位)

- **现象**: 电机响应 data[0] 高位为1 (如 0x93)，关节松弛不受控
- **原因**: 错误 CAN 命令或碰撞触发电机保护
- **清除**: 逐个电机 disable→200ms→disable→200ms→enable（不能快速批量发）

### 问题3: CAN ERROR-PASSIVE / Transmit buffer full

- **现象**: tx_err=128，程序崩溃或电机锁死
- **原因**: 高频发送超过 USB 适配器处理能力，或碰撞导致 CAN 信号干扰
- **预防**: CAN 配置加 restart-ms 100；程序发送加 try/except 保护
- **恢复**: ip link set down/up 重置接口；必要时 killall python3

### 问题4: 工厂 setup_can_interfaces.sh 只配 can0-can3

- CAN 偏移后第4个 USB 适配器在 can4，需额外配置

### 问题5: ⚠ 启动暴动（严重安全问题）

- **现象**: 控制程序启动瞬间手臂暴力运动
- **根因**: 第一帧 MIT 命令直接发送目标位置，臂实际不在该位置，Kp=240 产生巨大扭矩
- **修复要求**:
  1. 启动前必须读取各电机实际位置
  2. 从实际位置用 ≥3 秒余弦混合过渡到目标轨迹
  3. 永远不要假设臂在零位（disable 后会因重力漂移）

### 问题6: python-can 长时间运行导致系统崩溃

- **现象**: python-can 4线程 100Hz 运行约 39 分钟后主控硬崩溃
- **根因**: kcan USB 驱动在 python-can 高频通信下触发内核 BUG (sleeping in atomic context)
- **证据**: 原厂 C++ 遥操作无此问题，仅 python3 进程触发
- **解决**: 长时间测试应用 C++ 实现（调用 xarm_can 库）

### 问题7: 速度前馈在低频控制下引起抖动

- **现象**: 加入 MIT 速度前馈后抖动更明显
- **根因**: python-can 实际控制频率仅 ~39Hz，速度前馈导致帧间过冲振荡
- **结论**: 速度前馈需 ≥100Hz，当前 python-can 下应禁用 (vel=0)

---

## 标准操作流程

```bash
# 1. 确认 CAN 映射（每次重启后必须）
for i in 0 1 2 3 4; do echo -n "can$i → "; ip -d link show can$i 2>/dev/null | grep -o 'parentdev [^ ]*'; done

# 2. 配置 CAN 接口
cd ~/xarm_ros2_ws/src/xarm_can/setup
sudo ./setup_can_interfaces.sh
# 如果 USB 适配器在 can4，额外配置:
sudo ip link set can4 type can bitrate 1000000 dbitrate 5000000 fd on restart-ms 100
sudo ip link set can4 up
# 补充 restart-ms（工厂脚本未设）:
for i in 0 1 2 3; do sudo ip link set can$i down; sudo ip link set can$i type can bitrate 1000000 dbitrate 5000000 fd on restart-ms 100; sudo ip link set can$i up; done

# 3. 清除电机故障（如有）
# 逐个 disable→200ms→disable→200ms→enable

# 4. 归零
# python3 /tmp/return_to_zero.py <can_right_leader> <can_left_leader> <can_right_follower> <can_left_follower>

# 5. 启动遥操作（参数用实际 CAN 编号）
cd ~/xarm_ros2_ws/src/xarm_teleop
./script/launch_unilateral.sh right_arm <leader_right_can> <follower_right_can>
./script/launch_unilateral.sh left_arm <leader_left_can> <follower_left_can>
```

---

## MIT 控制协议参考

每个电机一帧 CAN FD 命令 (8 bytes):
- q (position): 目标位置 ±12.5 rad (16-bit)
- dq (velocity): 目标速度 ±vMax rad/s (12-bit)
- kp: 位置刚度 0~500 (12-bit)
- kd: 阻尼 0~5 (12-bit, 注意不是50)
- tau: 力矩前馈 ±tMax Nm (12-bit)

电机输出: τ = kp×(q_target-q_actual) + kd×(dq_target-dq_actual) + tau

官方增益: Kp=[240,240,240,240,24,31,25,16]  Kd=[3,3,3,3,0.2,0.2,0.2,0.2]

特殊命令:
- 0xFFFFFFFFFFFFFFFC = enable
- 0xFFFFFFFFFFFFFFFD = disable
- 0xFFFFFFFFFFFFFFFE = set zero
