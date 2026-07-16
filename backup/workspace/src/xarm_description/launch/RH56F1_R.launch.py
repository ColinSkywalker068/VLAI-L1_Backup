"""
============================================
RH56F1_R 灵巧手启动文件
============================================
用于在RViz中可视化灵巧手模型
============================================
"""
import launch
import launch.actions
import launch.substitutions
import launch_ros.actions
import launch_ros.parameter_descriptions
from ament_index_python.packages import get_package_share_directory
import os

def generate_launch_description():
    # 获取包路径
    pkg_share_dir = get_package_share_directory('xarm_description')
    
    # 文件路径
    xacro_file_path = os.path.join(pkg_share_dir, 'urdf', 'RH56F1_R', 'RH56F1_R.xacro')
    rviz_config_path = os.path.join(pkg_share_dir, 'rviz', 'right.rviz')
    controller_config_path = os.path.join(pkg_share_dir, 'config', 'hand', 'RH56F1_R', 'RH56F1_R_controllers.yaml')

    # 声明参数
    declare_model_arg = launch.actions.DeclareLaunchArgument(
        name='model',
        default_value=xacro_file_path,
        description='灵巧手URDF/xacro模型路径'
    )
    
    declare_rvizconfig_arg = launch.actions.DeclareLaunchArgument(
        name='rvizconfig',
        default_value=rviz_config_path,
        description='RViz配置文件路径'
    )
    
    declare_use_gui_arg = launch.actions.DeclareLaunchArgument(
        name='use_gui',
        default_value='true',
        description='是否使用GUI控制'
    )
    
    declare_use_controller_arg = launch.actions.DeclareLaunchArgument(
        name='use_controller',
        default_value='false',
        description='是否启动控制器'
    )

    # 处理xacro
    xacro_command = launch.substitutions.Command(
        ['xacro ', launch.substitutions.LaunchConfiguration('model')]
    )
    
    robot_description_value = launch_ros.parameter_descriptions.ParameterValue(
        xacro_command,
        value_type=str
    )

    # robot_state_publisher节点
    robot_state_publisher_node = launch_ros.actions.Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        name='robot_state_publisher',
        parameters=[{'robot_description': robot_description_value}],
        output='screen'
    )

    # joint_state_publisher_gui节点
    joint_state_publisher_gui_node = launch_ros.actions.Node(
        package='joint_state_publisher_gui',
        executable='joint_state_publisher_gui',
        name='joint_state_publisher_gui',
        condition=launch.conditions.IfCondition(
            launch.substitutions.LaunchConfiguration('use_gui')
        ),
        output='screen'
    )

    # joint_state_publisher节点（无GUI）
    joint_state_publisher_node = launch_ros.actions.Node(
        package='joint_state_publisher',
        executable='joint_state_publisher',
        name='joint_state_publisher',
        condition=launch.conditions.IfCondition(
            launch.substitutions.NotSubstitution(
                launch.substitutions.LaunchConfiguration('use_gui')
            )
        ),
        output='screen'
    )

    # RViz节点
    rviz_node = launch_ros.actions.Node(
        package='rviz2',
        executable='rviz2',
        name='rviz2',
        arguments=['-d', launch.substitutions.LaunchConfiguration('rvizconfig')],
        output='screen'
    )

    # 控制器管理器（可选）
    controller_manager_node = launch_ros.actions.Node(
        package='controller_manager',
        executable='ros2_control_node',
        name='controller_manager',
        parameters=[
            {'robot_description': robot_description_value},
            controller_config_path
        ],
        condition=launch.conditions.IfCondition(
            launch.substitutions.LaunchConfiguration('use_controller')
        ),
        output='screen'
    )

    # 关节状态广播器
    joint_state_broadcaster_spawner = launch.actions.ExecuteProcess(
        cmd=['ros2', 'control', 'load_controller', '--set-state', 'active', 'joint_state_broadcaster'],
        condition=launch.conditions.IfCondition(
            launch.substitutions.LaunchConfiguration('use_controller')
        ),
        output='screen'
    )

    # 轨迹控制器
    trajectory_controller_spawner = launch.actions.ExecuteProcess(
        cmd=['ros2', 'control', 'load_controller', '--set-state', 'active', 'RH56F1_R_trajectory_controller'],
        condition=launch.conditions.IfCondition(
            launch.substitutions.LaunchConfiguration('use_controller')
        ),
        output='screen'
    )

    return launch.LaunchDescription([
        declare_model_arg,
        declare_rvizconfig_arg,
        declare_use_gui_arg,
        declare_use_controller_arg,
        robot_state_publisher_node,
        joint_state_publisher_gui_node,
        joint_state_publisher_node,
        rviz_node,
        controller_manager_node,
        joint_state_broadcaster_spawner,
        trajectory_controller_spawner,
    ])