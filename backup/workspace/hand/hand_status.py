#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RH56F1 灵巧手状态读取工具

使用示例:
    # 默认表格格式输出
    python hand_status.py
    
    # JSON 格式输出
    python hand_status.py --json
    
    # 指定串口端口
    python hand_status.py -p /dev/ttyUSB1
"""

import sys
import json
import argparse
from rh56f1_hand import RH56F1Hand


def status_to_dict(status):
    """将 HandStatus 对象转换为字典"""
    return {
        "hand_id": status.hand_id,
        "is_any_fault": status.is_any_fault,
        "is_all_idle": status.is_all_idle,
        "fingers": [
            {
                "name": f.name,
                "index": f.index,
                "angle_deg": f.angle_deg,
                "angle_raw": f.angle,
                "force_g": f.force,
                "current_mA": f.current,
                "temperature_c": f.temperature,
                "status": f.status,
                "status_text": f.status_text,
                "error": f.error,
                "error_text": f.error_text,
                "mode": f.mode,
                "mode_text": f.mode_text,
            }
            for f in status.fingers
        ],
        "angles_raw": status.angles,
        "forces_raw": status.forces,
        "currents_raw": status.currents,
        "temperatures_raw": status.temperatures,
        "statuses_raw": status.statuses,
        "errors_raw": status.errors,
        "modes_raw": status.modes,
    }


def main():
    # 根据操作系统自动选择默认端口
    if 'darwin' in sys.platform:
        default_port = '/dev/tty.usbserial-BG02Q5G9'  # macOS
    elif 'linux' in sys.platform:
        default_port = '/dev/ttyUSB0'  # Linux
    else:
        default_port = 'COM3'  # Windows

    parser = argparse.ArgumentParser(description="RH56F1 灵巧手状态读取工具")
    parser.add_argument('-p', '--port', type=str, default=default_port,
                        help=f"串口设备路径 (默认: {default_port})")
    parser.add_argument('--json', action='store_true',
                        help="以 JSON 格式输出状态信息")
    parser.add_argument('--force', action='store_true',
                        help="仅输出6个手指的受力值（空格分隔）")
    
    args = parser.parse_args()
    
    hand = RH56F1Hand(port=args.port)
    
    if not hand.connect():
        sys.exit(1)
    
    try:
        status = hand.get_all_status()
        
        if args.force:
            # 小拇指', '无名指', '中指', '食指', '大拇指弯曲', '大拇指旋转'
            forces = status.forces

            print(f"{forces[0]} {forces[1]} {forces[2]} {forces[3]} {forces[4]} {forces[5]}")
        elif args.json:
            print(json.dumps(status_to_dict(status), indent=2, ensure_ascii=False))
        else:
            hand.print_status()
    finally:
        hand.disconnect()


if __name__ == "__main__":
    main()
