import can
import time

# 定义各电机型号对应的最大位置限制
# Joint 1-2: DM8009, 3-4: DM4340, 5-8: DM4310
P_LIMITS = {1: 12.5, 2: 12.5, 3: 12.5, 4: 12.5, 5: 12.5, 6: 12.5, 7: 12.5, 8: 12.5}

def pack_mit_zero(p_max):
    """封装位置为 0 的 MIT 控制帧"""
    # 0 弧度映射为 16 位数据的中间值 0x8000
    # KP 设为 3.0 (中等力度)，KD 设为 0.3 (增加阻尼防止震荡)
    return [0x80, 0x00, 0x00, 0x00, 0x99, 0x00, 0x00, 0x00] 

try:
    # 初始化双总线
    bus0 = can.interface.Bus(channel='can0', interface='socketcan')
    bus1 = can.interface.Bus(channel='can1', interface='socketcan')
    
    print("正在控制 can0 和 can1 所有电机回归 0 位...")

    # 持续发送 1 秒指令确保所有关节到位
    for _ in range(100): 
        for motor_id in range(1, 9):
            data = pack_mit_zero(P_LIMITS[motor_id])
            msg = can.Message(arbitration_id=motor_id, data=data, is_extended_id=False)
            bus0.send(msg)
            bus1.send(msg)
        time.sleep(0.01)

    print("✓ 所有电机已尝试回归 0 位。")

except Exception as e:
    print(f"错误: {e}")
finally:
    bus0.shutdown()
    bus1.shutdown()
