cmake_minimum_required(VERSION 3.22)
project(xarm_moveit_tools)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# Enable C++17
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Find dependencies
find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(moveit_common REQUIRED)
find_package(moveit_ros_planning_interface REQUIRED)
find_package(moveit_msgs REQUIRED)
find_package(tf2_geometry_msgs REQUIRED)
find_package(tf2_eigen REQUIRED)
find_package(Eigen3 REQUIRED)
find_package(ament_index_cpp REQUIRED)
find_package(yaml-cpp REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(control_msgs REQUIRED)

# Build the get_joint_states executable (simple, no MoveIt dependency)
add_executable(get_joint_states
  tools/get_joint_states.cpp
)

ament_target_dependencies(get_joint_states
  rclcpp
  sensor_msgs
)

# Install the get_joint_states executable
install(TARGETS get_joint_states
  DESTINATION lib/${PROJECT_NAME}
)

# Build the move_to_pose executable
add_executable(move_to_pose
  tools/move_to_pose.cpp
)

target_compile_definitions(move_to_pose PRIVATE
  "EIGEN_MPL2_ONLY"
)

ament_target_dependencies(move_to_pose
  rclcpp
  geometry_msgs
  moveit_ros_planning_interface
  moveit_common
  moveit_msgs
  tf2_geometry_msgs
  tf2_eigen
  ament_index_cpp
  control_msgs
)

target_link_libraries(move_to_pose
  Eigen3::Eigen
  yaml-cpp
)

# Install the executable
install(TARGETS move_to_pose
  DESTINATION lib/${PROJECT_NAME}
)

# Install Python scripts
install(PROGRAMS
  tools/get_tf_pose.py
  tools/replay_joints.py
  DESTINATION lib/${PROJECT_NAME}
)

ament_package()

