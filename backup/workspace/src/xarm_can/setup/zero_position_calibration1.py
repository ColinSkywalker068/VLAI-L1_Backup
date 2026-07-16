#!/usr/bin/env python3
import time
import numpy as np
import xarm_can as oa  # 确保已安装编译好的 xarm_can python 模块 

def interpolate_motion(xarm, comp, joint_idx, delta_rad, kp=150.0, kd=2.5, interp_time=3.0):
    """
    线性插值控制函数：从当前位置平滑移动指定的弧度 [cite: 519]。
    """
    # 获取当前电机的实时位置 [cite: 535]
    xarm.recv_all()
    motors = comp.get_motors()
    q0 = motors[joint_idx].get_position()
    q_target = q0 + float(delta_rad)
    
    print(f"[运行] 关节 {joint_idx} 当前位置: {q0:.4f} rad, 目标增量: {delta_rad:.4f} rad")
    
    n_steps = 100
    dt = interp_time / n_steps
    
    for i in range(n_steps + 1):
        alpha = i / n_steps
        # 计算当前步的目标位置
        q = q0 + (q_target - q0) * alpha
        # 发送 MIT 控制指令 [cite: 519, 536]
        # 参数顺序: (关节索引, MITParam(Kp, Kd, q, dq, tau))
        comp.mit_control_one(joint_idx, oa.MITParam(kp, kd, q, 0.0, 0.0))
        
        # 必须循环接收反馈以维持 CAN 通信稳定 [cite: 520]
        xarm.recv_all()
        time.sleep(dt)

def main():
    # 1. 初始化 XArm (使用 can1 接口，开启 CAN-FD) [cite: 533, 560]
    # 根据 V10 配置，左臂通常连接在 can1 
    can_port = 'can1' 
    use_fd = True
    xarm = oa.XArm(can_port, use_fd) [cite: 534]
    
    # 2. 初始化左臂电机配置 (V10 默认参数) [cite: 534, 567]
    # 电机类型: J1, J2 均为 DM8009 [cite: 28, 566]
    motor_types = [
        oa.MotorType.DM8009, oa.MotorType.DM8009, oa.MotorType.DM4340, 
        oa.MotorType.DM4340, oa.MotorType.DM4310, oa.MotorType.DM4310, oa.MotorType.DM4310
    ]
    send_ids = [0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07] [cite: 29, 567]
    recv_ids = [0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17] [cite: 30, 567]
    
    xarm.init_arm_motors(motor_types, send_ids, recv_ids) [cite: 534]
    xarm.set_callback_mode_all(oa.CallbackMode.STATE) [cite: 534]
    
    try:
        print("正在使能电机...")
        xarm.enable_all() [cite: 534]
        time.sleep(0.5)
        
        # 获取左臂组件 [cite: 535]
        left_arm = xarm.get_arm()
        
        # 3. 设置位移参数
        # 目标：向外移动 20 度
        # 在左臂 J2 (索引 1) 中，正值代表向外摆动 [cite: 518, 532]
        angle_deg = 20
        delta_rad = np.deg2rad(angle_deg)
        
        # 4. 执行移动
        # 注意：这里使用了较高的 Kp (150.0) 以确保侧向运动有力 [cite: 536]
        interpolate_motion(xarm, left_arm, joint_idx=1, delta_rad=delta_rad)
        
        print(f"移动完成。电机已向外偏转 {angle_deg} 度。")
        time.sleep(1)
        
    except KeyboardInterrupt:
        print("\n检测到用户中断")
    finally:
        # 安全退出：去使能电机 
        xarm.disable_all()
        print("电机已停用，脚本退出。")

if __name__ == "__main__":
    main()
