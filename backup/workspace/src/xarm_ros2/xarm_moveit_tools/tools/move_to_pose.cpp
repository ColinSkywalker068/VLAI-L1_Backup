#include <algorithm>
#include <atomic>
#include <chrono>
#include <csignal>
#include <fstream>
#include <functional>
#include <iomanip>
#include <iostream>
#include <map>
#include <memory>
#include <sstream>
#include <string>
#include <vector>

#include <rclcpp/rclcpp.hpp>
#include <control_msgs/msg/joint_trajectory_controller_state.hpp>
#include <geometry_msgs/msg/pose.hpp>
#include <geometry_msgs/msg/pose_stamped.hpp>
#include <tf2_geometry_msgs/tf2_geometry_msgs.hpp>
#include <tf2_eigen/tf2_eigen.hpp>

#include <moveit/move_group_interface/move_group_interface.h>
#include <moveit/planning_scene_interface/planning_scene_interface.h>
#include <ament_index_cpp/get_package_share_directory.hpp>
#include <yaml-cpp/yaml.h>

// Global signal handler
static std::atomic<bool> g_running{true};

void signal_handler(int signum) {
  std::cout << "\nInterrupt signal (" << signum << ") received. Stopping..." << std::endl;
  g_running = false;
}

// ==================== Helper Functions ====================

/**
 * Check if the target joints are close enough to the current joints to skip execution
 */
bool is_already_at_target(const std::vector<double>& current_joints, 
                          const std::vector<double>& target_joints, 
                          double tolerance = 0.01) { // ~0.5 degrees tolerance
  if (current_joints.size() != target_joints.size()) return false;
  for (size_t i = 0; i < current_joints.size(); ++i) {
    if (std::abs(current_joints[i] - target_joints[i]) > tolerance) {
      return false;
    }
  }
  return true;
}

/**
 * Print current end-effector pose.
 */
void print_current_pose(const moveit::planning_interface::MoveGroupInterface& move_group) {
  geometry_msgs::msg::PoseStamped current_pose = move_group.getCurrentPose();
  const auto& p = current_pose.pose;
  std::cout << "Current EE pose (frame: " << current_pose.header.frame_id << "):" << std::endl;
  std::cout << "  Position:    x=" << p.position.x << " y=" << p.position.y << " z=" << p.position.z << std::endl;
  std::cout << "  Orientation: qx=" << p.orientation.x << " qy=" << p.orientation.y
            << " qz=" << p.orientation.z << " qw=" << p.orientation.w << std::endl;

  // Also print as Euler angles for readability
  tf2::Quaternion q(p.orientation.x, p.orientation.y, p.orientation.z, p.orientation.w);
  double roll, pitch, yaw;
  tf2::Matrix3x3(q).getRPY(roll, pitch, yaw);
  std::cout << "  Euler (rad): roll=" << roll << " pitch=" << pitch << " yaw=" << yaw << std::endl;
  std::cout << "  Euler (deg): roll=" << (roll * 180.0 / M_PI) << " pitch=" << (pitch * 180.0 / M_PI)
            << " yaw=" << (yaw * 180.0 / M_PI) << std::endl;
}

/**
 * Print current joint values.
 */
void print_current_joints(const moveit::planning_interface::MoveGroupInterface& move_group) {
  std::vector<double> joint_values = move_group.getCurrentJointValues();
  const std::vector<std::string>& joint_names = move_group.getJointNames();
  std::cout << "Current joint positions:" << std::endl;
  for (size_t i = 0; i < joint_names.size() && i < joint_values.size(); ++i) {
    std::cout << "  " << joint_names[i] << ": " << joint_values[i] << " rad"
              << " (" << (joint_values[i] * 180.0 / M_PI) << " deg)" << std::endl;
  }
}

/**
 * Plan and execute a motion plan. Returns true if successful.
 */
