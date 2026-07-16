#!/usr/bin/env python3
"""
Get TF transform pose (xyz + quaternion) between two frames.

Usage:
    ros2 run xarm_moveit_tools get_tf_pose.py --source <source_frame> --target <target_frame>

Example:
    ros2 run xarm_moveit_tools get_tf_pose.py --source world --target xarm_left_link7
"""

import sys
import argparse
import math
import rclpy
from rclpy.node import Node
from tf2_ros import Buffer, TransformListener


class TFPoseGetter(Node):
    def __init__(self, source_frame, target_frame):
        super().__init__('get_tf_pose')
        self.source_frame = source_frame
        self.target_frame = target_frame
        
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)
        
        # Wait for transform
        self.get_logger().info(f"Waiting for transform: {source_frame} -> {target_frame}...")
        
        timer = self.create_timer(0.5, self.check_transform)
        self.timer = timer
        
    def check_transform(self):
        if self.tf_buffer.can_transform(self.source_frame, self.target_frame, rclpy.time.Time()):
            self.timer.cancel()
            self.get_transform()
            rclpy.shutdown()
        else:
            self.get_logger().info("Transform not available yet...")
    
    def get_transform(self):
        try:
            transform = self.tf_buffer.lookup_transform(
                self.source_frame, 
                self.target_frame,
                rclpy.time.Time()
            )
            
            trans = transform.transform.translation
            rot = transform.transform.rotation
            
            print("\n=== TF Transform Pose ===")
            print(f"Source frame: {self.source_frame}")
            print(f"Target frame: {self.target_frame}")
            print(f"\nPosition (xyz):")
            print(f"  x: {trans.x:.6f}")
            print(f"  y: {trans.y:.6f}")
            print(f"  z: {trans.z:.6f}")
            print(f"\nOrientation (quaternion):")
            print(f"  qx: {rot.x:.6f}")
            print(f"  qy: {rot.y:.6f}")
            print(f"  qz: {rot.z:.6f}")
            print(f"  qw: {rot.w:.6f}")
            
            # Also compute RPY angles for convenience using manual calculation
            def quaternion_to_euler(x, y, z, w):
                # Roll (x-axis rotation)
                sinr_cosp = 2 * (w * x + y * z)
                cosr_cosp = 1 - 2 * (x * x + y * y)
                roll = math.atan2(sinr_cosp, cosr_cosp)
                
                # Pitch (y-axis rotation)
                sinp = 2 * (w * y - z * x)
                if abs(sinp) >= 1:
                    pitch = math.copysign(math.pi / 2, sinp)
                else:
                    pitch = math.asin(sinp)
                
                # Yaw (z-axis rotation)
                siny_cosp = 2 * (w * z + x * y)
                cosy_cosp = 1 - 2 * (y * y + z * z)
                yaw = math.atan2(siny_cosp, cosy_cosp)
                
                return roll, pitch, yaw
            
            euler = quaternion_to_euler(rot.x, rot.y, rot.z, rot.w)
            print(f"\nOrientation (RPY in radians):")
            print(f"  roll:  {euler[0]:.6f}")
            print(f"  pitch: {euler[1]:.6f}")
            print(f"  yaw:   {euler[2]:.6f}")
            
            euler_deg = [e * 180.0 / 3.14159265359 for e in euler]
            print(f"\nOrientation (RPY in degrees):")
            print(f"  roll:  {euler_deg[0]:.2f}")
            print(f"  pitch: {euler_deg[1]:.2f}")
            print(f"  yaw:   {euler_deg[2]:.2f}")
            print("=" * 30)
            
        except Exception as e:
            self.get_logger().error(f"Failed to get transform: {e}")
            rclpy.shutdown()


def main():
    parser = argparse.ArgumentParser(description='Get TF transform pose between two frames')
    parser.add_argument('--source', type=str, default='world',
                        help='Source frame (default: world)')
    parser.add_argument('--target', type=str, default='xarm_left_link7',
                        help='Target frame (default: xarm_left_link7)')
    
    args = parser.parse_args()
    
    rclpy.init()
    node = TFPoseGetter(args.source, args.target)
    rclpy.spin(node)


if __name__ == '__main__':
    main()