#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
手指运动控制 Demo - RH56F1 灵巧手
================================
通过命令行参数 (Flag) 动态控制运动模式，并读取状态与力量传感器

使用示例:
    # 单指运动
    python hand_demo.py -m single -t index 1300
    
    # 多指运动 (两种格式都支持)
    python hand_demo.py -m multi -t index 1300 middle 1300 ring 900
    python hand_demo.py -m multi -t "index:1300,middle:1300,ring:900"
    
    # 复位 (所有手指张开)
    python hand_demo.py -m reset
    
"""

import argparse
import time
from rh56f1_hand import RH56F1Hand

# 手指索引对照
FINGER_MAP = {
    '0': 'little', '1': 'ring', '2': 'middle', '3': 'index', 
    '4': 'thumb_bend', '5': 'thumb_rot',
    '小拇指': 'little', '无名指': 'ring', '中指': 'middle', 
    '食指': 'index', '大拇指弯曲': 'thumb_bend', '大拇指旋转': 'thumb_rot',
    'thumb_b': 'thumb_bend', 'thumb_r': 'thumb_rot',
}


def parse_targets(targets_str: str) -> dict:
    """解析手指:角度 格式的字符串 (如 "index:1300,middle:1300")"""
    result = {}
    pairs = targets_str.split(',')
    for pair in pairs:
        pair = pair.strip()
        if ':' not in pair:
            continue
        finger, angle_str = pair.split(':', 1)
        finger = finger.strip().lower()
        try:
            angle = int(angle_str.strip())
        except ValueError:
            print(f"⚠️ 跳过无效角度: {angle_str}")
            continue
        
        # 转换索引为英文名
        if finger in FINGER_MAP:
            finger = FINGER_MAP[finger]
        
        result[finger] = angle
    return result


def parse_targets_list(targets: list) -> dict:
    """解析交替的手指和角度列表 (如 ["index", "1300", "middle", "1300"])"""
    result = {}
    for i in range(0, len(targets), 2):
        if i + 1 >= len(targets):
            break
        finger = targets[i].lower()
        try:
            angle = int(targets[i + 1])
        except ValueError:
            print(f"⚠️ 跳过无效角度: {targets[i + 1]}")
            continue
        
        # 转换索引为英文名
        if finger in FINGER_MAP:
            finger = FINGER_MAP[finger]
        
        result[finger] = angle
    return result


def main():
    # ==========================================
    # 1. 设置命令行参数解析
    # ==========================================
    parser = argparse.ArgumentParser(
        description="因时机器人 RH56F1 灵巧手命令行控制工具",
        formatter_class=argparse.RawTextHelpFormatter
    )
    
    parser.add_argument('-p', '--port', type=str, default='/dev/ttyUSB0', 
                        help="串口设备路径 (默认: /dev/ttyUSB0)")
    
    parser.add_argument('-m', '--mode', type=str, choices=['single', 'multi', 'reset'], required=True,
                        help="控制/读取模式:\n"
                             "  single : 控制单个手指\n"
                             "  multi  : 同时控制多个手指\n"
                             "  reset  : 所有手指全部张开复位")
    
    parser.add_argument('-t', '--targets', nargs='+', default=None,
                        help="目标手指及角度 (空格分隔)。\n"
                             "示例: -t index 1300 middle 1300 ring 900")
    
    args = parser.parse_args()

    # 解析目标手指及角度
    target_dict = {}
    if args.mode in ['single', 'multi']:
        if args.targets is None:
            print("参数错误: single 和 multi 模式需要提供 -t 参数！")
            return
        
        # 使用空格分隔格式解析
        target_dict = parse_targets_list(args.targets)
        
        if not target_dict:
            print("参数错误: 未能解析到有效的手指和角度！")
            return
            
        if args.mode == 'single' and len(target_dict) > 1:
            print("警告: single 模式下指定了多个手指，仅会执行第一个！")

    # ==========================================
    # 2. 连接设备并执行控制/读取
    # ==========================================
    hand = RH56F1Hand(port=args.port)
    if not hand.connect():
        print("连接失败，请检查设备是否连接或端口参数 (-p) 是否正确。")
        return

    try:
        if args.mode in ['single', 'multi', 'reset']:
            print(f"\n>>> 正在执行模式: [{args.mode.upper()}] <<<\n")
        
        if args.mode == 'single':
            finger_name = list(target_dict.keys())[0]
            angle_val = target_dict[finger_name]
            print(f"--- 目标: 单指运动 [{finger_name}] -> {angle_val} ---")
            hand.move_single_finger(finger_name, angle_val, wait=True)
            print("\n✓ 指令执行完毕！")
            
        elif args.mode == 'multi':
            print(f"--- 目标: 多指协同运动 {target_dict} ---")
            hand.move_multiple_fingers(target_dict, speed=1500, force=500, wait=True)
            print("\n✓ 指令执行完毕！")
            
        elif args.mode == 'reset':
            print("--- 目标: 所有手指张开复位 ---")
            hand.open_all(wait=True)
            print("\n✓ 指令执行完毕！")
            
    except KeyboardInterrupt:
        print("\n⚠️ 动作被用户中断 (Ctrl+C)")
    except Exception as e:
        print(f"\n❌ 发生运行错误: {e}")
    finally:
        hand.disconnect()

if __name__ == "__main__":
    main()
