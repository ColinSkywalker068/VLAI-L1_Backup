#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
因时机器人 RH56F1 灵巧手 Python 控制库
==========================================
版本: 1.0.0
作者: 基于因时机器人官方手册开发
协议: RS485 / Modbus RTU

功能:
- 完整的寄存器读写封装
- 手指状态实时读取
- 单指/多指运动控制
- 力控/速度/模式配置
- 触觉传感器数据读取
- 故障检测与清除
- 参数保存与恢复出厂

使用示例:
    from rh56f1_hand import RH56F1Hand
    
    hand = RH56F1Hand(port='/dev/tty.usbserial-BG02Q5G9')
    hand.connect()
    
    # 读取状态
    status = hand.get_all_status()
    print(f"当前角度: {status['angles']}")
    
    # 控制食指弯曲
    hand.move_single_finger('index', 1300, speed=2000, force=600)
    
    hand.disconnect()
"""

import serial
import time
import struct
from typing import Optional, List, Tuple, Dict, Any, Union
from dataclasses import dataclass, field
from enum import IntEnum


# ==================== 枚举定义 ====================

class FingerName(IntEnum):
    """手指索引"""
    LITTLE = 0      # 小拇指
    RING = 1        # 无名指
    MIDDLE = 2      # 中指
    INDEX = 3       # 食指
    THUMB_BEND = 4  # 大拇指弯曲
    THUMB_ROT = 5   # 大拇指旋转


class MotionStatus(IntEnum):
    """运动状态码 (手册 表46)"""
    RELEASING = 0       # 正在松开
    GRASPING = 1        # 正在抓取
    POSITION_REACHED = 2    # 位置到位停止
    FORCE_REACHED = 3       # 力控到位停止
    CURRENT_PROTECTION = 5  # 电流保护停止
    STALL = 6               # 电缸堵转停止
    FAULT = 7               # 电缸故障停止


class ControlMode(IntEnum):
    """控制模式 (手册 表48)"""
    SPEED_FORCE_PROTECT = 0  # 速度力保护
    FORCE_CLOSED_LOOP = 1    # 力闭环
    IMPEDANCE = 2            # 阻抗控制


class BaudRate(IntEnum):
    """波特率设置"""
    B115200 = 0
    B57600 = 1
    B19200 = 2
    B921600 = 3


class FaultCode:
    """故障码位定义 (手册 表44)"""
    STALL = 0       # 堵转故障
    OVER_TEMP = 1   # 过温故障
    OVER_CURRENT = 2    # 过流故障
    MOTOR_ERROR = 3     # 电机异常
    COMM_ERROR = 4      # 通讯故障
    
    MEANINGS = ['堵转', '过温', '过流', '电机异常', '通讯故障']


# ==================== 数据类定义 ====================

@dataclass
class FingerStatus:
    """单个手指状态"""
    name: str
    index: int
    angle: int = 0          # 当前角度 (单位: 0.1度)
    angle_deg: float = 0.0  # 当前角度 (单位: 度)
    force: int = 0          # 受力 (单位: g)
    current: int = 0        # 电流 (单位: mA)
    temperature: int = 0    # 温度 (单位: ℃)
    status: int = 0         # 运动状态
    status_text: str = ""   # 状态描述
    error: int = 0          # 故障码
    error_text: str = ""    # 故障描述
    mode: int = 0           # 运行模式
    mode_text: str = ""     # 模式描述


@dataclass
class HandStatus:
    """灵巧手完整状态"""
    hand_id: int = 1
    angles: List[int] = field(default_factory=lambda: [0]*6)
    forces: List[int] = field(default_factory=lambda: [0]*6)
    currents: List[int] = field(default_factory=lambda: [0]*6)
    temperatures: List[int] = field(default_factory=lambda: [0]*6)
    statuses: List[int] = field(default_factory=lambda: [0]*6)
    errors: List[int] = field(default_factory=lambda: [0]*6)
    modes: List[int] = field(default_factory=lambda: [0]*6)
    speed_settings: List[int] = field(default_factory=lambda: [0]*6)
    force_settings: List[int] = field(default_factory=lambda: [0]*6)
    fingers: List[FingerStatus] = field(default_factory=list)
    
    @property
    def is_any_fault(self) -> bool:
        """是否有任何故障"""
        return any(e != 0 for e in self.errors)
    
    @property
    def is_all_idle(self) -> bool:
        """是否所有手指都停止"""
        return all(s in [2, 3, 5, 6, 7] for s in self.statuses)


@dataclass
class TouchData:
    """触觉传感器数据 (单个手指)"""
    normal_force: float = 0.0    # 法向力 (N)
    tangential_force: float = 0.0 # 切向力 (N)
    direction: int = 0           # 切向力方向 (度), 65535表示无接触
    proximity: int = 0           # 接近觉值


# ==================== 寄存器地址映射 ====================

class RegisterMap:
    """寄存器地址映射 (基于 RH56F1 手册 表30)"""
    ID = 1000
    BAUDRATE = 1001
    CLEAR_ERROR = 1003
    SAVE_FLASH = 1004
    RESET_PARA = 1005
    FORCE_CLB = 1007
    CURRENT_LIMIT = 1016
    DEFAULT_SPEED = 1022
    DEFAULT_FORCE = 1028
    POS_SET = 1034
    ANGLE_SET = 1040
    FORCE_SET = 1046
    SPEED_SET = 1052
    POS_ACT = 1058
    ANGLE_ACT = 1064
    FORCE_ACT = 1070
    CURRENT = 1076
    ERROR = 1082
    STATUS = 1088
    TEMP = 1094
    MODE = 1100
    PAUSE = 1130
    STOP = 1131
    ACTION_SEQ = 2160
    ACTION_RUN = 2162
    TOUCH_BASE = 3000


# ==================== 主控制类 ====================

class RH56F1Hand:
    """
    因时机器人 RH56F1 灵巧手控制类
    
    支持 RS485 / Modbus RTU 协议通信
    """
    
    # 手指名称映射
    FINGER_NAMES = ['小拇指', '无名指', '中指', '食指', '大拇指弯曲', '大拇指旋转']
    FINGER_KEYS = ['little', 'ring', 'middle', 'index', 'thumb_bend', 'thumb_rot']
    
    # 角度范围 (手册 表35)
    ANGLE_RANGES = {
        'little': (900, 1740),      # 90° - 174°
        'ring': (900, 1740),
        'middle': (900, 1740),
        'index': (900, 1740),
        'thumb_bend': (1100, 1350), # 110° - 135°
        'thumb_rot': (600, 1800),   # 60° - 180°
    }
    
    # 状态码描述
    STATUS_TEXTS = {
        0: '正在松开', 1: '正在抓取', 2: '位置到位停止',
        3: '力控到位停止', 5: '电流保护停止', 6: '电缸堵转停止', 7: '电缸故障停止',
    }
    
    # 模式描述
    MODE_TEXTS = {0: '速度力保护', 1: '力闭环', 2: '阻抗控制'}
    
    def __init__(self, port: str, hand_id: int = 1, baudrate: int = 115200, timeout: float = 0.2):
        """
        初始化灵巧手对象
        
        参数:
            port: 串口号 (如 '/dev/tty.usbserial-BG02Q5G9' 或 'COM3')
            hand_id: 灵巧手ID号 (1-254)
            baudrate: 波特率 (默认115200)
            timeout: 串口超时时间
        """
        self.port = port
        self.hand_id = hand_id
        self.baudrate = baudrate
        self.timeout = timeout
        self.ser: Optional[serial.Serial] = None
        self._connected = False
        
    # ==================== 连接管理 ====================
    
    def connect(self) -> bool:
        """连接灵巧手"""
        try:
            self.ser = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                timeout=self.timeout,
                bytesize=serial.EIGHTBITS,
                stopbits=serial.STOPBITS_ONE,
                parity=serial.PARITY_NONE
            )
            self._connected = True
            print(f"✓ 已连接到灵巧手 (ID={self.hand_id}, port={self.port})")
            return True
        except Exception as e:
            print(f"✗ 连接失败: {e}")
            return False
    
    def disconnect(self):
        """断开连接"""
        if self.ser and self.ser.is_open:
            self.ser.close()
        self._connected = False
        print("✓ 已断开连接")
    
    @property
    def is_connected(self) -> bool:
        """是否已连接"""
        return self._connected and self.ser is not None and self.ser.is_open
    
    def _check_connection(self):
        """检查连接状态"""
        if not self.is_connected:
            raise ConnectionError("灵巧手未连接，请先调用 connect()")
    
    # ==================== 底层通信 ====================
    
    def _calculate_checksum(self, data: List[int]) -> int:
        """计算校验和 (除帧头外所有数据的累加和的低字节)"""
        return sum(data[2:]) & 0xFF
    
    def _clear_buffer(self):
        """清空串口缓冲区"""
        if self.ser:
            self.ser.reset_input_buffer()
            self.ser.reset_output_buffer()
    
    def read_register(self, reg_addr: int, data_length: int, retry: int = 3) -> Optional[List[int]]:
        """
        读取寄存器
        
        参数:
            reg_addr: 寄存器起始地址
            data_length: 读取字节长度
            retry: 重试次数
        
        返回:
            读取到的字节列表，失败返回None
        """
        self._check_connection()
        
        for attempt in range(retry):
            self.ser.reset_input_buffer()
            
            # 构建指令帧 (手册 表4)
            cmd = [0xEB, 0x90, self.hand_id, 0x04, 0x11]
            cmd.append(reg_addr & 0xFF)
            cmd.append((reg_addr >> 8) & 0xFF)
            cmd.append(data_length)
            cmd.append(self._calculate_checksum(cmd))
            
            try:
                self.ser.write(bytes(cmd))
                
                # [修复] 放弃不可靠的 sleep + read_all，改为根据预期长度阻塞读取
                expected_len = 7 + data_length
                recv = self.ser.read(expected_len)  # read() 会利用初始化时的 timeout 自动等待
                
                # 如果没读够，可能是系统底层的缓冲区还没合并，再给个小延迟补读一次
                if len(recv) < expected_len:
                    time.sleep(0.05)
                    recv += self.ser.read_all()
                
                # 转换为 list 方便后续处理
                recv = list(recv)

                if len(recv) < 7:
                    continue
                
                return list(recv[7:7+data_length])
                
            except Exception as e:
                if attempt == retry - 1:
                    print(f"读取寄存器失败: {e}")
                continue
        
        return None
    
    def write_register(self, reg_addr: int, data_bytes: List[int], retry: int = 3) -> bool:
        """
        写入寄存器
        
        参数:
            reg_addr: 寄存器起始地址
            data_bytes: 要写入的字节数据
            retry: 重试次数
        
        返回:
            是否成功
        """
        self._check_connection()
        
        for attempt in range(retry):
            self.ser.reset_input_buffer()
            
            # 构建指令帧 (手册 表8)
            cmd = [0xEB, 0x90, self.hand_id, len(data_bytes) + 3, 0x12]
            cmd.append(reg_addr & 0xFF)
            cmd.append((reg_addr >> 8) & 0xFF)
            cmd.extend(data_bytes)
            cmd.append(self._calculate_checksum(cmd))
            
            try:
                self.ser.write(bytes(cmd))
                time.sleep(0.05)
                recv = self.ser.read_all()
                
                if len(recv) >= 8 and recv[0] == 0x90 and recv[1] == 0xEB:
                    return True
                    
            except Exception as e:
                if attempt == retry - 1:
                    print(f"写入寄存器失败: {e}")
                continue
        
        return False
    
    def _parse_int16(self, byte_list: List[int], offset: int = 0) -> int:
        """解析16位有符号整数 (小端模式)"""
        if len(byte_list) < offset + 2:
            return 0
        value = byte_list[offset] | (byte_list[offset+1] << 8)
        if value > 32767:
            value -= 65536
        return value
    
    def _parse_uint16(self, byte_list: List[int], offset: int = 0) -> int:
        """解析16位无符号整数 (小端模式)"""
        if len(byte_list) < offset + 2:
            return 0
        return byte_list[offset] | (byte_list[offset+1] << 8)
    
    def _parse_int16_array(self, byte_list: List[int], count: int) -> List[int]:
        """解析16位有符号整数数组"""
        values = []
        for i in range(count):
            if i * 2 + 1 < len(byte_list):
                values.append(self._parse_int16(byte_list, i * 2))
        return values
    
    def _parse_uint16_array(self, byte_list: List[int], count: int) -> List[int]:
        """解析16位无符号整数数组"""
        values = []
        for i in range(count):
            if i * 2 + 1 < len(byte_list):
                values.append(self._parse_uint16(byte_list, i * 2))
        return values
    
    def _int16_to_bytes(self, value: int) -> List[int]:
        """将16位整数转换为字节 (小端模式)"""
        return [value & 0xFF, (value >> 8) & 0xFF]
    
    # ==================== 手指索引转换 ====================
    
    def _get_finger_index(self, finger: Union[int, str]) -> int:
        """获取手指索引"""
        if isinstance(finger, int):
            if 0 <= finger <= 5:
                return finger
        elif isinstance(finger, str):
            finger_lower = finger.lower()
            if finger_lower in self.FINGER_KEYS:
                return self.FINGER_KEYS.index(finger_lower)
            if finger_lower in ['小拇指', 'little']:
                return 0
            elif finger_lower in ['无名指', 'ring']:
                return 1
            elif finger_lower in ['中指', 'middle']:
                return 2
            elif finger_lower in ['食指', 'index']:
                return 3
            elif finger_lower in ['大拇指弯曲', 'thumb_bend', 'thumb_b']:
                return 4
            elif finger_lower in ['大拇指旋转', 'thumb_rot', 'thumb_r']:
                return 5
        raise ValueError(f"无效的手指标识: {finger}")
    
    def _validate_angle(self, finger: Union[int, str], angle: int) -> bool:
        """验证角度是否在有效范围内"""
        if angle == -1:
            return True  # -1 表示保持当前位置
        
        idx = self._get_finger_index(finger)
        key = self.FINGER_KEYS[idx]
        min_ang, max_ang = self.ANGLE_RANGES[key]
        
        if min_ang <= angle <= max_ang:
            return True
        
        # 允许微小超出 (机械公差)
        if min_ang - 10 <= angle <= max_ang + 10:
            return True
            
        return False
    
    # ==================== 状态读取 ====================
    
    def get_hand_id(self) -> Optional[int]:
        """读取设备ID"""
        data = self.read_register(RegisterMap.ID, 2)
        if data and len(data) >= 2:
            return self._parse_int16(data)
        return None
    
    def get_angles(self) -> Optional[List[int]]:
        """读取所有手指当前角度 (单位: 0.1度)"""
        data = self.read_register(RegisterMap.ANGLE_ACT, 12)
        if data and len(data) >= 12:
            return self._parse_int16_array(data, 6)
        return None
    
    def get_forces(self) -> Optional[List[int]]:
        """读取所有手指受力 (单位: g)"""
        data = self.read_register(RegisterMap.FORCE_ACT, 12)
        if data and len(data) >= 12:
            return self._parse_uint16_array(data, 6)
        return None
    
    def get_currents(self) -> Optional[List[int]]:
        """读取所有电缸电流 (单位: mA)"""
        data = self.read_register(RegisterMap.CURRENT, 12)
        if data and len(data) >= 12:
            return self._parse_int16_array(data, 6)
        return None
    
    def get_temperatures(self) -> Optional[List[int]]:
        """读取所有电缸温度 (单位: ℃)"""
        data = self.read_register(RegisterMap.TEMP, 12)
        if data and len(data) >= 12:
            return self._parse_int16_array(data, 6)
        return None
    
    def get_statuses(self) -> Optional[List[int]]:
        """读取所有手指运动状态"""
        data = self.read_register(RegisterMap.STATUS, 12)
        if data and len(data) >= 12:
            return self._parse_int16_array(data, 6)
        return None
    
    def get_errors(self) -> Optional[List[int]]:
        """读取所有电缸故障码"""
        data = self.read_register(RegisterMap.ERROR, 12)
        if data and len(data) >= 12:
            return self._parse_int16_array(data, 6)
        return None
    
    def get_modes(self) -> Optional[List[int]]:
        """读取所有手指运行模式"""
        data = self.read_register(RegisterMap.MODE, 12)
        if data and len(data) >= 12:
            return self._parse_int16_array(data, 6)
        return None
    
    def get_speed_settings(self) -> Optional[List[int]]:
        """读取当前速度设置"""
        data = self.read_register(RegisterMap.SPEED_SET, 12)
        if data and len(data) >= 12:
            return self._parse_int16_array(data, 6)
        return None
    
    def get_force_settings(self) -> Optional[List[int]]:
        """读取当前力控阈值设置"""
        data = self.read_register(RegisterMap.FORCE_SET, 12)
        if data and len(data) >= 12:
            return self._parse_uint16_array(data, 6)
        return None
    
    def get_finger_status(self, finger: Union[int, str]) -> Optional[FingerStatus]:
        """获取单个手指完整状态"""
        idx = self._get_finger_index(finger)
        
        # 批量读取所有状态
        angles = self.get_angles()
        forces = self.get_forces()
        currents = self.get_currents()
        temps = self.get_temperatures()
        statuses = self.get_statuses()
        errors = self.get_errors()
        modes = self.get_modes()
        
        if angles is None:
            return None
        
        status = FingerStatus(
            name=self.FINGER_NAMES[idx],
            index=idx,
            angle=angles[idx],
            angle_deg=angles[idx] / 10.0,
            force=forces[idx] if forces else 0,
            current=currents[idx] if currents else 0,
            temperature=temps[idx] if temps else 0,
            status=statuses[idx] if statuses else 0,
            status_text=self.STATUS_TEXTS.get(statuses[idx], '未知') if statuses else '',
            error=errors[idx] if errors else 0,
            error_text=self._parse_error_text(errors[idx]) if errors else '',
            mode=modes[idx] if modes else 0,
            mode_text=self.MODE_TEXTS.get(modes[idx], '未知') if modes else '',
        )
        
        return status
    
    def get_all_status(self) -> HandStatus:
        """获取灵巧手完整状态"""
        angles = self.get_angles() or [0]*6
        forces = self.get_forces() or [0]*6
        currents = self.get_currents() or [0]*6
        temps = self.get_temperatures() or [0]*6
        statuses = self.get_statuses() or [0]*6
        errors = self.get_errors() or [0]*6
        modes = self.get_modes() or [0]*6
        speed_settings = self.get_speed_settings() or [0]*6
        force_settings = self.get_force_settings() or [0]*6
        
        fingers = []
        for i in range(6):
            fingers.append(FingerStatus(
                name=self.FINGER_NAMES[i],
                index=i,
                angle=angles[i],
                angle_deg=angles[i] / 10.0,
                force=forces[i],
                current=currents[i],
                temperature=temps[i],
                status=statuses[i],
                status_text=self.STATUS_TEXTS.get(statuses[i], '未知'),
                error=errors[i],
                error_text=self._parse_error_text(errors[i]),
                mode=modes[i],
                mode_text=self.MODE_TEXTS.get(modes[i], '未知'),
            ))
        
        return HandStatus(
            hand_id=self.hand_id,
            angles=angles, forces=forces, currents=currents,
            temperatures=temps, statuses=statuses, errors=errors,
            modes=modes, speed_settings=speed_settings, force_settings=force_settings,
            fingers=fingers,
        )
    
    def _parse_error_text(self, error_code: int) -> str:
        """解析故障码为文本"""
        if error_code == 0:
            return '无故障'
        faults = []
        for bit, meaning in enumerate(FaultCode.MEANINGS):
            if error_code & (1 << bit):
                faults.append(meaning)
        return ', '.join(faults) if faults else f'未知({error_code})'
    
    # ==================== 运动控制 ====================
    
    def set_speed(self, speeds: List[int]) -> bool:
        """
        设置所有手指的运动速度
        
        参数:
            speeds: 6个手指的速度值 (0-4000)，-1表示不修改
        """
        if len(speeds) != 6:
            raise ValueError("speeds 必须包含6个值")
        
        # 读取当前设置
        current = self.get_speed_settings()
        if current is None:
            return False
        
        # 合并设置
        for i, s in enumerate(speeds):
            if s != -1:
                current[i] = s
        
        # 构建写入数据
        data_bytes = []
        for s in current:
            data_bytes.extend(self._int16_to_bytes(s))
        
        return self.write_register(RegisterMap.SPEED_SET, data_bytes)
    
    def set_force(self, forces: List[int]) -> bool:
        """
        设置所有手指的力控阈值
        
        参数:
            forces: 6个手指的力控值 (g)，-1表示不修改
        """
        if len(forces) != 6:
            raise ValueError("forces 必须包含6个值")
        
        current = self.get_force_settings()
        if current is None:
            return False
        
        for i, f in enumerate(forces):
            if f != -1:
                current[i] = f
        
        data_bytes = []
        for f in current:
            data_bytes.extend(self._int16_to_bytes(f))
        
        return self.write_register(RegisterMap.FORCE_SET, data_bytes)
    
    def set_mode(self, modes: List[int]) -> bool:
        """
        设置所有手指的运行模式
        
        参数:
            modes: 6个手指的模式 (0:速度力保护, 1:力闭环, 2:阻抗控制)
        """
        if len(modes) != 6:
            raise ValueError("modes 必须包含6个值")
        
        data_bytes = []
        for m in modes:
            data_bytes.extend(self._int16_to_bytes(m))
        
        return self.write_register(RegisterMap.MODE, data_bytes)
    
    def move_all_fingers(self, angles: List[int], 
                         speed: int = 2000, force: int = 600,
                         wait: bool = True, timeout: float = 10.0) -> bool:
        """
        控制所有手指运动
        
        参数:
            angles: 6个手指的目标角度 (单位: 0.1度)，-1表示保持当前位置
            speed: 运动速度 (0-4000)
            force: 力控阈值 (g)
            wait: 是否等待运动完成
            timeout: 等待超时时间
        
        返回:
            是否成功
        """
        if len(angles) != 6:
            raise ValueError("angles 必须包含6个值")
        
        # 验证角度
        for i, ang in enumerate(angles):
            if ang != -1 and not self._validate_angle(i, ang):
                print(f"警告: {self.FINGER_NAMES[i]} 角度 {ang} 超出推荐范围")
        
        # 设置速度和力控
        self.set_speed([speed] * 6)
        time.sleep(0.05)
        self.set_force([force] * 6)
        time.sleep(0.05)
        
        # 读取当前角度设置
        current_settings = self.get_angles()
        if current_settings is None:
            current_settings = [900] * 6
        
        # 合并角度
        target_angles = []
        for i, ang in enumerate(angles):
            if ang == -1:
                target_angles.append(current_settings[i])
            else:
                target_angles.append(ang)
        
        # 构建写入数据
        data_bytes = []
        for ang in target_angles:
            data_bytes.extend(self._int16_to_bytes(ang))
        
        if not self.write_register(RegisterMap.ANGLE_SET, data_bytes):
            return False
        
        if wait:
            return self.wait_for_motion(target_angles, timeout)
        
        return True
    
    def move_single_finger(self, finger: Union[int, str], angle: int,
                           speed: int = 2000, force: int = 600,
                           wait: bool = True, timeout: float = 10.0) -> bool:
        """
        控制单个手指运动 (其他手指保持不动)
        
        参数:
            finger: 手指标识 (索引、英文名或中文名)
            angle: 目标角度 (单位: 0.1度)
            speed: 运动速度
            force: 力控阈值
            wait: 是否等待运动完成
            timeout: 等待超时时间
        
        返回:
            是否成功
        """
        idx = self._get_finger_index(finger)
        
        # 构建角度数组
        angles = [-1] * 6
        angles[idx] = angle
        
        return self.move_all_fingers(angles, speed, force, wait, timeout)
    
    def move_multiple_fingers(self, finger_angles: Dict[Union[int, str], int],
                              speed: int = 2000, force: int = 600,
                              wait: bool = True, timeout: float = 10.0) -> bool:
        """
        控制多个手指同时运动
        
        参数:
            finger_angles: 手指到目标角度的映射
            speed: 运动速度
            force: 力控阈值
            wait: 是否等待运动完成
            timeout: 等待超时时间
        
        示例:
            hand.move_multiple_fingers({'index': 1300, 'middle': 1300})
        """
        angles = [-1] * 6
        for finger, angle in finger_angles.items():
            idx = self._get_finger_index(finger)
            angles[idx] = angle
        
        return self.move_all_fingers(angles, speed, force, wait, timeout)
    
    def wait_for_motion(self, target_angles: List[int], timeout: float = 10.0) -> bool:
        """
        等待所有手指运动完成
        
        参数:
            target_angles: 目标角度列表
            timeout: 超时时间
        
        返回:
            是否成功完成
        """
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            statuses = self.get_statuses()
            angles = self.get_angles()
            
            if statuses is None or angles is None:
                time.sleep(0.2)
                continue
            
            # 检查是否所有手指都停止
            all_stopped = all(s in [2, 3, 5, 6, 7] for s in statuses)
            
            if all_stopped:
                # 检查是否有异常停止
                for i, s in enumerate(statuses):
                    if s in [5, 6, 7]:
                        print(f"警告: {self.FINGER_NAMES[i]} 异常停止 ({self.STATUS_TEXTS.get(s, s)})")
                        return False
                return True
            
            time.sleep(0.1)
        
        print(f"警告: 等待运动完成超时 ({timeout}秒)")
        return False
    
    def stop(self, emergency: bool = False):
        """停止运动"""
        if emergency:
            # 急停
            self.write_register(RegisterMap.STOP, [1, 0])
        else:
            # 暂停
            self.write_register(RegisterMap.PAUSE, [1, 0])
    
    def open_all(self, speed: int = 2000, wait: bool = True) -> bool:
        """张开所有手指"""
        angles = []
        for i in range(6):
            key = self.FINGER_KEYS[i]
            angles.append(self.ANGLE_RANGES[key][1])  # 最大值 = 完全张开
        
        return self.move_all_fingers(angles, speed=speed, wait=wait)
    
    def close_all(self, speed: int = 2000, force: int = 600, wait: bool = True) -> bool:
        """抓握所有手指"""
        angles = []
        for i in range(6):
            key = self.FINGER_KEYS[i]
            angles.append(self.ANGLE_RANGES[key][0])  # 最小值 = 完全闭合
        
        return self.move_all_fingers(angles, speed=speed, force=force, wait=wait)
    
    # ==================== 系统命令 ====================
    
    def clear_error(self) -> bool:
        """清除可清除的故障"""
        return self.write_register(RegisterMap.CLEAR_ERROR, [1, 0])
    
    def save_to_flash(self) -> bool:
        """保存当前参数到Flash"""
        return self.write_register(RegisterMap.SAVE_FLASH, [1, 0])
    
    def reset_to_factory(self) -> bool:
        """恢复出厂设置"""
        return self.write_register(RegisterMap.RESET_PARA, [1, 0])
    
    def calibrate_force_sensor(self, wait: bool = True) -> bool:
        """
        力传感器校准
        
        注意: 校准过程中手指会运动，请确保灵巧手处于空载状态
        """
        if not self.write_register(RegisterMap.FORCE_CLB, [1, 0]):
            return False
        
        if wait:
            print("正在校准力传感器，请等待6秒...")
            time.sleep(6)
            print("校准完成")
        
        return True
    
    # ==================== 动作序列 ====================
    
    def run_action_sequence(self, seq_id: int) -> bool:
        """
        运行动作序列
        
        参数:
            seq_id: 动作序列号 (1-40)
        """
        if not 1 <= seq_id <= 40:
            raise ValueError("动作序列号必须在 1-40 之间")
        
        # 设置序列号
        if not self.write_register(RegisterMap.ACTION_SEQ, self._int16_to_bytes(seq_id)):
            return False
        
        time.sleep(0.05)
        
        # 运行序列
        return self.write_register(RegisterMap.ACTION_RUN, [1, 0])
    
    # ==================== 触觉传感器 ====================
    
    def get_touch_data(self) -> Optional[Dict[str, TouchData]]:
        """
        读取触觉传感器数据
        
        返回:
            包含五指触觉数据的字典
        """
        # 读取70字节触觉数据 (手册 表49)
        data = self.read_register(RegisterMap.TOUCH_BASE, 70)
        
        if not data or len(data) < 50:
            return None
        
        result = {}
        finger_keys = ['little', 'ring', 'middle', 'index', 'thumb']
        finger_names = ['小拇指', '无名指', '中指', '食指', '大拇指']
        
        for i, (key, name) in enumerate(zip(finger_keys, finger_names)):
            offset = i * 10
            
            normal = self._parse_int16(data, offset) / 100.0  # 0.01N -> N
            tangential = self._parse_int16(data, offset+2) / 100.0
            direction = self._parse_int16(data, offset+4)
            prox_low = self._parse_int16(data, offset+6)
            prox_high = self._parse_int16(data, offset+8)
            proximity = (prox_high << 16) | prox_low
            
            result[key] = TouchData(
                normal_force=normal,
                tangential_force=tangential,
                direction=direction,
                proximity=proximity
            )
        
        return result
    
    # ==================== 打印输出 ====================
    
    def print_status(self):
        """打印灵巧手完整状态"""
        status = self.get_all_status()
        
        print("\n" + "="*70)
        print("                    RH56F1 灵巧手状态")
        print("="*70)
        
        print(f"\n设备ID: {status.hand_id}")
        print(f"故障状态: {'⚠️ 有故障' if status.is_any_fault else '✓ 正常'}")
        print(f"运动状态: {'静止' if status.is_all_idle else '运动中'}")
        
        print("\n" + "-"*70)
        print(f"{'手指':<12} {'角度(°)':<10} {'受力(g)':<10} {'电流(mA)':<10} {'温度(℃)':<10} {'状态':<16} {'模式':<12}")
        print("-"*70)
        
        for f in status.fingers:
            print(f"{f.name:<12} {f.angle_deg:<10.1f} {f.force:<10} {f.current:<10} "
                  f"{f.temperature:<10} {f.status_text:<16} {f.mode_text:<12}")
        
        print("-"*70)
        
        if status.is_any_fault:
            print("\n故障详情:")
            for f in status.fingers:
                if f.error != 0:
                    print(f"  {f.name}: {f.error_text}")
        
        print("="*70)


# ==================== 便捷函数 ====================

def create_hand(port: str, hand_id: int = 1) -> RH56F1Hand:
    """创建并连接灵巧手对象"""
    hand = RH56F1Hand(port=port, hand_id=hand_id)
    hand.connect()
    return hand


# ==================== 测试代码 ====================

if __name__ == "__main__":
    # 简单测试
    import sys
    
    port = '/dev/ttyUSB0' if 'darwin' in sys.platform else 'COM3'
    
    hand = RH56F1Hand(port=port)
    
    if hand.connect():
        hand.print_status()
        hand.disconnect()