bool plan_and_execute(moveit::planning_interface::MoveGroupInterface& move_group,
                      const std::string& mode_label,
                      bool filter_partial = false) {
  std::cout << "\n=== Planning (" << mode_label << ") ===" << std::endl;

  moveit::planning_interface::MoveGroupInterface::Plan plan;

  // Set planning parameters for better success rate
  move_group.setPlanningTime(5.0);       // 5 seconds planning time
  move_group.setNumPlanningAttempts(3);   // Try 3 different plans
  move_group.setMaxVelocityScalingFactor(0.3);  // 30% of max velocity (safe)
  move_group.setMaxAccelerationScalingFactor(0.2);  // 20% of max acceleration (safe)

  auto plan_result = move_group.plan(plan);
  if (plan_result == moveit::core::MoveItErrorCode::SUCCESS) {
    std::cout << "Planning successful! Trajectory has " << plan.trajectory_.joint_trajectory.points.size()
              << " waypoints." << std::endl;

    // ---- Filter out non-moving joints (Partial Trajectory) ----
    if (filter_partial) {
      if (!plan.trajectory_.joint_trajectory.joint_names.empty() && 
          !plan.trajectory_.joint_trajectory.points.empty()) {
        
        std::vector<std::string> moving_joint_names;
        std::vector<size_t> moving_joint_indices;

        // Detect which joints actually move > 0.01 rad
        for (size_t j = 0; j < plan.trajectory_.joint_trajectory.joint_names.size(); ++j) {
          double min_val = plan.trajectory_.joint_trajectory.points[0].positions[j];
          double max_val = min_val;
          for (const auto& pt : plan.trajectory_.joint_trajectory.points) {
            if (pt.positions[j] < min_val) min_val = pt.positions[j];
            if (pt.positions[j] > max_val) max_val = pt.positions[j];
          }
          
          if ((max_val - min_val) > 0.005) { // 0.005 rad (~0.3 degrees) movement threshold
            moving_joint_names.push_back(plan.trajectory_.joint_trajectory.joint_names[j]);
            moving_joint_indices.push_back(j);
          }
        }

        if (moving_joint_names.size() < plan.trajectory_.joint_trajectory.joint_names.size()) {
          std::cout << "[Partial Trajectory] Detected " 
                    << (plan.trajectory_.joint_trajectory.joint_names.size() - moving_joint_names.size())
                    << " stationary joints. Stripping them from the trajectory to prevent gravity dip." << std::endl;
          
          if (moving_joint_names.empty()) {
            std::cout << "[Interception] No joints need to move. Skipping execution." << std::endl;
            return true;
          }

          // Rebuild trajectory with only moving joints
          moveit_msgs::msg::RobotTrajectory new_traj;
          new_traj.joint_trajectory.joint_names = moving_joint_names;
          new_traj.joint_trajectory.header = plan.trajectory_.joint_trajectory.header;

          for (const auto& pt : plan.trajectory_.joint_trajectory.points) {
            trajectory_msgs::msg::JointTrajectoryPoint new_pt;
            new_pt.time_from_start = pt.time_from_start;
            for (size_t idx : moving_joint_indices) {
              if (!pt.positions.empty()) new_pt.positions.push_back(pt.positions[idx]);
              if (!pt.velocities.empty()) new_pt.velocities.push_back(pt.velocities[idx]);
              if (!pt.accelerations.empty()) new_pt.accelerations.push_back(pt.accelerations[idx]);
              if (!pt.effort.empty()) new_pt.effort.push_back(pt.effort[idx]);
            }
            new_traj.joint_trajectory.points.push_back(new_pt);
          }
          plan.trajectory_ = new_traj;
        }
      }
    }

    // Print planned trajectory duration
    if (!plan.trajectory_.joint_trajectory.points.empty()) {
      auto& last_point = plan.trajectory_.joint_trajectory.points.back();
      std::cout << "Estimated duration: " << last_point.time_from_start.sec << "." 
                << std::setw(3) << std::setfill('0') << (last_point.time_from_start.nanosec / 1000000)
                << " seconds" << std::endl;
    }

    std::cout << "\n=== Executing ===" << std::endl;
    auto execute_result = move_group.execute(plan);
    if (execute_result == moveit::core::MoveItErrorCode::SUCCESS) {
      std::cout << "Execution successful!" << std::endl;
      return true;
    } else {
      std::cerr << "Execution failed with error code: " << execute_result.val << std::endl;
      return false;
    }
  } else {
    std::cerr << "Planning failed with error code: " << plan_result.val << std::endl;
    // Print common error code meanings
    switch (plan_result.val) {
      case moveit::core::MoveItErrorCode::FAILURE:
        std::cerr << "  Reason: General failure" << std::endl;
        break;
      case moveit::core::MoveItErrorCode::NO_IK_SOLUTION:
        std::cerr << "  Reason: No IK solution found for target pose" << std::endl;
        break;
      case moveit::core::MoveItErrorCode::PLANNING_FAILED:
        std::cerr << "  Reason: Planning algorithm failed to find a path" << std::endl;
        break;
      default:
        std::cerr << "  Reason: Unknown error" << std::endl;
        break;
    }
    return false;
  }
}

// ==================== Mode: Absolute Pose ====================

/**
 * Move to an absolute Cartesian pose target.
 */
