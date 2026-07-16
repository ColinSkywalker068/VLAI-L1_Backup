#include <iostream>
#include <memory>
#include <string>
#include <vector>

#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/joint_state.hpp"

class JointStateListener : public rclcpp::Node
{
public:
  JointStateListener()
  : Node("get_joint_states")
  {
    subscription_ = this->create_subscription<sensor_msgs::msg::JointState>(
      "joint_states", 10,
      [this](const sensor_msgs::msg::JointState::SharedPtr msg) {
        this->joint_state_callback(msg);
      });
  }

  void print_joint_states(const sensor_msgs::msg::JointState::SharedPtr msg)
  {
    std::cout << "Joint States (timestamp: " << msg->header.stamp.sec << "." 
              << msg->header.stamp.nanosec << "):" << std::endl;
    
    for (size_t i = 0; i < msg->name.size() && i < msg->position.size(); ++i) {
      std::cout << "  " << msg->name[i] << ": " << msg->position[i] << " rad"
                << " (" << (msg->position[i] * 180.0 / M_PI) << " deg)" << std::endl;
    }
  }

private:
  void joint_state_callback(const sensor_msgs::msg::JointState::SharedPtr msg)
  {
    print_joint_states(msg);
    rclcpp::shutdown();
  }

  rclcpp::Subscription<sensor_msgs::msg::JointState>::SharedPtr subscription_;
};

int main(int argc, char * argv[])
{
  rclcpp::init(argc, argv);
  
  std::string group = "left_arm";
  
  // Parse arguments
  for (int i = 1; i < argc; ++i) {
    std::string arg = argv[i];
    if (arg == "--group" && i + 1 < argc) {
      group = argv[++i];
    } else if (arg == "--help" || arg == "-h") {
      std::cout << "Usage: ros2 run xarm_moveit_tools get_joint_states [OPTIONS]" << std::endl;
      std::cout << std::endl;
      std::cout << "Options:" << std::endl;
      std::cout << "  --group <name>        Planning group: left_arm or right_arm (default: left_arm)" << std::endl;
      return 0;
    }
  }
  
  std::cout << "=== Get Joint States ===" << std::endl;
  std::cout << "Group: " << group << std::endl;
  std::cout << "Waiting for joint states on /joint_states topic..." << std::endl;
  
  auto node = std::make_shared<JointStateListener>();
  rclcpp::spin(node);
  rclcpp::shutdown();
  
  return 0;
}