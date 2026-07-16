#!/usr/bin/env python3
"""
锁死部分关节移动到目标姿态示例
演示如何在MoveIt2中锁定特定关节，同时规划其他关节的运动到目标位姿

使用方法:
    # 基本用法 - 锁死前3个关节，移动到指定位姿
    python3 locked_joint_demo.py --x 0.5 --y 0.0 --z 0.3 --roll 0.0 --pitch 0.0 --yaw 0.0
    
    # 指定锁定的关节索引（从0开始）
    python3 locked_joint_demo.py --x 0.5 --y 0.0 --z 0.3 --lock-joints 0,1,2
    
    # 指定机械臂
    python3 locked_joint_demo.py --arm right_arm --x 0.5 --y 0.0 --z 0.3
    
    # 使用关节角度目标而非位姿
    python3 locked_joint_demo.py --joint-targets 0.0,0.0,0.0,1.0,0.5,0.0,0.0 --lock-joints 0,1,2
"""
import sys
import argparse
import rclpy
from rclpy.node import Node
from moveit_ros_planning_interface import MoveGroupInterface
from geometry_msgs.msg import Pose


def parse_args():
    parser = argparse.ArgumentParser(description='锁死部分关节移动到目标姿态')
    
    # 机械臂选择
    parser.add_argument('--arm', type=str, default='right_arm',
                        choices=['left_arm', 'right_arm'],
                        help='选择机械臂 (默认: right_arm)')
    
    # 目标位姿参数
    parser.add_argument('--x', type=float, default=None, help='目标X坐标')
    parser.add_argument('--y', type=float, default=None, help='目标Y坐标')
    parser.add_argument('--z', type=float, default=None, help='目标Z坐标')
    parser.add_argument('--roll', type=float, default=0.0, help='目标Roll角度 (弧度)')
    parser.add_argument('--pitch', type=float, default=0.0, help='目标Pitch角度 (弧度)')
    parser.add_argument('--yaw', type=float, default=0.0, help='目标Yaw角度 (弧度)')
    
    # 锁定的关节
    parser.add_argument('--lock-joints', type=str, default='0,1,2',
                        help='要锁定的关节索引，用逗号分隔 (默认: 0,1,2)')
    
    # 关节角度目标模式
    parser.add_argument('--joint-targets', type=str, default=None,
                        help='直接指定所有关节目标角度，用逗号分隔 (7个值)')
    
    # 规划参数
    parser.add_argument('--planning-time', type=float, default=5.0,
                        help='规划时间上限 (秒)')
    parser.add_argument('--attempts', type=int, default=10,
                        help='规划尝试次数')
    
    return parser.parse_args()


def euler_to_quaternion(roll, pitch, yaw):
    """将欧拉角转换为四元数"""
    import math
    cy = math.cos(yaw * 0.5)
    sy = math.sin(yaw * 0.5)
    cp = math.cos(pitch * 0.5)
    sp = math.sin(pitch * 0.5)
    cr = math.cos(roll * 0.5)
    sr = math.sin(roll * 0.5)
    
    qw = cr * cp * cy + sr * sp * sy
    qx = sr * cp * cy - cr * sp * sy
    qy = cr * sp * cy + sr * cp * sy
    qz = cr * cp * sy - sr * sp * cy
    
    return [qx, qy, qz, qw]


def demo_with_pose_target(arm_name, target_pose, locked_joint_indices, planning_time, attempts):
    """使用位姿目标进行关节锁定演示"""
    rclpy.init()
    node = rclpy.create_node('locked_joint_pose_demo')
    
    # 初始化MoveGroup
    move_group = MoveGroupInterface(node, arm_name)
    
    # 获取当前状态
    current_joints = move_group.get_current_joint_values()
    joint_names = move_group.get_active_joints()
    
    print(f"\n{'='*60}")
    print(f"机械臂: {arm_name}")
    print(f"关节名称: {joint_names}")
    print(f"当前关节角度: {[round(j, 4) for j in current_joints]}")
    print(f"当前末端位姿: {move_group.get_current_pose()}")
    print(f"锁定关节索引: {locked_joint_indices}")
    print(f"{'='*60}\n")
    
    # 设置规划参数
    move_group.set_planning_time(planning_time)
    move_group.set_num_planning_attempts(attempts)
    
    # 显示锁定和可动的关节
    print("关节状态:")
    for i, name in enumerate(joint_names):
        if i in locked_joint_indices:
            print(f"  [锁定] {name} = {current_joints[i]:.4f}")
        else:
            print(f"  [可动] {name} (当前: {current_joints[i]:.4f})")
    
    # 设置位姿目标
    pose_target = Pose()
    pose_target.position.x = target_pose[0]
    pose_target.position.y = target_pose[1]
    pose_target.position.z = target_pose[2]
    quat = euler_to_quaternion(target_pose[3], target_pose[4], target_pose[5])
    pose_target.orientation.x = quat[0]
    pose_target.orientation.y = quat[1]
    pose_target.orientation.z = quat[2]
    pose_target.orientation.w = quat[3]
    
    print(f"\n目标位姿:")
    print(f"  位置: x={target_pose[0]:.4f}, y={target_pose[1]:.4f}, z={target_pose[2]:.4f}")
    print(f"  姿态: roll={target_pose[3]:.4f}, pitch={target_pose[4]:.4f}, yaw={target_pose[5]:.4f}")
    
    move_group.set_pose_target(pose_target)
    
    # 规划
    print("\n正在规划...")
    plan = move_group.plan()
    
    if plan[0]:
        print("规划成功！")
        print("是否执行运动？(y/n): ", end="")
        # 自动执行，无需用户输入
        print("自动执行运动...")
        move_group.execute(plan[1], wait=True)
        print("运动完成！")
    else:
        print("规划失败！")
        print("可能原因:")
        print("  1. 锁定的关节限制了可达性")
        print("  2. 目标位姿超出工作空间")
        print("  3. 尝试减少锁定的关节数量")
    
    move_group.stop()
    move_group.clear_pose_targets()
    
    print(f"\n{'='*60}")
    
    rclpy.shutdown()
    
    return plan[0]


