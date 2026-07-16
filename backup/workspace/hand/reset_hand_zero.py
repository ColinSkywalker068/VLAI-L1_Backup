#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RH56F1 灵巧手状态归零/复位工具
===============================

功能:
1. 清除所有故障码
2. 将所有手指归零 (张开到初始位置)
3. 力传感器校准 (归零)
4. 恢复出厂设置 (可选)

手指归零的几种方式:
- soft_zero: 软归零 - 张开所有手指到最大角度 (推荐日常使用)
- force_calibrate: 力传感器校准 - 重新校准力传感器零点
- factory_reset: 恢复出厂设置 - 重置所有参数 (谨慎使用)
- full_reset: 完整复位 - 清除故障 + 张开手指 + 力传感器校准

使用示例:
    # 软归零 (张开所有手指)
    python hand/reset_hand_zero.py
    
    # 力传感器校准
    python hand/reset_hand_zero.py --mode force_calibrate
    
    # 完整复位
    python hand/reset_hand_zero.py --mode full_reset
    
    # 恢复出厂设置
    python hand/reset_hand_zero.py --mode factory_reset
"""

from rh56f1_hand import RH56F1Hand, create_hand
import time
import argparse
import sys


def soft_zero(hand: RH56F1Hand, speed: int = 2000) -> bool:
    """
    软归零 - 将所有手指张开到初始位置
    
    这是最常用的归零方式，将手指恢复到完全张开的状态。
    
    参数:
        hand: 灵巧手对象
        speed: 运动速度
    
    返回:
        是否成功
    """
    print("\n" + "=" * 60)
    print("              软归零 - 张开所有手指")
    print("=" * 60)
    
    # 1. 清除故障
    print("\n[1] 清除故障码...")
    hand.clear_error()
    time.sleep(0.5)
    
    # 2. 检查当前状态
    print("\n[2] 当前状态:")
    status = hand.get_all_status()
    print(f"  角度: {status.angles}")
    print(f"  受力: {status.forces}")
    print(f"  状态: {[f.status_text for f in status.fingers]}")
    
    # 3. 张开所有手指
    print("\n[3] 张开所有手指...")
    success = hand.open_all(speed=speed, wait=True)
    
    if success:
        print("\n✓ 所有手指已张开到初始位置")
    else:
        print("\n⚠️ 张开手指可能未完全成功")
    
    # 4. 确认最终状态
    time.sleep(0.5)
    final_status = hand.get_all_status()
    print(f"\n[4] 最终状态:")
    print(f"  角度: {final_status.angles}")
    print(f"  受力: {final_status.forces}")
    
    return success


def force_calibrate(hand: RH56F1Hand) -> bool:
    """
    力传感器校准 - 重新校准力传感器的零点
    
    注意: 校准过程中手指会运动，请确保灵巧手处于空载状态！
    
    参数:
        hand: 灵巧手对象
    
    返回:
        是否成功
    """
    print("\n" + "=" * 60)
    print("              力传感器校准")
    print("=" * 60)
    
    print("\n⚠️  警告: 校准过程中手指会运动!")
    print("    请确保:")
    print("    1. 灵巧手没有抓握任何物体")
    print("    2. 手指处于自由状态")
    print("    3. 周围有足够的空间")
    
    # 先张开手指
    print("\n[1] 先张开所有手指...")
    hand.open_all(speed=1500, wait=True)
    time.sleep(1)
    
    # 执行校准
    print("\n[2] 开始力传感器校准...")
    print("    (请等待约6秒)")
    
    success = hand.calibrate_force_sensor(wait=True)
    
    if success:
        print("\n✓ 力传感器校准完成")
    else:
        print("\n✗ 力传感器校准失败")
    
    return success


def factory_reset(hand: RH56F1Hand) -> bool:
    """
    恢复出厂设置 - 重置所有参数到出厂默认值
    
    ⚠️ 谨慎使用! 这会清除所有自定义设置。
    
    参数:
        hand: 灵巧手对象
    
    返回:
        是否成功
    """
    print("\n" + "=" * 60)
    print("              恢复出厂设置")
    print("=" * 60)
    
    print("\n⚠️  警告: 此操作将重置所有参数到出厂默认值!")
    print("    包括:")
    print("    - 速度设置")
    print("    - 力控阈值")
    print("    - 运行模式")
    print("    - 其他自定义参数")
    
    # 先显示当前状态
    print("\n[1] 当前状态:")
    status = hand.get_all_status()
    print(f"  速度设置: {status.speed_settings}")
    print(f"  力控设置: {status.force_settings}")
    print(f"  运行模式: {status.modes}")
    
    # 执行恢复
    print("\n[2] 执行恢复出厂设置...")
    success = hand.reset_to_factory()
    
    if success:
        print("\n✓ 恢复出厂设置成功")
        print("  建议重新进行力传感器校准")
    else:
        print("\n✗ 恢复出厂设置失败")
    
    return success


def full_reset(hand: RH56F1Hand, speed: int = 2000) -> bool:
    """
    完整复位 - 清除故障 + 张开手指 + 力传感器校准
    
    这是最全面的复位方式，适合在出现问题时使用。
    
    参数:
        hand: 灵巧手对象
        speed: 运动速度
    
    返回:
        是否成功
    """
    print("\n" + "=" * 60)
    print("              完整复位")
    print("=" * 60)
    
    all_success = True
    
    # 1. 清除故障
    print("\n[1] 清除所有故障码...")
    hand.clear_error()
    time.sleep(0.5)
    
    # 检查故障是否清除
    status = hand.get_all_status()
    if status.is_any_fault:
        print("  ⚠️ 仍有故障未清除")
        all_success = False
    else:
        print("  ✓ 故障已清除")
    
    # 2. 张开所有手指
    print("\n[2] 张开所有手指...")
    success = hand.open_all(speed=speed, wait=True)
    if success:
        print("  ✓ 手指已张开")
    else:
        print("  ✗ 张开手指失败")
        all_success = False
    time.sleep(1)
    
    # 3. 力传感器校准
    print("\n[3] 力传感器校准...")
    print("    (请等待约6秒，确保手指处于自由状态)")
    success = hand.calibrate_force_sensor(wait=True)
    if success:
        print("  ✓ 力传感器校准完成")
    else:
        print("  ✗ 力传感器校准失败")
        all_success = False
    
    # 4. 保存参数
    print("\n[4] 保存参数到Flash...")
    success = hand.save_to_flash()
    if success:
        print("  ✓ 参数已保存")
    else:
        print("  ✗ 保存参数失败")
        all_success = False
    
    # 5. 最终状态
    print("\n[5] 最终状态:")
    time.sleep(0.5)
    final_status = hand.get_all_status()
    print(f"  角度: {final_status.angles}")
    print(f"  受力: {final_status.forces}")
    print(f"  故障: {'有' if final_status.is_any_fault else '无'}")
    
    print("\n" + "=" * 60)
    if all_success:
        print("              ✓ 完整复位成功")
    else:
        print("              ⚠️ 复位完成，但部分步骤失败")
    print("=" * 60)
    
    return all_success


def quick_zero(hand: RH56F1Hand) -> bool:
    """
    快速归零 - 仅清除故障并张开手指
    
    最快的归零方式，适合日常使用。
    
    参数:
        hand: 灵巧手对象
    
    返回:
        是否成功
    """
    print("\n" + "=" * 60)
    print("              快速归零")
    print("=" * 60)
    
    # 清除故障
    print("\n清除故障...")
    hand.clear_error()
    time.sleep(0.3)
    
    # 张开手指
    print("张开手指...")
    success = hand.open_all(speed=2500, wait=True)
    
    if success:
        print("✓ 快速归零完成")
    else:
        print("✗ 归零失败")
    
    return success


# ============================================================
# 主程序
# ============================================================

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='RH56F1 灵巧手状态归零/复位工具')
    parser.add_argument('--port', type=str, default='/dev/ttyUSB0',
                        help='串口地址 (默认: /dev/ttyUSB0)')
    parser.add_argument('--hand-id', type=int, default=1,
                        help='灵巧手ID (默认: 1)')
    parser.add_argument('--mode', type=str, default='soft_zero',
                        choices=['quick', 'soft_zero', 'force_calibrate', 'factory_reset', 'full_reset'],
                        help='''归零模式:
    quick - 快速归零 (清除故障+张开)
    soft_zero - 软归零 (清除故障+张开+显示状态)
    force_calibrate - 力传感器校准
    factory_reset - 恢复出厂设置
    full_reset - 完整复位 (清除故障+张开+力校准+保存)''')
    parser.add_argument('--speed', type=int, default=2000,
                        help='运动速度 (默认: 2000)')
    
    args = parser.parse_args()
    
    # 连接灵巧手
    print(f"正在连接到灵巧手 (port={args.port}, id={args.hand_id})...")
    hand = RH56F1Hand(port=args.port, hand_id=args.hand_id)
    
    if not hand.connect():
        print("连接失败，请检查串口配置")
        sys.exit(1)
    
    try:
        if args.mode == 'quick':
            quick_zero(hand)
        elif args.mode == 'soft_zero':
            soft_zero(hand, speed=args.speed)
        elif args.mode == 'force_calibrate':
            force_calibrate(hand)
        elif args.mode == 'factory_reset':
            factory_reset(hand)
        elif args.mode == 'full_reset':
            full_reset(hand, speed=args.speed)
            
    except KeyboardInterrupt:
        print("\n\n用户中断")
        hand.stop(emergency=False)
    except Exception as e:
        print(f"\n出错: {e}")
        import traceback
        traceback.print_exc()
    finally:
        hand.disconnect()
        print("\n程序结束")