import rclpy
from rclpy.node import Node
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint
from builtin_interfaces.msg import Duration
import sys

class XArmSimpleController(Node):
    def __init__(self):
        super().__init__('xarm_simple_controller')
        # 创建发布者，目标是左手轨迹控制器
        self.publisher_ = self.create_publisher(
            JointTrajectory, 
            '/left_joint_trajectory_controller/joint_trajectory', 
            10)
        
    def send_move_cmd(self):
        msg = JointTrajectory()
        # 必须匹配 URDF 中的关节名称
        msg.joint_names = [
            'xarm_left_joint1', 'xarm_left_joint2', 'xarm_left_joint3',
            'xarm_left_joint4', 'xarm_left_joint5', 'xarm_left_joint6', 'xarm_left_joint7'
        ]

        point = JointTrajectoryPoint()
        # 设定一个测试动作：肩膀稍微抬起，肘部弯曲
        point.positions = [0.0, 0.2, 0.0, 0.4, 0.0, 0.0, 0.0]
        # 设定动作执行时间（秒）
        point.time_from_start = Duration(sec=2, nanosec=0)
        
        msg.points.append(point)
        
        self.get_logger().info('正在发送指令：左手抬臂...')
        self.publisher_.publish(msg)

def main(args=None):
    rclpy.init(args=args)
    controller = XArmSimpleController()
    
    # 稍微等一下确保发布者已连接
    import time
    time.sleep(0.5)
    
    controller.send_move_cmd()
    
    # 运行一下处理回调，然后退出
    rclpy.spin_once(controller, timeout_sec=1.0)
    
    controller.get_logger().info('指令已送达，脚本退出。')
    controller.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()
