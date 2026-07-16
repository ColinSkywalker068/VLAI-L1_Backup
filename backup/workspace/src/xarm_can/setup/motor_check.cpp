#include <iostream>
#include <chrono>
#include <thread>
#include <cmath>
#include <vector>
#include <string>
#include <xarm/can/socket/xarm.hpp>
#include <xarm/damiao_motor/dm_motor_constants.hpp>

/**
 * 运行方式: ./motor-check [Kp] [Kd] [角度Deg] [接口]
 * 默认值: Kp=80, Kd=3, 角度=-20, 接口=can1
 */
int main(int argc, char** argv) {
    // 解析命令行参数
    double kp         = (argc > 1) ? std::stod(argv[1]) : 80.0;
    double kd         = (argc > 2) ? std::stod(argv[2]) : 3.0;
    double delta_deg  = (argc > 3) ? std::stod(argv[3]) : -20.0;
    std::string interface = (argc > 4) ? argv[4] : "can1";

    try {
        // 1. 初始化
        xarm::can::socket::XArm xarm(interface, true);
        
        // 左臂 J2 (发送ID 0x02, 接收ID 0x12)
        uint32_t send_id = 0x02;
        uint32_t recv_id = 0x12;
        xarm.init_arm_motors({xarm::damiao_motor::MotorType::DM8009}, {send_id}, {recv_id});

        xarm.set_callback_mode_all(xarm::damiao_motor::CallbackMode::STATE);
        xarm.enable_all();
        std::this_thread::sleep_for(std::chrono::milliseconds(200));
        xarm.recv_all(2000);

        const auto& motors = xarm.get_arm().get_motors();
        if (motors.empty()) {
            std::cerr << "错误: 电机 0x12 未在线，请检查硬件连接。" << std::endl;
            return -1;
        }
        
        double start_pos = motors[0].get_position();
        double delta_rad = delta_deg * (M_PI / 180.0);
        double target_pos = start_pos + delta_rad;

        std::cout << "--- 动态电机调试工具 ---" << std::endl;
        std::cout << "配置: Kp=" << kp << ", Kd=" << kd << ", 目标增量=" << delta_deg << "°" << std::endl;
        std::cout << "运行: " << start_pos << " -> " << target_pos << " rad" << std::endl;

        // 使用 200Hz 频率 (5ms 周期) 提高平滑度
        int duration_ms = 3000;
        int control_ms = 5;
        int steps = duration_ms / control_ms;

        for (int i = 0; i <= steps; ++i) {
            double alpha = (double)i / steps;
            double q_cmd = start_pos + (target_pos - start_pos) * alpha;

            xarm::damiao_motor::MITParam mit_param{kp, kd, q_cmd, 0.0, 0.0};
            xarm.get_arm().mit_control_one(0, mit_param);
            
            xarm.recv_all(500);
            std::this_thread::sleep_for(std::chrono::milliseconds(control_ms));
        }

        std::cout << "到达目标，保持 1 秒..." << std::endl;
        std::this_thread::sleep_for(std::chrono::seconds(1));
        
        xarm.disable_all();
        xarm.recv_all(1000);
        std::cout << "电机已禁能。" << std::endl;

    } catch (const std::exception& e) {
        std::cerr << "运行异常: " << e.what() << std::endl;
        return -1;
    }
    return 0;
}