bool move_to_absolute_pose(moveit::planning_interface::MoveGroupInterface& move_group,
                           double x, double y, double z,
                           double qx, double qy, double qz, double qw,
                           bool filter_partial) {
  std::cout << "\n=== Mode: Absolute Pose ===" << std::endl;
  std::cout << "Target: x=" << x << " y=" << y << " z=" << z
            << " qx=" << qx << " qy=" << qy << " qz=" << qz << " qw=" << qw << std::endl;

  // Normalize quaternion
  double qnorm = std::sqrt(qx*qx + qy*qy + qz*qz + qw*qw);
  if (qnorm < 1e-6) {
    std::cerr << "Error: Zero quaternion provided. Using identity orientation." << std::endl;
    qx = 0; qy = 0; qz = 0; qw = 1;
  } else {
    qx /= qnorm; qy /= qnorm; qz /= qnorm; qw /= qnorm;
  }

  geometry_msgs::msg::Pose target_pose;
  target_pose.position.x = x;
  target_pose.position.y = y;
  target_pose.position.z = z;
  target_pose.orientation.x = qx;
  target_pose.orientation.y = qy;
  target_pose.orientation.z = qz;
  target_pose.orientation.w = qw;

  // Set target
  move_group.setPoseTarget(target_pose);
  move_group.setStartStateToCurrentState();

  return plan_and_execute(move_group, "Absolute Pose", filter_partial);
}

// ==================== Mode: Relative Displacement ====================

/**
 * Move by a relative Cartesian displacement from current pose.
 * Uses joint-space planning (not straight-line Cartesian path).
 * For straight-line motion, use --mode cartesian instead.
 */
bool move_relative(moveit::planning_interface::MoveGroupInterface& move_group,
                   double dx, double dy, double dz,
                   double droll, double dpitch, double dyaw,
                   bool filter_partial) {
  std::cout << "\n=== Mode: Relative Displacement ===" << std::endl;
  std::cout << "Delta: dx=" << dx << " dy=" << dy << " dz=" << dz
            << " droll=" << droll << " dpitch=" << dpitch << " dyaw=" << dyaw << std::endl;

  // Get current pose
  geometry_msgs::msg::PoseStamped current_pose_stamped = move_group.getCurrentPose();
  geometry_msgs::msg::Pose current_pose = current_pose_stamped.pose;

  // Convert current orientation to quaternion
  tf2::Quaternion current_q(current_pose.orientation.x, current_pose.orientation.y,
                             current_pose.orientation.z, current_pose.orientation.w);

  // Compute new position (relative to end-effector local frame)
  tf2::Vector3 local_delta_pos(dx, dy, dz);
  tf2::Vector3 global_delta_pos = tf2::quatRotate(current_q, local_delta_pos);

  double new_x = current_pose.position.x + global_delta_pos.x();
  double new_y = current_pose.position.y + global_delta_pos.y();
  double new_z = current_pose.position.z + global_delta_pos.z();

  // Compute new orientation (relative to end-effector local frame)
  tf2::Quaternion local_delta_q;
  local_delta_q.setRPY(droll, dpitch, dyaw);
  
  // Right-multiply for local frame rotation
  tf2::Quaternion new_q = current_q * local_delta_q;
  new_q.normalize();

  geometry_msgs::msg::Pose target_pose;
  target_pose.position.x = new_x;
  target_pose.position.y = new_y;
  target_pose.position.z = new_z;
  target_pose.orientation = tf2::toMsg(new_q);

  std::cout << "New target: x=" << new_x << " y=" << new_y << " z=" << new_z
            << " (from current pose + deltas)" << std::endl;

  // Set target
  move_group.setPoseTarget(target_pose);
  move_group.setStartStateToCurrentState();

  return plan_and_execute(move_group, "Relative Displacement", filter_partial);
}

// ==================== Mode: Cartesian Straight-Line Path ====================

/**
 * Move along a straight-line Cartesian path from current pose.
 * Uses computeCartesianPath() which ensures the end-effector moves
 * in a straight line through Cartesian space, rather than a joint-space
 * planned path that may arc.
 */