def demo_with_joint_targets(arm_name, target_joints, locked_joint_indices, planning_time, attempts):
    """使用关节角度目标进行关节锁定演示"""
    rclpy.init()
    node = rclpy.create_node('locked_joint_joint_demo')
    
    # 初始化MoveGroup
    move_group = MoveGroupInterface(node, arm_name)
    
    # 获取当前状态
    current_joints = move_group.get_current_joint_values()
    joint_names = move_group.get_active_joints()
    
    print(f"\n{'='*60}")
    print(f"机械臂: {arm_name}")
    print(f"关节名称: {joint_names}")
    print(f"当前关节角度: {[round(j, 4) for j in current_joints]}")
    print(f"锁定关节索引: {locked_joint_indices}")
    print(f"{'='*60}\n")
    
    # 设置规划参数
    move_group.set_planning_time(planning_time)
    move_group.set_num_planning_attempts(attempts)
    
    # 验证关节索引
    if len(target_joints) != len(joint_names):
        print(f"错误: 目标关节数量 ({len(target_joints)}) 与机械臂关节数量 ({len(joint_names)}) 不匹配")
        rclpy.shutdown()
        return False
    
    # 检查锁定关节的值是否与当前值匹配
    print("关节状态检查:")
    for i in locked_joint_indices:
        if i < len(joint_names):
            diff = abs(target_joints[i] - current_joints[i])
            if diff > 0.01:
                print(f"  [警告] {joint_names[i]}: 目标值 {target_joints[i]:.4f} 与当前值 {current_joints[i]:.4f} 不同")
                print(f"           锁定关节应保持当前值，将自动修正为当前值")
                target_joints[i] = current_joints[i]
            else:
                print(f"  [锁定] {joint_names[i]} = {current_joints[i]:.4f}")
    
    for i in range(len(joint_names)):
        if i not in locked_joint_indices:
            print(f"  [可动] {joint_names[i]}: {current_joints[i]:.4f} -> {target_joints[i]:.4f}")
    
    # 设置关节目标
    target_dict = {joint_names[i]: target_joints[i] for i in range(len(joint_names))}
    move_group.set_joint_value_target(target_dict)
    
    # 规划
    print("\n正在规划...")
    plan = move_group.plan()
    
    if plan[0]:
        print("规划成功！")
        print("自动执行运动...")
        move_group.execute(plan[1], wait=True)
        print("运动完成！")
    else:
        print("规划失败！")
        print("可能原因:")
        print("  1. 锁定的关节限制了可达性")
        print("  2. 目标关节组合无法达到期望的末端位姿")
        print("  3. 尝试减少锁定的关节数量")
    
    move_group.stop()
    
    print(f"\n{'='*60}")
    
    rclpy.shutdown()
    
    return plan[0]


def main():
    args = parse_args()
    
    # 解析锁定关节索引
    locked_joint_indices = [int(x) for x in args.lock_joints.split(',')]
    
    print(f"\n{'#'*60}")
    print(f"# 锁死关节运动演示")
    print(f"{'#'*60}")
    print(f"机械臂: {args.arm}")
    print(f"锁定关节: {locked_joint_indices}")
    
    if args.joint_targets is not None:
        # 关节角度目标模式
        target_joints = [float(x) for x in args.joint_targets.split(',')]
        print(f"模式: 关节角度目标")
        print(f"目标关节: {target_joints}")
        success = demo_with_joint_targets(
            args.arm, target_joints, locked_joint_indices,
            args.planning_time, args.attempts
        )
    else:
        # 位姿目标模式
        if args.x is None or args.y is None or args.z is None:
            print("错误: 使用位姿目标模式时，必须指定 --x, --y, --z 参数")
            print("示例: python3 locked_joint_demo.py --x 0.5 --y 0.0 --z 0.3")
            sys.exit(1)
        
        target_pose = [args.x, args.y, args.z, args.roll, args.pitch, args.yaw]
        print(f"模式: 位姿目标")
        print(f"目标位姿: x={args.x}, y={args.y}, z={args.z}")
        print(f"目标姿态: roll={args.roll}, pitch={args.pitch}, yaw={args.yaw}")
        success = demo_with_pose_target(
            args.arm, target_pose, locked_joint_indices,
            args.planning_time, args.attempts
        )
    
    if success:
        print("\n✓ 演示成功完成！")
    else:
        print("\n✗ 演示失败，请调整参数后重试")


if __name__ == '__main__':
    main()