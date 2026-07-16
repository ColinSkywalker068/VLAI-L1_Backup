import can

def parse_pos(data, p_max):
    # 解析第2、3字节为16位整数
    q_uint = (data[1] << 8) | data[2]
    # 转换为弧度
    span = 2 * p_max
    return (q_uint / 65535.0) * span - p_max

bus = can.interface.Bus(channel='can1', interface='socketcan')
msg = bus.recv(timeout=1.0)
if msg and 0x11 <= msg.arbitration_id <= 0x18:
    # 假设是 5 号电机 (ID 0x15)，型号 DM4310 (P_MAX=12.5)
    pos = parse_pos(msg.data, 12.5)
    print(f"电机 {msg.arbitration_id - 16} 当前位置: {pos:.4f} rad")