bool move_cartesian(moveit::planning_interface::MoveGroupInterface& move_group,
                    double dx, double dy, double dz,
                    double droll, double dpitch, double dyaw,
                    bool filter_partial) {
  std::cout << "\n=== Mode: Cartesian Straight-Line Path ===" << std::endl;
  std::cout << "Delta: dx=" << dx << " dy=" << dy << " dz=" << dz
            << " droll=" << droll << " dpitch=" << dpitch << " dyaw=" << dyaw << std::endl;

  // Get current pose
  geometry_msgs::msg::PoseStamped current_pose_stamped = move_group.getCurrentPose();
  geometry_msgs::msg::Pose current_pose = current_pose_stamped.pose;

  // Compute target pose (relative to end-effector local frame)
  tf2::Quaternion current_q(current_pose.orientation.x, current_pose.orientation.y,
                             current_pose.orientation.z, current_pose.orientation.w);
                             
  tf2::Vector3 local_delta_pos(dx, dy, dz);
  tf2::Vector3 global_delta_pos = tf2::quatRotate(current_q, local_delta_pos);

  double new_x = current_pose.position.x + global_delta_pos.x();
  double new_y = current_pose.position.y + global_delta_pos.y();
  double new_z = current_pose.position.z + global_delta_pos.z();
                             
  tf2::Quaternion local_delta_q;
  local_delta_q.setRPY(droll, dpitch, dyaw);
  
  // Right-multiply for local frame rotation
  tf2::Quaternion new_q = current_q * local_delta_q;
  new_q.normalize();

  geometry_msgs::msg::Pose target_pose;
  target_pose.position.x = new_x;
  target_pose.position.y = new_y;
  target_pose.position.z = new_z;
  target_pose.orientation = tf2::toMsg(new_q);

  std::cout << "Cartesian target: x=" << new_x << " y=" << new_y << " z=" << new_z << std::endl;

  // Create waypoints for Cartesian path
  // We interpolate between start and target to create a smooth straight-line path
  std::vector<geometry_msgs::msg::Pose> waypoints;

  // Number of interpolation steps (more steps = smoother path)
  const int num_steps = 10;
  for (int i = 1; i <= num_steps; ++i) {
    double alpha = static_cast<double>(i) / num_steps;
    geometry_msgs::msg::Pose waypoint;

    // Linear interpolation for position
    waypoint.position.x = current_pose.position.x + alpha * global_delta_pos.x();
    waypoint.position.y = current_pose.position.y + alpha * global_delta_pos.y();
    waypoint.position.z = current_pose.position.z + global_delta_pos.z();

    // Spherical interpolation (slerp) for orientation
    tf2::Quaternion interp_q = current_q.slerp(new_q, alpha);
    waypoint.orientation = tf2::toMsg(interp_q);

    waypoints.push_back(waypoint);
  }

  // Compute Cartesian path - output is a RobotTrajectory, not CartesianPath
  moveit_msgs::msg::RobotTrajectory trajectory;
  double fraction = move_group.computeCartesianPath(waypoints,
                                                     0.01,   // eef_step: 1cm interpolation resolution
                                                     0.0,    // jump_threshold: 0 = disabled
                                                     trajectory,
                                                     true);  // avoid_collisions

  std::cout << "Cartesian path computed: " << (fraction * 100.0) << "% of path achieved" << std::endl;

  if (fraction < 0.9) {
    std::cerr << "Warning: Only " << (fraction * 100.0) << "% of the Cartesian path could be computed." << std::endl;
    std::cerr << "The target may be unreachable or a collision was detected along the path." << std::endl;
    if (fraction < 0.1) {
      std::cerr << "Error: Path fraction too low. Aborting execution." << std::endl;
      return false;
    }
    std::cout << "Proceeding with partial path execution..." << std::endl;
  }

  // Create a MoveIt plan from the computed trajectory
  moveit::planning_interface::MoveGroupInterface::Plan plan;
  plan.trajectory_ = trajectory;

  std::cout << "Executing Cartesian path..." << std::endl;
  auto execute_result = move_group.execute(plan);
  if (execute_result == moveit::core::MoveItErrorCode::SUCCESS) {
    std::cout << "Cartesian path execution successful!" << std::endl;
    return true;
  } else {
    std::cerr << "Cartesian path execution failed with error code: " << execute_result.val << std::endl;
    return false;
  }
}

// ==================== Mode: Named State ====================

/**
 * Move to a named state defined in the SRDF (e.g., "home", "hands_up").
 */
bool move_to_named_state(moveit::planning_interface::MoveGroupInterface& move_group,
                         const std::string& state_name,
                         bool filter_partial) {
  std::cout << "\n=== Mode: Named State ===" << std::endl;
  std::cout << "Target state: " << state_name << std::endl;

  // Set named target
  move_group.setNamedTarget(state_name);
  move_group.setStartStateToCurrentState();

  return plan_and_execute(move_group, "Named State: " + state_name, filter_partial);
}

// ==================== Mode: Joint Angles ====================

/**
 * Move to specified joint angles (for reference/debug purposes).
 */
