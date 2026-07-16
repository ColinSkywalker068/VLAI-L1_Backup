#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RH56F1 灵巧手控制库 - 完整方法示例
=====================================

所有可用方法及其使用示例
"""

from rh56f1_hand import RH56F1Hand, create_hand
import time

# ============================================================
# 1. 连接与断开
# ============================================================

# 方法1: 创建对象并手动连接
hand = RH56F1Hand(port='/dev/tty.usbserial-BG02Q5G9', hand_id=1, baudrate=115200)
hand.connect()

# 方法2: 使用便捷函数一步连接
hand = create_hand(port='/dev/tty.usbserial-BG02Q5G9', hand_id=1)

# 检查连接状态
print(f"是否已连接: {hand.is_connected}")

# 断开连接
hand.disconnect()


# ============================================================
# 2. 状态读取 - 获取所有手指状态
# ============================================================

hand.connect()

# 获取所有手指当前角度 (单位: 0.1度)
angles = hand.get_angles()
print(f"当前角度: {angles}")  # [1742, 1742, 1741, 1741, 1356, 1798]

# 获取所有手指受力 (单位: g)
forces = hand.get_forces()
print(f"当前受力: {forces}")  # [-186, -157, -180, -179, -12, 5]

# 获取所有电缸电流 (单位: mA)
currents = hand.get_currents()
print(f"当前电流: {currents}")

# 获取所有电缸温度 (单位: ℃)
temps = hand.get_temperatures()
print(f"当前温度: {temps}")

# 获取所有手指运动状态
statuses = hand.get_statuses()
print(f"运动状态: {statuses}")  # 2=位置到位停止

# 获取所有电缸故障码 (0=无故障)
errors = hand.get_errors()
print(f"故障码: {errors}")

# 获取所有手指运行模式
modes = hand.get_modes()
print(f"运行模式: {modes}")  # 0=速度力保护

# 获取当前速度设置
speed_settings = hand.get_speed_settings()
print(f"速度设置: {speed_settings}")

# 获取当前力控阈值设置
force_settings = hand.get_force_settings()
print(f"力控阈值: {force_settings}")

# 获取设备ID
hand_id = hand.get_hand_id()
print(f"设备ID: {hand_id}")


# ============================================================
# 3. 状态读取 - 获取单个手指状态
# ============================================================

# 使用索引 (0-5)
status = hand.get_finger_status(3)  # 食指
print(f"食指状态: 角度={status.angle_deg}°, 受力={status.force}g, 状态={status.status_text}")

# 使用英文名
status = hand.get_finger_status('index')
status = hand.get_finger_status('thumb_bend')
status = hand.get_finger_status('thumb_rot')

# 使用中文名
status = hand.get_finger_status('食指')
status = hand.get_finger_status('大拇指弯曲')
status = hand.get_finger_status('小拇指')


# ============================================================
# 4. 状态读取 - 获取完整状态对象
# ============================================================

# 获取完整状态 (包含所有信息)
full_status = hand.get_all_status()

print(f"设备ID: {full_status.hand_id}")
print(f"是否有故障: {full_status.is_any_fault}")
print(f"是否静止: {full_status.is_all_idle}")
print(f"所有角度: {full_status.angles}")
print(f"所有受力: {full_status.forces}")

# 遍历每个手指的详细状态
for finger in full_status.fingers:
    print(f"{finger.name}: {finger.angle_deg:.1f}°, {finger.force}g, {finger.status_text}")

# 打印格式化的状态表
hand.print_status()


# ============================================================
# 5. 运动控制 - 单指运动
# ============================================================

# 使用索引 (0=小拇指, 1=无名指, 2=中指, 3=食指, 4=拇指弯, 5=拇指转)
hand.move_single_finger(0, 1200, speed=2000, force=600, wait=True)   # 小拇指
hand.move_single_finger(1, 1200, wait=True)   # 无名指
hand.move_single_finger(2, 1200, wait=True)   # 中指
hand.move_single_finger(3, 1300, wait=True)   # 食指
hand.move_single_finger(4, 1200, wait=True)   # 大拇指弯曲
hand.move_single_finger(5, 1500, wait=True)   # 大拇指旋转

# 使用英文名
hand.move_single_finger('little', 900, wait=True)      # 小拇指闭合
hand.move_single_finger('ring', 900, wait=True)        # 无名指闭合
hand.move_single_finger('middle', 900, wait=True)      # 中指闭合
hand.move_single_finger('index', 900, wait=True)       # 食指闭合
hand.move_single_finger('thumb_bend', 1100, wait=True) # 拇指弯曲闭合
hand.move_single_finger('thumb_rot', 600, wait=True)   # 拇指旋转闭合

# 使用中文名
hand.move_single_finger('食指', 1500, speed=1500, force=500, wait=True)
hand.move_single_finger('大拇指弯曲', 1300, wait=True)

# 不等待运动完成 (异步)
hand.move_single_finger('index', 1700, wait=False)
# 可以继续做其他事情...
time.sleep(0.5)
# 检查是否还在运动
status = hand.get_finger_status('index')
print(f"食指状态: {status.status_text}")


# ============================================================
# 6. 运动控制 - 多指同时运动
# ============================================================

# 使用字典指定多个手指的目标角度
hand.move_multiple_fingers({
    'index': 1300,
    'middle': 1300,
    'ring': 1300,
}, speed=2000, force=600, wait=True)

# 混合使用不同标识
hand.move_multiple_fingers({
    0: 900,           # 小拇指闭合
    'ring': 900,      # 无名指闭合
    '中指': 900,      # 中指闭合
    3: 1700,          # 食指张开
}, wait=True)

# 复杂手势: 比"OK"手势
hand.move_multiple_fingers({
    'little': 900,    # 小指弯曲
    'ring': 900,      # 无名指弯曲
    'middle': 900,    # 中指弯曲
    'index': 1700,    # 食指伸直
    'thumb_bend': 1300,  # 拇指伸直
    'thumb_rot': 1500,
}, speed=2000, wait=True)


# ============================================================
# 7. 运动控制 - 所有手指同时运动
# ============================================================

# 控制所有6个手指 (顺序: 小指,无名,中指,食指,拇指弯,拇指转)
hand.move_all_fingers(
    angles=[900, 900, 900, 900, 1100, 600],  # 握拳
    speed=2000,
    force=600,
    wait=True
)

hand.move_all_fingers(
    angles=[1740, 1740, 1740, 1740, 1350, 1800],  # 完全张开
    speed=2000,
    wait=True
)

# -1 表示保持当前角度不变
hand.move_all_fingers(
    angles=[-1, -1, -1, 1300, -1, -1],  # 只移动食指到1300，其他保持
    wait=True
)


# ============================================================
# 8. 运动控制 - 快捷手势
# ============================================================

# 张开所有手指
hand.open_all(speed=2000, wait=True)

# 闭合所有手指 (抓握)
hand.close_all(speed=2000, force=600, wait=True)


# ============================================================
# 9. 运动控制 - 等待与停止
# ============================================================

# 等待运动完成
target_angles = [1300, 1300, 1300, 1300, 1200, 1500]
hand.move_all_fingers(target_angles, wait=False)  # 异步发送
success = hand.wait_for_motion(target_angles, timeout=10.0)
print(f"运动完成: {success}")

# 暂停运动
hand.stop(emergency=False)

# 急停 (立即停止，需要清除错误才能继续)
hand.stop(emergency=True)


# ============================================================
# 10. 参数设置 - 速度、力控、模式
# ============================================================

# 设置所有手指速度 (0-4000, -1表示不修改)
hand.set_speed([2000, 2000, 2000, 2000, 2000, 2000])
hand.set_speed([-1, -1, -1, 3000, -1, -1])  # 只改食指速度为3000

# 设置所有手指力控阈值 (单位: g)
hand.set_force([600, 600, 600, 600, 600, 600])
hand.set_force([-1, -1, -1, 800, -1, -1])   # 只改食指力控为800g

# 设置运行模式
# 0: 速度力保护, 1: 力闭环, 2: 阻抗控制
hand.set_mode([0, 0, 0, 0, 0, 0])  # 全部设为速度力保护
hand.set_mode([-1, -1, -1, 1, -1, -1])  # 只改食指为力闭环模式


# ============================================================
# 11. 系统命令
# ============================================================

# 清除可清除的故障 (堵转、过流、通讯故障等)
hand.clear_error()

# 保存当前参数到Flash (断电不丢失)
hand.save_to_flash()

# 恢复出厂设置
hand.reset_to_factory()

# 力传感器校准 (注意: 会执行自动运动，需空载)
hand.calibrate_force_sensor(wait=True)


# ============================================================
# 12. 动作序列
# ============================================================

# 运行预置动作序列 (1-40)
# 1-13: 出厂固定手势 (张开、二指捏、握拳等)
# 14-40: 用户自定义手势
hand.run_action_sequence(1)   # 运行1号序列
time.sleep(2)
hand.run_action_sequence(13)  # 运行13号序列


# ============================================================
# 13. 触觉传感器 (仅带触觉的版本)
# ============================================================

# 读取触觉传感器数据
touch_data = hand.get_touch_data()
if touch_data:
    for finger_name, data in touch_data.items():
        print(f"{finger_name}:")
        print(f"  法向力: {data.normal_force:.2f} N")
        print(f"  切向力: {data.tangential_force:.2f} N")
        print(f"  方向: {data.direction}°" if data.direction != 65535 else "  方向: 无接触")
        print(f"  接近觉: {data.proximity}")


# ============================================================
# 14. 综合示例 - 执行一个完整的手势序列
# ============================================================

def demo_gesture_sequence(hand: RH56F1Hand):
    """演示手势序列"""
    
    # 1. 初始张开
    print("1. 张开所有手指")
    hand.open_all(speed=2000, wait=True)
    time.sleep(1)
    
    # 2. 握拳
    print("2. 握拳")
    hand.close_all(speed=2000, force=600, wait=True)
    time.sleep(1)
    
    # 3. 伸出食指 (指人)
    print("3. 伸出食指")
    hand.move_all_fingers(
        angles=[900, 900, 900, 1740, 1100, 600],
        wait=True
    )
    time.sleep(1)
    
    # 4. 剪刀手
    print("4. 剪刀手")
    hand.move_multiple_fingers({
        'little': 900,
        'ring': 900,
        'middle': 1740,
        'index': 1740,
        'thumb_bend': 1100,
    }, wait=True)
    time.sleep(1)
    
    # 5. OK手势
    print("5. OK手势")
    hand.move_multiple_fingers({
        'little': 1740,
        'ring': 1740,
        'middle': 1740,
        'index': 1300,
        'thumb_bend': 1300,
        'thumb_rot': 1500,
    }, wait=True)
    time.sleep(1)
    
    # 6. 最终张开
    print("6. 完成，张开")
    hand.open_all(wait=True)
    
    print("手势序列演示完成!")


# ============================================================
# 15. 综合示例 - 力控抓取演示
# ============================================================

def demo_force_control(hand: RH56F1Hand):
    """演示力控抓取 (安全抓取易碎物体)"""
    
    # 设置较低的力控阈值 (100g，适合抓取轻质易碎物体)
    hand.set_force([100, 100, 100, 100, 100, 100])
    
    # 设置较慢的速度
    hand.set_speed([1000] * 6)
    
    # 先张开
    hand.open_all(wait=True)
    time.sleep(1)
    
    # 闭合抓取 (会在接触到物体时因力控到位而停止)
    print("开始力控抓取...")
    hand.close_all(force=100, wait=True)
    
    # 读取停止原因
    status = hand.get_all_status()
    for finger in status.fingers:
        if finger.status == 3:  # 力控到位停止
            print(f"{finger.name}: 已接触到物体 (受力={finger.force}g)")
        elif finger.status == 2:  # 位置到位停止
            print(f"{finger.name}: 完全闭合 (未接触到物体)")
    
    # 保持抓握
    time.sleep(2)
    
    # 张开释放
    hand.open_all(wait=True)


# ============================================================
# 16. 综合示例 - 实时监控循环
# ============================================================

def demo_realtime_monitor(hand: RH56F1Hand):
    """演示实时状态监控"""
    
    print("实时状态监控 (按 Ctrl+C 退出)")
    print("-" * 60)
    
    try:
        while True:
            angles = hand.get_angles()
            forces = hand.get_forces()
            statuses = hand.get_statuses()
            
            # 格式化输出
            angle_str = " ".join([f"{a:4d}" for a in angles]) if angles else "N/A"
            force_str = " ".join([f"{f:4d}" for f in forces]) if forces else "N/A"
            
            # 状态简写: R=松开, G=抓取, P=到位, F=力控到位
            status_map = {0: 'R', 1: 'G', 2: 'P', 3: 'F', 5: 'C', 6: 'S', 7: 'E'}
            status_str = " ".join([status_map.get(s, '?') for s in statuses]) if statuses else "N/A"
            
            print(f"\r角度: [{angle_str}] | 受力: [{force_str}] | 状态: [{status_str}]", end="")
            
            time.sleep(0.1)
            
    except KeyboardInterrupt:
        print("\n\n监控结束")


# ============================================================
# 17. 手指索引对照表
# ============================================================

"""
手指索引对照:
┌─────┬──────────────┬─────────────────┬────────────────────┐
│ 索引 │ 英文名        │ 中文名           │ 角度范围 (0.1度)    │
├─────┼──────────────┼─────────────────┼────────────────────┤
│  0  │ 'little'     │ '小拇指'         │ 900 - 1740 (90-174°)│
│  1  │ 'ring'       │ '无名指'         │ 900 - 1740 (90-174°)│
│  2  │ 'middle'     │ '中指'           │ 900 - 1740 (90-174°)│
│  3  │ 'index'      │ '食指'           │ 900 - 1740 (90-174°)│
│  4  │ 'thumb_bend' │ '大拇指弯曲'      │ 1100 - 1350 (110-135°)│
│  5  │ 'thumb_rot'  │ '大拇指旋转'      │ 600 - 1800 (60-180°)│
└─────┴──────────────┴─────────────────┴────────────────────┘

