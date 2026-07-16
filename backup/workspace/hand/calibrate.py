#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RH56F1 灵巧手力传感器校准工具
"""

from rh56f1_hand import RH56F1Hand


def main():
    port = '/dev/ttyUSB0'
    
    print("=" * 50)
    print("    RH56F1 灵巧手力传感器校准工具")
    print("=" * 50)
    print()
    print("注意事项：")
    print("1. 校准前请确保灵巧手处于空载状态（没有抓取任何物体）")
    print("2. 校准过程中手指会运动，请勿触碰")
    print("3. 校准过程约需 6 秒")
    print()
    
    try:
        input("按 Enter 键开始校准...")
    except KeyboardInterrupt:
        print("\n已取消校准")
        return
    
    hand = RH56F1Hand(port=port)
    
    if not hand.connect():
        print("✗ 连接失败，请检查设备是否连接")
        return
    
    try:
        print("\n正在校准力传感器...")
        success = hand.calibrate_force_sensor(wait=True)
        
        if success:
            print("\n✓ 校准完成！")
            print("\n校准后状态：")
            hand.print_status()
        else:
            print("\n✗ 校准失败，请重试")
    except KeyboardInterrupt:
        print("\n⚠️ 校准被中断")
    except Exception as e:
        print(f"\n✗ 发生错误: {e}")
    finally:
        hand.disconnect()


if __name__ == "__main__":
    main()