bool move_to_joint_angles(moveit::planning_interface::MoveGroupInterface& move_group,
                          const std::vector<double>& joint_values,
                          bool filter_partial) {
  std::cout << "\n=== Mode: Joint Angles ===" << std::endl;
  const std::vector<std::string>& joint_names = move_group.getJointNames();

  if (joint_values.size() != joint_names.size()) {
    std::cerr << "Error: Expected " << joint_names.size() << " joint values, got " 
              << joint_values.size() << std::endl;
    return false;
  }

  // ---- Upper-Level Interception ----
  std::vector<double> current_joints = move_group.getCurrentJointValues();
  if (is_already_at_target(current_joints, joint_values, 0.01)) { // 0.01 rad tolerance
    std::cout << "\n[Interception] The robot is already at the target joint positions." << std::endl;
    std::cout << "Skipping execution to avoid gravity dip." << std::endl;
    return true;
  }

  std::cout << "Target joints:" << std::endl;
  for (size_t i = 0; i < joint_names.size() && i < joint_values.size(); ++i) {
    std::cout << "  " << joint_names[i] << ": " << joint_values[i] << " rad"
              << " (" << (joint_values[i] * 180.0 / M_PI) << " deg)" << std::endl;
  }

  // Create joint value map
  std::map<std::string, double> joint_map;
  for (size_t i = 0; i < joint_names.size() && i < joint_values.size(); ++i) {
    joint_map[joint_names[i]] = joint_values[i];
  }

  move_group.setJointValueTarget(joint_map);
  move_group.setStartStateToCurrentState();

  return plan_and_execute(move_group, "Joint Angles", filter_partial);
}

// ==================== Main ====================

