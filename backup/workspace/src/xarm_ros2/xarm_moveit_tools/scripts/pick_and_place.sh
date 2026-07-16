#!/bin/bash

# 夹爪抓取和放置脚本

echo "=== 开始执行夹爪抓取和放置序列 ==="

# 步骤1: 打开左夹爪
echo "步骤1: 打开左夹爪..."
ros2 action send_goal /left_gripper_controller/gripper_cmd control_msgs/action/GripperCommand "{command: {position: 0.025, max_effort: 10.0}}"




# 步骤2: 移动到抓取位置并保存姿态
ros2 run xarm_moveit_tools move_to_pose --group left_arm --mode pose --x 0.44 --y 0.07 --z 0.6 --roll 0 --pitch -1.35 --yaw -3.14 --save-to ./my_pose.txt


# 等待1秒
echo "等待1秒..."
sleep 1


ros2 run xarm_moveit_tools move_to_pose --group left_arm --mode pose --x 0.48 --y 0.07 --z 0.6 --roll 0 --pitch -1.35 --yaw -3.14 --save-to ./my_pose.txt


# 步骤3: 关闭左夹爪（抓取）
echo "步骤3: 关闭左夹爪（抓取）..."
ros2 action send_goal /left_gripper_controller/gripper_cmd control_msgs/action/GripperCommand "{command: {position: 0.004, max_effort: 20.0}}"

# 等待0.5秒
echo "等待0.5秒..."
sleep 0.5

# 步骤4: 回放关节位置并进行调整
echo "步骤4: 回放关节位置并进行调整..."
ros2 run xarm_moveit_tools move_to_pose --group left_arm --mode pose --x 0.48 --y 0.07 --z 0.6 --roll -1.32 --pitch -0.7 --yaw -1.75

echo "步骤1: 打开左夹爪..."
ros2 action send_goal /left_gripper_controller/gripper_cmd control_msgs/action/GripperCommand "{command: {position: 0.025, max_effort: 10.0}}"


ros2 run xarm_moveit_tools move_to_pose --group left_arm --mode pose --x 0.44 --y 0.07 --z 0.6 --roll 0 --pitch -1.35 --yaw -3.14


# 步骤5: 回到home位置
ros2 run xarm_moveit_tools move_to_pose --group left_arm --mode named --state home