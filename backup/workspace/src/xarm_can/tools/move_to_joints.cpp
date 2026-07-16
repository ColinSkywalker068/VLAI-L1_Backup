// Copyright 2025 Enactic, Inc.
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

#include <atomic>
#include <chrono>
#include <csignal>
#include <cstdlib>
#include <iostream>
#include <thread>
#include <vector>

#include <xarm/can/socket/xarm.hpp>
#include <xarm/damiao_motor/dm_motor_constants.hpp>
#include <xarm/damiao_motor/dm_motor_control.hpp>

// Default configuration for V10 left arm (can1)
static constexpr size_t ARM_DOF = 7;

const std::vector<xarm::damiao_motor::MotorType> DEFAULT_MOTOR_TYPES = {
    xarm::damiao_motor::MotorType::DM8009,  // Joint 1
    xarm::damiao_motor::MotorType::DM8009,  // Joint 2
    xarm::damiao_motor::MotorType::DM4340,  // Joint 3
    xarm::damiao_motor::MotorType::DM4340,  // Joint 4
    xarm::damiao_motor::MotorType::DM4310,  // Joint 5
    xarm::damiao_motor::MotorType::DM4310,  // Joint 6
    xarm::damiao_motor::MotorType::DM4310   // Joint 7
};

const std::vector<uint32_t> DEFAULT_SEND_CAN_IDS = {0x01, 0x02, 0x03, 0x04,
                                                     0x05, 0x06, 0x07};
const std::vector<uint32_t> DEFAULT_RECV_CAN_IDS = {0x11, 0x12, 0x13, 0x14,
                                                     0x15, 0x16, 0x17};

// MIT control gains (position control)
const std::vector<double> DEFAULT_KP = {240.0, 240.0, 240.0, 240.0,
                                         24.0,  31.0,  25.0};
const std::vector<double> DEFAULT_KD = {3.0, 3.0, 3.0, 3.0,
                                         0.2, 0.2, 0.2};

// Joint position limits (rad)
const std::vector<double> JOINT_LOWER_LIMITS = {
    -1.3, 0.0, -1.5, 0.0, -1.5, -0.7, -1.5
};
const std::vector<double> JOINT_UPPER_LIMITS = {
    3.4, 1.7, 1.5, 2.4, 1.5, 0.7, 1.5
};

// Global flag for signal handling
static std::atomic<bool> g_running{true};

void signal_handler(int signum) {
    std::cout << "\nInterrupt signal (" << signum << ") received. Disabling motors..." << std::endl;
    g_running = false;
}

void print_usage(const char* program_name) {
    std::cout << "Usage: " << program_name << " <j1> <j2> <j3> <j4> <j5> <j6> <j7> [can_interface] [-fd] [-hold]" << std::endl;
    std::cout << std::endl;
    std::cout << "Arguments:" << std::endl;
    std::cout << "  j1..j7     : Target joint angles in radians (7 values required)" << std::endl;
    std::cout << "  can_interface: CAN interface name (default: can1)" << std::endl;
    std::cout << "  -fd        : Enable CAN-FD (default: enabled)" << std::endl;
    std::cout << "  -nofd      : Disable CAN-FD" << std::endl;
    std::cout << "  -hold      : Hold position after reaching target (keep motors enabled)" << std::endl;
    std::cout << std::endl;
    std::cout << "Joint limits (rad):" << std::endl;
    for (size_t i = 0; i < ARM_DOF; ++i) {
        std::cout << "  Joint " << (i + 1) << ": [" << JOINT_LOWER_LIMITS[i]
                  << ", " << JOINT_UPPER_LIMITS[i] << "]" << std::endl;
    }
    std::cout << std::endl;
    std::cout << "Examples:" << std::endl;
    std::cout << "  " << program_name << " 0 0 0 0 0 0 0              # Move to zero position on can1" << std::endl;
    std::cout << "  " << program_name << " 0.5 0.3 -0.2 0.8 0 0.1 0  # Move to custom position on can1" << std::endl;
    std::cout << "  " << program_name << " 0 0 0 0 0 0 0 can0         # Use can0 instead of can1" << std::endl;
    std::cout << "  " << program_name << " 0 0 0 0 0 0 0 -hold        # Hold position after reaching target" << std::endl;
}

bool parse_arguments(int argc, char* argv[],
                     std::vector<double>& target_positions,
                     std::string& can_interface,
                     bool& use_fd,
                     bool& hold_position) {
    // Need at least 7 angle arguments
    if (argc < 8) {
        print_usage(argv[0]);
        return false;
    }

    // Parse 7 joint angles
    target_positions.resize(ARM_DOF);
    for (size_t i = 0; i < ARM_DOF; ++i) {
        try {
            target_positions[i] = std::stod(argv[i + 1]);
        } catch (const std::exception& e) {
            std::cerr << "Error: Invalid angle value for joint " << (i + 1) << ": " << argv[i + 1] << std::endl;
            return false;
        }
    }

    // Parse optional arguments
    can_interface = "can1";  // default for left arm
    use_fd = true;           // default for V10
    hold_position = false;

    for (int i = 8; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "-fd") {
            use_fd = true;
        } else if (arg == "-nofd") {
            use_fd = false;
        } else if (arg == "-hold") {
            hold_position = true;
        } else {
            // Assume it's a CAN interface name
            can_interface = arg;
        }
    }

    // Validate joint limits
    for (size_t i = 0; i < ARM_DOF; ++i) {
        if (target_positions[i] < JOINT_LOWER_LIMITS[i] ||
            target_positions[i] > JOINT_UPPER_LIMITS[i]) {
            std::cerr << "Warning: Joint " << (i + 1) << " target " << target_positions[i]
                      << " rad is outside safe range [" << JOINT_LOWER_LIMITS[i]
                      << ", " << JOINT_UPPER_LIMITS[i] << "]" << std::endl;
            std::cerr << "  Clamping to safe range..." << std::endl;
            if (target_positions[i] < JOINT_LOWER_LIMITS[i]) {
                target_positions[i] = JOINT_LOWER_LIMITS[i];
            }
            if (target_positions[i] > JOINT_UPPER_LIMITS[i]) {
                target_positions[i] = JOINT_UPPER_LIMITS[i];
            }
        }
    }

    return true;
}

