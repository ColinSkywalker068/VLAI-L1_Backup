#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
除食指外手指收起并感知压力 - RH56F1 灵巧手
=============================================

功能:
1. 将除食指外的所有手指（小拇指、无名指、中指、大拇指弯曲、大拇指旋转）收起来
2. 实时感知并显示各手指的压力数据
3. 当检测到压力超过阈值时自动停止，防止过度挤压

手指索引对照:
- 0: 小拇指 (little)     - 收起
- 1: 无名指 (ring)       - 收起
- 2: 中指 (middle)       - 收起
- 3: 食指 (index)        - 保持张开/不动
- 4: 大拇指弯曲 (thumb_bend) - 收起
- 5: 大拇指旋转 (thumb_rot)  - 收起

使用示例:
    python grasp_with_pressure_monitor.py
    
    # 自定义参数
    python grasp_with_pressure_monitor.py --force-threshold 500 --speed 1500
"""

from rh56f1_hand import RH56F1Hand, create_hand
import time
import argparse
import sys


# ============================================================
# 配置参数
# ============================================================

# 手指角度范围 (来自 rh56f1_hand.py)
# 小指/无名指/中指/食指: 900-1740 (90°-174°)
# 大拇指弯曲: 1100-1350 (110°-135°)
# 大拇指旋转: 600-1800 (60°-180°)

# 收起角度 (最小值 = 完全闭合)
CLOSED_ANGLES = {
    'little': 900,       # 小拇指完全闭合
    'ring': 900,         # 无名指完全闭合
    'middle': 900,       # 中指完全闭合
    'thumb_bend': 1100,  # 大拇指弯曲闭合
    'thumb_rot': 600,    # 大拇指旋转闭合
}

# 食指保持张开的角度
INDEX_OPEN_ANGLE = 1740  # 食指完全张开


def close_fingers_except_index(hand: RH56F1Hand,
                                 force_threshold: int = 400,
                                 speed: int = 1500,
                                 monitor_duration: float = 10.0) -> dict:
    """
    将除食指外的所有手指收起，并实时感知压力
    
    参数:
        hand: 灵巧手对象
        force_threshold: 压力阈值 (克)，超过此值停止继续收拢
        speed: 运动速度 (0-4000)
        monitor_duration: 监控持续时间 (秒)
    
    返回:
        包含最终状态的字典
    """
    
    print("\n" + "=" * 70)
    print("           除食指外手指收起并感知压力")
    print("=" * 70)
    print(f"\n参数配置:")
    print(f"  压力阈值: {force_threshold} g")
    print(f"  运动速度: {speed}")
    print(f"  监控时间: {monitor_duration} 秒")
    print(f"\n手指动作:")
    print(f"  小拇指   → 收起 (900)")
    print(f"  无名指   → 收起 (900)")
    print(f"  中指     → 收起 (900)")
    print(f"  食指     → 保持张开 ({INDEX_OPEN_ANGLE})")
    print(f"  大拇指弯 → 收起 (1100)")
    print(f"  大拇指旋 → 收起 (600)")
    
    # ===== 步骤1: 初始化 =====
    print("\n[步骤1] 清除可能的故障...")
    hand.clear_error()
    time.sleep(0.5)
    
    # ===== 步骤2: 设置力控模式 =====
    print("\n[步骤2] 设置力控参数...")
    
    # 设置力闭环模式 (模式1) 用于精确力控
    hand.set_mode([1, 1, 1, 0, 1, 1])  # 除食指外都用力闭环
    time.sleep(0.2)
    
    # 设置速度
    hand.set_speed([speed, speed, speed, speed, speed, speed])
    time.sleep(0.2)
    
    # 设置力控阈值
    hand.set_force([force_threshold] * 6)
    time.sleep(0.2)
    
    # ===== 步骤3: 记录初始状态 =====
    print("\n[步骤3] 记录初始状态...")
    initial_status = hand.get_all_status()
    print(f"初始角度: {initial_status.angles}")
    print(f"初始受力: {initial_status.forces}")
    
    # ===== 步骤4: 执行收起动作 =====
    print("\n[步骤4] 执行收起动作 (食指保持张开)...")
    
    # 构建目标角度: 除食指外都收起
    target_angles = [
        CLOSED_ANGLES['little'],    # 小拇指
        CLOSED_ANGLES['ring'],      # 无名指
        CLOSED_ANGLES['middle'],    # 中指
        INDEX_OPEN_ANGLE,           # 食指保持张开
        CLOSED_ANGLES['thumb_bend'], # 大拇指弯曲
        CLOSED_ANGLES['thumb_rot'],  # 大拇指旋转
    ]
    
    # 异步发送指令
    hand.move_all_fingers(target_angles, speed=speed, force=force_threshold, wait=False)
    
    # ===== 步骤5: 实时监控压力 =====
    print("\n[步骤5] 实时监控压力数据...")
    print("-" * 70)
    print(f"{'时间':<7} {'小指':<8} {'无名':<8} {'中指':<8} {'食指':<8} {'拇指弯':<8} {'拇指旋':<8}")
    print("-" * 70)
    
    start_time = time.time()
    force_history = []
    contact_detected = {i: False for i in range(6)}
    contact_time = {i: None for i in range(6)}
    
    while time.time() - start_time < monitor_duration:
        status = hand.get_all_status()
        forces = status.forces
        angles = status.angles
        elapsed = time.time() - start_time
        
        # 打印当前受力
        print(f"{elapsed:.1f}s    "
              f"{forces[0]:>5d}g  {forces[1]:>5d}g  {forces[2]:>5d}g  "
              f"{forces[3]:>5d}g  {forces[4]:>5d}g  {forces[5]:>5d}g")
        
        # 记录历史
        force_history.append({
            'time': elapsed,
            'forces': forces.copy(),
            'angles': angles.copy(),
            'statuses': status.statuses.copy(),
        })
        
        # 检测接触 (力控到位停止 或 受力超过阈值)
        for i in [0, 1, 2, 4, 5]:  # 除食指外的手指
            if not contact_detected[i]:
                if status.statuses[i] == 3:  # 力控到位停止
                    contact_detected[i] = True
                    contact_time[i] = elapsed
                    finger_names = ['小拇指', '无名指', '中指', '食指', '拇指弯', '拇指旋']
                    print(f"\n  ✓ {finger_names[i]} 检测到接触! (受力: {forces[i]}g)")
                elif abs(forces[i]) > force_threshold:
                    contact_detected[i] = True
                    contact_time[i] = elapsed
                    finger_names = ['小拇指', '无名指', '中指', '食指', '拇指弯', '拇指旋']
                    print(f"\n  ✓ {finger_names[i]} 受力超过阈值! (受力: {forces[i]}g)")
        
        # 检查是否所有目标手指都已接触
        if all(contact_detected[i] for i in [0, 1, 2, 4, 5]):
            print(f"\n✓ 所有目标手指都已接触物体!")
            break
        
        # 检查是否有异常
        for i in range(6):
            if status.statuses[i] in [5, 6, 7]:  # 异常状态
                finger_names = ['小拇指', '无名指', '中指', '食指', '拇指弯', '拇指旋']
                status_texts = {5: '电流保护', 6: '堵转', 7: '故障'}
                print(f"\n⚠️ {finger_names[i]} 异常: {status_texts.get(status.statuses[i], '未知')}")
                hand.clear_error()
        
        time.sleep(0.15)
    
    print("-" * 70)
    
    # ===== 步骤6: 获取最终状态 =====
    print("\n[步骤6] 获取最终状态...")
    time.sleep(0.3)
    final_status = hand.get_all_status()
    
    print("\n最终状态:")
    print(f"{'手指':<10} {'角度':<10} {'受力(g)':<10} {'电流(mA)':<10} {'状态':<16}")
    print("-" * 60)
    
    finger_names = ['小拇指', '无名指', '中指', '食指', '拇指弯', '拇指旋']
    for i, name in enumerate(finger_names):
        print(f"{name:<10} {final_status.angles[i]:<10} {final_status.forces[i]:<10} "
              f"{final_status.currents[i]:<10} {final_status.fingers[i].status_text:<16}")
    
    # ===== 步骤7: 总结 =====
    print("\n[步骤7] 接触总结:")
    contact_count = sum(1 for i in [0, 1, 2, 4, 5] if contact_detected[i])
    print(f"  检测到接触的手指: {contact_count}/5")
    
    for i in [0, 1, 2, 4, 5]:
        if contact_detected[i]:
            print(f"  ✓ {finger_names[i]} - 接触时间: {contact_time[i]:.2f}s")
        else:
            print(f"  ✗ {finger_names[i]} - 未检测到接触")
    
    print("\n" + "=" * 70)
    print("                    动作完成")
    print("=" * 70)
    
    return {
        'contact_count': contact_count,
        'contact_detected': contact_detected,
        'contact_time': contact_time,
        'final_status': final_status,
        'force_history': force_history,
    }


def continuous_pressure_monitor(hand: RH56F1Hand, duration: float = 30.0):
    """
    持续压力监控模式 - 用于观察压力变化
    
    参数:
        hand: 灵巧手对象
        duration: 监控持续时间 (秒)
    """
    print("\n" + "=" * 70)
    print("              持续压力监控模式")
    print("=" * 70)
    print(f"监控时间: {duration} 秒 (按 Ctrl+C 可提前退出)")
    print("-" * 70)
    print(f"{'时间':<7} {'小指':<8} {'无名':<8} {'中指':<8} {'食指':<8} {'拇指弯':<8} {'拇指旋':<8} | {'状态'}")
    print("-" * 70)
    
    start_time = time.time()
    
    try:
        while time.time() - start_time < duration:
            status = hand.get_all_status()
            forces = status.forces
            elapsed = time.time() - start_time
            
            # 状态摘要
            status_summary = []
            for i in range(6):
                if status.statuses[i] == 3:
                    status_summary.append('F')  # Force reached
                elif status.statuses[i] == 2:
                    status_summary.append('P')  # Position reached
                elif status.statuses[i] in [0, 1]:
                    status_summary.append('M')  # Moving
                else:
                    status_summary.append('?')
            
            print(f"{elapsed:.1f}s    "
                  f"{forces[0]:>5d}g  {forces[1]:>5d}g  {forces[2]:>5d}g  "
                  f"{forces[3]:>5d}g  {forces[4]:>5d}g  {forces[5]:>5d}g  | "
                  f"{''.join(status_summary)}")
            
            time.sleep(0.2)
            
    except KeyboardInterrupt:
        print("\n\n监控已手动停止")
    
    print("-" * 70)


def demo_sequence(hand: RH56F1Hand):
    """
    演示完整序列: 张开 → 收起(除食指) → 监控 → 释放
    """
    print("\n" + "#" * 70)
    print("# 演示: 完整操作序列")
    print("#" * 70)
    
    # 1. 初始张开
    print("\n[1] 张开所有手指...")
    hand.open_all(speed=2000, wait=True)
    time.sleep(1)
    
    # 2. 收起除食指外的手指
    print("\n[2] 收起除食指外的手指...")
    result = close_fingers_except_index(
        hand=hand,
        force_threshold=400,
        speed=1500,
        monitor_duration=8.0
    )
    
    # 3. 保持并监控
    print("\n[3] 保持并监控压力变化...")
    time.sleep(3)
    continuous_pressure_monitor(hand, duration=5.0)
    
    # 4. 释放
    print("\n[4] 释放 - 张开所有手指...")
    hand.open_all(speed=2000, wait=True)
    time.sleep(1)
    
    print("\n演示完成!")


# ============================================================
# 主程序
# ============================================================

if __name__ == "__main__":
    # 解析命令行参数
    parser = argparse.ArgumentParser(description='除食指外手指收起并感知压力')
    parser.add_argument('--port', type=str, default='/dev/ttyUSB0',
                        help='串口地址 (默认: /dev/ttyUSB0)')
    parser.add_argument('--hand-id', type=int, default=1,
                        help='灵巧手ID (默认: 1)')
    parser.add_argument('--force-threshold', type=int, default=400,
                        help='压力阈值 (克) (默认: 400)')
    parser.add_argument('--speed', type=int, default=1500,
                        help='运动速度 (默认: 1500)')
    parser.add_argument('--monitor-time', type=float, default=10.0,
                        help='监控时间 (秒) (默认: 10)')
    parser.add_argument('--mode', type=str, default='grasp',
                        choices=['grasp', 'monitor', 'demo'],
                        help='运行模式: grasp=收起手指, monitor=仅监控, demo=演示序列')
    
    args = parser.parse_args()
    
    # 连接灵巧手
    print(f"正在连接到灵巧手 (port={args.port}, id={args.hand_id})...")
    hand = RH56F1Hand(port=args.port, hand_id=args.hand_id)
    
    if not hand.connect():
        print("连接失败，请检查串口配置")
        sys.exit(1)
    
    try:
        if args.mode == 'grasp':
            # 收起除食指外的手指
            result = close_fingers_except_index(
                hand=hand,
                force_threshold=args.force_threshold,
                speed=args.speed,
                monitor_duration=args.monitor_time
            )
            
        elif args.mode == 'monitor':
            # 仅监控模式
            continuous_pressure_monitor(hand, duration=args.monitor_time)
            
        elif args.mode == 'demo':
            # 演示模式
            demo_sequence(hand)
            
    except KeyboardInterrupt:
        print("\n\n用户中断操作")
        hand.stop(emergency=False)
    except Exception as e:
        print(f"\n出错: {e}")
        import traceback
        traceback.print_exc()
    finally:
        hand.disconnect()
        print("\n程序结束")