int main(int argc, char* argv[]) {
  // ---- Argument Parsing ----
  // Simple command-line argument parser (no external dependency needed)

  std::string group = "right_arm";  // Default planning group
  std::string mode = "relative";    // Default mode
  std::string named_state = "home"; // Default named state

  // Pose target (absolute)
  double x = 0.0, y = 0.0, z = 0.0;
  double qx = 0.0, qy = 0.0, qz = 0.0, qw = 1.0;
  bool use_rpy = false;
  double roll = 0.0, pitch = 0.0, yaw = 0.0;

  // Relative displacement
  double dx = 0.0, dy = 0.0, dz = 0.0;
  double droll = 0.0, dpitch = 0.0, dyaw = 0.0;

  // Joint angles
  std::vector<double> joint_values;

  // Velocity and acceleration scaling factors
  double velocity_scaling = 0.3;
  double acceleration_scaling = 0.2;

  // Filter partial trajectory
  bool filter_partial = false;

  // Save to file
  std::string save_to_file;

  // Parse arguments
  for (int i = 1; i < argc; ++i) {
    std::string arg = argv[i];
    if (arg == "--group" && i + 1 < argc) {
      group = argv[++i];
    } else if (arg == "--mode" && i + 1 < argc) {
      mode = argv[++i];
    } else if (arg == "--state" && i + 1 < argc) {
      named_state = argv[++i];
    } else if (arg == "--x" && i + 1 < argc) {
      x = std::stod(argv[++i]);
    } else if (arg == "--y" && i + 1 < argc) {
      y = std::stod(argv[++i]);
    } else if (arg == "--z" && i + 1 < argc) {
      z = std::stod(argv[++i]);
    } else if (arg == "--qx" && i + 1 < argc) {
      qx = std::stod(argv[++i]);
    } else if (arg == "--qy" && i + 1 < argc) {
      qy = std::stod(argv[++i]);
    } else if (arg == "--qz" && i + 1 < argc) {
      qz = std::stod(argv[++i]);
    } else if (arg == "--qw" && i + 1 < argc) {
      qw = std::stod(argv[++i]);
    } else if (arg == "--roll" && i + 1 < argc) {
      roll = std::stod(argv[++i]);
      use_rpy = true;
    } else if (arg == "--pitch" && i + 1 < argc) {
      pitch = std::stod(argv[++i]);
      use_rpy = true;
    } else if (arg == "--yaw" && i + 1 < argc) {
      yaw = std::stod(argv[++i]);
      use_rpy = true;
    } else if (arg == "--dx" && i + 1 < argc) {
      dx = std::stod(argv[++i]);
    } else if (arg == "--dy" && i + 1 < argc) {
      dy = std::stod(argv[++i]);
    } else if (arg == "--dz" && i + 1 < argc) {
      dz = std::stod(argv[++i]);
    } else if (arg == "--droll" && i + 1 < argc) {
      droll = std::stod(argv[++i]);
    } else if (arg == "--dpitch" && i + 1 < argc) {
      dpitch = std::stod(argv[++i]);
    } else if (arg == "--dyaw" && i + 1 < argc) {
      dyaw = std::stod(argv[++i]);
    } else if (arg == "--joints" && i + 1 < argc) {
      // Parse comma-separated joint angles
      std::string joints_str = argv[++i];
      std::stringstream ss(joints_str);
      std::string token;
      while (std::getline(ss, token, ',')) {
        joint_values.push_back(std::stod(token));
      }
    } else if (arg == "--velocity" && i + 1 < argc) {
      velocity_scaling = std::stod(argv[++i]);
    } else if (arg == "--acceleration" && i + 1 < argc) {
      acceleration_scaling = std::stod(argv[++i]);
    } else if (arg == "--filter-partial" && i + 1 < argc) {
      std::string val = argv[++i];
      filter_partial = (val == "true" || val == "1");
    } else if (arg == "--save-to" && i + 1 < argc) {
      save_to_file = argv[++i];
    } else if (arg == "--help" || arg == "-h") {
      std::cout << "Usage: ros2 run xarm_moveit_tools move_to_pose [OPTIONS]" << std::endl;
      std::cout << std::endl;
      std::cout << "Options:" << std::endl;
      std::cout << "  --group <name>        Planning group: left_arm or right_arm (default: right_arm)" << std::endl;
      std::cout << "  --mode <mode>         Control mode: pose, relative, cartesian, named, joints (default: relative)" << std::endl;
      std::cout << std::endl;
      std::cout << "Absolute pose mode (--mode pose):" << std::endl;
      std::cout << "  --x --y --z           Target position (meters)" << std::endl;
      std::cout << "  --qx --qy --qz --qw   Target orientation (quaternion)" << std::endl;
      std::cout << "  --roll --pitch --yaw  Target orientation (Euler angles, overrides quaternion)" << std::endl;
      std::cout << std::endl;
      std::cout << "Relative displacement mode (--mode relative):" << std::endl;
      std::cout << "  --dx --dy --dz        Position displacement (meters)" << std::endl;
      std::cout << "  --droll --dpitch --dyaw  Orientation displacement (radians)" << std::endl;
      std::cout << "  Note: Uses joint-space planning, path may not be straight-line" << std::endl;
      std::cout << std::endl;
      std::cout << "Cartesian straight-line mode (--mode cartesian):" << std::endl;
      std::cout << "  --dx --dy --dz        Position displacement (meters)" << std::endl;
      std::cout << "  --droll --dpitch --dyaw  Orientation displacement (radians)" << std::endl;
      std::cout << "  Note: Uses computeCartesianPath() for straight-line end-effector motion" << std::endl;
      std::cout << std::endl;
      std::cout << "Named state mode (--mode named):" << std::endl;
      std::cout << "  --state <name>        Named state from SRDF: home, hands_up (default: home)" << std::endl;
      std::cout << std::endl;
      std::cout << "Joint angles mode (--mode joints):" << std::endl;
      std::cout << "  --joints <j1,j2,...,j7>  7 joint angles in radians, comma-separated" << std::endl;
      std::cout << std::endl;
      std::cout << "Status mode (--mode status):" << std::endl;
      std::cout << "  Print current joint angles and end-effector pose (no movement)" << std::endl;
      std::cout << std::endl;
      std::cout << "General options:" << std::endl;
      std::cout << "  --velocity <factor>   Velocity scaling factor 0.0-1.0 (default: 0.3)" << std::endl;
      std::cout << "  --acceleration <factor> Acceleration scaling factor 0.0-1.0 (default: 0.2)" << std::endl;
      std::cout << "  --save-to <filepath>  Save final pose to file (position + orientation + joints)" << std::endl;
      std::cout << std::endl;
      std::cout << "Prerequisites:" << std::endl;
      std::cout << "  ros2 launch xarm_bimanual_moveit_config demo.launch.py" << std::endl;
      std::cout << std::endl;
      std::cout << "Examples:" << std::endl;
      std::cout << "  # Relative displacement of right arm" << std::endl;
      std::cout << "  ros2 run xarm_moveit_tools move_to_pose --group right_arm --mode relative --dx 0.05 --dz -0.02" << std::endl;
      std::cout << std::endl;
      std::cout << "  # Cartesian straight-line path" << std::endl;
      std::cout << "  ros2 run xarm_moveit_tools move_to_pose --group left_arm --mode cartesian --dx 0.1 --dy 0.05" << std::endl;
      std::cout << std::endl;
      std::cout << "  # Move to absolute pose" << std::endl;
      std::cout << "  ros2 run xarm_moveit_tools move_to_pose --group right_arm --mode pose --x 0.3 --y 0.2 --z 0.5" << std::endl;
      std::cout << std::endl;
      std::cout << "  # Move to named state" << std::endl;
      std::cout << "  ros2 run xarm_moveit_tools move_to_pose --group left_arm --mode named --state home" << std::endl;
      return 0;
    }
  }

  // Validate group name
  if (group != "left_arm" && group != "right_arm") {
    std::cerr << "Error: Invalid group '" << group << "'. Must be 'left_arm' or 'right_arm'." << std::endl;
    return 1;
  }

  // Validate mode
  std::vector<std::string> valid_modes = {"pose", "relative", "cartesian", "named", "joints", "status"};
  if (std::find(valid_modes.begin(), valid_modes.end(), mode) == valid_modes.end()) {
    std::cerr << "Error: Invalid mode '" << mode << "'. Must be one of: pose, relative, cartesian, named, joints, status" << std::endl;
    return 1;
  }

  // Register signal handler
  signal(SIGINT, signal_handler);
  signal(SIGTERM, signal_handler);

  // ---- ROS2 Initialization ----
  rclcpp::init(argc, argv);
  rclcpp::NodeOptions node_options;
  node_options.automatically_declare_parameters_from_overrides(true);

  auto node = rclcpp::Node::make_shared("move_to_pose", node_options);

  // Load MoveIt configuration from package
  // The MoveGroupInterface requires robot_description and robot_description_semantic parameters
  // These are normally provided by the move_group node, but when running standalone we need to load them
  
  // Try to get robot_description from parameter server first (in case move_group is running)
  // If not available, we need to load from the MoveIt config package
  std::string robot_description;
  std::string robot_description_semantic;
  
  // Use MoveIt's built-in capability to load from moveit_config package
  // This requires the moveit_config package to be available
  try {
    // Attempt to load from xarm_bimanual_moveit_config package
    std::string package_path = ament_index_cpp::get_package_share_directory("xarm_bimanual_moveit_config");
    
    // Load SRDF (semantic robot description)
    std::string srdf_path = package_path + "/config/xarm_bimanual.srdf";
    std::ifstream srdf_file(srdf_path);
    if (srdf_file.is_open()) {
      std::stringstream srdf_buffer;
      srdf_buffer << srdf_file.rdbuf();
      robot_description_semantic = srdf_buffer.str();
      node->declare_parameter("robot_description_semantic", robot_description_semantic);
      std::cout << "Loaded SRDF from: " << srdf_path << std::endl;
    }
    
    // Load kinematics configuration
    std::string kinematics_path = package_path + "/config/kinematics.yaml";
    YAML::Node kinematics_config = YAML::LoadFile(kinematics_path);
    
    // MoveIt expects parameters in format: robot_description_kinematics.<group>.<param>
    // We need to declare parameters for ALL groups (left_arm and right_arm)
    // because MoveGroupInterface may need kinematics for both arms
    
    for (const auto& group_node : kinematics_config) {
      std::string group_name = group_node.first.as<std::string>();
      YAML::Node group_params = group_node.second;
      
      // Declare kinematics parameters in the correct format
      std::string prefix = "robot_description_kinematics." + group_name;
      
      if (group_params["kinematics_solver"]) {
        std::string solver = group_params["kinematics_solver"].as<std::string>();
        node->declare_parameter(prefix + ".kinematics_solver", solver);
      }
      if (group_params["kinematics_solver_search_resolution"]) {
        double resolution = group_params["kinematics_solver_search_resolution"].as<double>();
        node->declare_parameter(prefix + ".kinematics_solver_search_resolution", resolution);
      }
      if (group_params["kinematics_solver_timeout"]) {
        double timeout = group_params["kinematics_solver_timeout"].as<double>();
        node->declare_parameter(prefix + ".kinematics_solver_timeout", timeout);
      }
      
      std::cout << "Loaded kinematics for " << group_name << std::endl;
    }
    
    // Note: robot_description (URDF) should be provided by robot_state_publisher
    // which is launched by demo.launch.py. If running standalone without demo.launch.py,
    // you would need to load the URDF as well.
    
  } catch (const std::exception& e) {
    std::cerr << "Warning: Could not load MoveIt config from package: " << e.what() << std::endl;
    std::cerr << "Will attempt to use parameters from move_group node if available." << std::endl;
  }

  // We need a spinner to process callbacks (e.g., joint state updates)
  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(node);
  std::thread spinner_thread([&executor]() {
    while (rclcpp::ok() && g_running) {
      executor.spin_some();
      std::this_thread::sleep_for(std::chrono::milliseconds(10));
    }
  });

  std::cout << "=== XArm MoveIt2 Cartesian Control Tool ===" << std::endl;
  std::cout << "Group: " << group << std::endl;
  std::cout << "Mode:  " << mode << std::endl;
  std::cout << "Velocity scaling: " << velocity_scaling << std::endl;
  std::cout << "Acceleration scaling: " << acceleration_scaling << std::endl;

  // ---- MoveGroup Interface ----
  std::cout << "\nInitializing MoveGroup interface for '" << group << "'..." << std::endl;
  std::cout << "NOTE: This tool requires demo.launch.py to be running on the SAME device." << std::endl;
  std::cout << "      The move_group node must be publishing robot_description parameters." << std::endl;

  moveit::planning_interface::MoveGroupInterface move_group(node, group);

  // Configure MoveGroup
  move_group.setPlanningTime(5.0);
  move_group.setNumPlanningAttempts(3);
  move_group.setMaxVelocityScalingFactor(velocity_scaling);
  move_group.setMaxAccelerationScalingFactor(acceleration_scaling);
  
  // Set the EndEffectorLink to the actual TCP instead of the wrist flange
  if (group == "right_arm") {
    move_group.setEndEffectorLink("xarm_right_hand_tcp");
  } else if (group == "left_arm") {
    move_group.setEndEffectorLink("xarm_left_hand_tcp");
  }
  
  move_group.setStartStateToCurrentState();

  // Print info
  std::cout << "Planning frame:   " << move_group.getPlanningFrame() << std::endl;
  std::cout << "End effector link: " << move_group.getEndEffectorLink() << std::endl;
  std::cout << "Available named states: ";
  for (const auto& name : move_group.getNamedTargets()) {
    std::cout << name << " ";
  }
  std::cout << std::endl;

  // Wait for current state to be available
  std::cout << "\nWaiting for robot state..." << std::endl;
  std::this_thread::sleep_for(std::chrono::seconds(2));

  // ---- Execute Command ----
  bool success = false;

  if (mode == "status") {
    // Status mode: just print current state and exit
    std::cout << "\n=== Status Mode: No movement ===" << std::endl;
    print_current_pose(move_group);
    print_current_joints(move_group);
    success = true;
  } else {
    // Print current state before movement
    print_current_pose(move_group);
    print_current_joints(move_group);

    if (mode == "pose") {
      if (use_rpy) {
        tf2::Quaternion q;
        q.setRPY(roll, pitch, yaw);
        qx = q.x();
        qy = q.y();
        qz = q.z();
        qw = q.w();
      }
      success = move_to_absolute_pose(move_group, x, y, z, qx, qy, qz, qw, filter_partial);
    } else if (mode == "relative") {
      success = move_relative(move_group, dx, dy, dz, droll, dpitch, dyaw, filter_partial);
    } else if (mode == "cartesian") {
      success = move_cartesian(move_group, dx, dy, dz, droll, dpitch, dyaw, filter_partial);
    } else if (mode == "named") {
      success = move_to_named_state(move_group, named_state, filter_partial);
    } else if (mode == "joints") {
      success = move_to_joint_angles(move_group, joint_values, filter_partial);
    }
  }

  // Print final state
  std::cout << "\n=== Final State ===" << std::endl;
  std::this_thread::sleep_for(std::chrono::milliseconds(500));
  print_current_pose(move_group);
  print_current_joints(move_group);

  // Save final pose to file if requested
  if (!save_to_file.empty()) {
    std::ofstream outfile(save_to_file);
    if (outfile.is_open()) {
      // Get final joint values
      std::vector<double> final_joints = move_group.getCurrentJointValues();
      const std::vector<std::string>& joint_names = move_group.getJointNames();
      
      // Write header comments for replay_joints.py compatibility
      outfile << "# Joint states for group: " << group << std::endl;
      
      // Write joint names as comma-separated list
      outfile << "# Joint names: ";
      for (size_t i = 0; i < joint_names.size(); ++i) {
        if (i > 0) outfile << ",";
        outfile << joint_names[i];
      }
      outfile << std::endl;
      
      // Write joint values as comma-separated list
      outfile << "joints: ";
      for (size_t i = 0; i < final_joints.size(); ++i) {
        if (i > 0) outfile << ",";
        outfile << std::fixed << std::setprecision(6) << final_joints[i];
      }
      outfile << std::endl;
      
      // Also write pose info as additional comments for reference
      geometry_msgs::msg::PoseStamped final_pose_stamped = move_group.getCurrentPose();
      const auto& p = final_pose_stamped.pose.position;
      const auto& o = final_pose_stamped.pose.orientation;
      
      tf2::Quaternion q(o.x, o.y, o.z, o.w);
      double roll_f, pitch_f, yaw_f;
      tf2::Matrix3x3(q).getRPY(roll_f, pitch_f, yaw_f);
      
      outfile << "# End effector pose (for reference):" << std::endl;
      outfile << "# x=" << std::fixed << std::setprecision(6) << p.x
              << " y=" << p.y << " z=" << p.z << std::endl;
      outfile << "# roll=" << roll_f << " pitch=" << pitch_f << " yaw=" << yaw_f << std::endl;
      
      outfile.close();
      std::cout << "Final pose saved to: " << save_to_file << std::endl;
    } else {
      std::cerr << "Error: Could not open file for writing: " << save_to_file << std::endl;
    }
  }

  std::cout << "\n=== Result: " << (success ? "SUCCESS" : "FAILED") << " ===" << std::endl;

  // Cleanup
  g_running = false;
  spinner_thread.join();
  rclcpp::shutdown();

  return success ? 0 : 1;
}