void print_motor_states(xarm::can::socket::XArm& xarm) {
    const auto& motors = xarm.get_arm().get_motors();
    std::cout << "Current joint positions (rad):";
    for (const auto& motor : motors) {
        std::cout << " " << motor.get_position();
    }
    std::cout << std::endl;
}

int main(int argc, char* argv[]) {
    std::vector<double> target_positions;
    std::string can_interface;
    bool use_fd;
    bool hold_position;

    if (!parse_arguments(argc, argv, target_positions, can_interface, use_fd, hold_position)) {
        return 1;
    }

    // Register signal handler
    signal(SIGINT, signal_handler);
    signal(SIGTERM, signal_handler);

    std::cout << "=== XArm Move To Joint Positions ===" << std::endl;
    std::cout << "CAN Interface: " << can_interface << std::endl;
    std::cout << "CAN-FD: " << (use_fd ? "enabled" : "disabled") << std::endl;
    std::cout << "Target positions (rad):";
    for (size_t i = 0; i < ARM_DOF; ++i) {
        std::cout << " " << target_positions[i];
    }
    std::cout << std::endl;
    std::cout << "Hold position: " << (hold_position ? "yes" : "no") << std::endl;
    std::cout << std::endl;

    try {
        // Initialize XArm
        std::cout << "Initializing XArm on " << can_interface << "..." << std::endl;
        xarm::can::socket::XArm xarm(can_interface, use_fd);

        // Initialize arm motors
        std::cout << "Initializing arm motors..." << std::endl;
        xarm.init_arm_motors(DEFAULT_MOTOR_TYPES, DEFAULT_SEND_CAN_IDS, DEFAULT_RECV_CAN_IDS);

        // Set callback mode and enable motors
        xarm.set_callback_mode_all(xarm::damiao_motor::CallbackMode::STATE);

        std::cout << "Enabling all motors..." << std::endl;
        xarm.enable_all();
        std::this_thread::sleep_for(std::chrono::milliseconds(100));
        xarm.recv_all(2000);

        // Read current position
        xarm.refresh_all();
        xarm.recv_all(500);
        std::cout << "Starting positions:" << std::endl;
        print_motor_states(xarm);

        // Send MIT control command to move to target position
        std::cout << "Moving to target position..." << std::endl;
        std::vector<xarm::damiao_motor::MITParam> arm_params;
        for (size_t i = 0; i < ARM_DOF; ++i) {
            arm_params.push_back({DEFAULT_KP[i], DEFAULT_KD[i],
                                  target_positions[i], 0.0, 0.0});
        }
        xarm.get_arm().mit_control_all(arm_params);
        std::this_thread::sleep_for(std::chrono::milliseconds(10));
        xarm.recv_all(500);

        // Monitor position until converged or interrupted
        const int max_iterations = 500;  // ~5 seconds at 10ms per iteration
        const double convergence_threshold = 0.02;  // rad

        for (int iter = 0; iter < max_iterations && g_running; ++iter) {
            xarm.refresh_all();
            std::this_thread::sleep_for(std::chrono::milliseconds(10));
            xarm.recv_all(500);

            // Continue sending the target position
            xarm.get_arm().mit_control_all(arm_params);
            std::this_thread::sleep_for(std::chrono::milliseconds(10));
            xarm.recv_all(500);

            // Check convergence every 10 iterations
            if (iter % 10 == 0) {
                const auto& motors = xarm.get_arm().get_motors();
                double max_error = 0.0;
                for (size_t i = 0; i < ARM_DOF && i < motors.size(); ++i) {
                    double error = std::abs(motors[i].get_position() - target_positions[i]);
                    max_error = std::max(max_error, error);
                }

                std::cout << "Iteration " << iter << ": max_error = " << max_error << " rad" << std::endl;

                if (max_error < convergence_threshold) {
                    std::cout << "Convergence reached (max_error < " << convergence_threshold << " rad)" << std::endl;
                    break;
                }
            }
        }

        // Final state
        xarm.refresh_all();
        std::this_thread::sleep_for(std::chrono::milliseconds(10));
        xarm.recv_all(500);
        std::cout << std::endl;
        std::cout << "Final positions:" << std::endl;
        print_motor_states(xarm);

        if (hold_position && g_running) {
            std::cout << std::endl;
            std::cout << "Holding position... Press Ctrl+C to release and disable motors." << std::endl;
            while (g_running) {
                xarm.get_arm().mit_control_all(arm_params);
                std::this_thread::sleep_for(std::chrono::milliseconds(10));
                xarm.recv_all(500);
            }
        }

        // Disable motors
        std::cout << "Disabling all motors..." << std::endl;
        xarm.disable_all();
        std::this_thread::sleep_for(std::chrono::milliseconds(100));
        xarm.recv_all(1000);

        std::cout << "=== Done ===" << std::endl;

    } catch (const std::exception& e) {
        std::cerr << "Error: " << e.what() << std::endl;
        return -1;
    }

    return 0;
}