状态码对照:
┌────┬──────────────────┐
│ 0  │ 正在松开          │
│ 1  │ 正在抓取          │
│ 2  │ 位置到位停止       │
│ 3  │ 力控到位停止       │
│ 5  │ 电流保护停止       │
│ 6  │ 电缸堵转停止       │
│ 7  │ 电缸故障停止       │
└────┴──────────────────┘

模式码对照:
┌────┬──────────────────┐
│ 0  │ 速度力保护         │
│ 1  │ 力闭环            │
│ 2  │ 阻抗控制           │
└────┴──────────────────┘
"""


# ============================================================
# 18. 完整使用流程示例
# ============================================================

def main():
    """完整的使用流程"""
    
    # 1. 连接
    hand = RH56F1Hand(port='/dev/tty.usbserial-BG02Q5G9')
    
    if not hand.connect():
        print("连接失败")
        return
    
    try:
        # 2. 检查状态
        print("=" * 60)
        print("初始状态")
        print("=" * 60)
        hand.print_status()
        
        # 3. 清除可能的故障
        if hand.get_all_status().is_any_fault:
            print("\n清除故障...")
            hand.clear_error()
            time.sleep(0.5)
        
        # 4. 设置安全参数
        print("\n设置运动参数...")
        hand.set_speed([2000] * 6)   # 中等速度
        hand.set_force([600] * 6)    # 中等力控
        
        # 5. 执行运动
        print("\n执行测试运动...")
        
        # 张开
        print("张开所有手指")
        hand.open_all(wait=True)
        time.sleep(1)
        
        # 食指弯曲
        print("食指弯曲到一半")
        hand.move_single_finger('index', 1300, wait=True)
        time.sleep(1)
        
        # 多指同时运动
        print("多指同时运动")
        hand.move_multiple_fingers({
            'index': 1700,
            'middle': 1700,
            'ring': 1700,
        }, wait=True)
        time.sleep(1)
        
        # 握拳
        print("握拳")
        hand.close_all(wait=True)
        time.sleep(1)
        
        # 张开结束
        print("张开结束")
        hand.open_all(wait=True)
        
        # 6. 最终状态
        print("\n" + "=" * 60)
        print("最终状态")
        print("=" * 60)
        hand.print_status()
        
    except KeyboardInterrupt:
        print("\n用户中断")
        hand.stop(emergency=True)
    except Exception as e:
        print(f"出错: {e}")
    finally:
        hand.disconnect()
        print("\n程序结束")


if __name__ == "__main__":
    main()