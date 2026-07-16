#!/usr/bin/env python3
"""右臂归零示例 - 使用 moveit_ros_planning_interface 替代 moveit_commander"""
import sys
import rclpy
from rclpy.node import Node
from moveit_ros_planning_interface import MoveGroupInterface

def main():
    rclpy.init()
    node = rclpy.create_node('right_arm_home')
    
    # 初始化 MoveGroup
    move_group = MoveGroupInterface(node, "right_arm")
    
    # 打印当前状态
    print("当前关节角度:", move_group.get_current_joint_values())
    print("当前末端位姿:", move_group.get_current_pose())
    
    # 移动到 home 位置
    move_group.set_named_target("home")
    plan = move_group.go(wait=True)
    
    # 停止运动
    move_group.stop()
    
    print("右臂已归零!")
    
    rclpy.shutdown()

if __name__ == '__main__':
    main()