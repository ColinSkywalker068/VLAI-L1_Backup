# OpenArmX Robot Description

## 版本

**当前版本**: v6.0, 2025-12-14 

## 概述

本包包含 OpenArmX 的机器人描述文件，用于生成 OpenArmX 的 URDF 文件（Universal Robot Description Files）。这些文件定义了 OpenArmX 机器人的物理结构、关节配置、运动学参数以及可视化模型。

## 功能特性

- 完整的 OpenArmX 机器人 URDF 描述
- 支持多种机器人配置
- 包含碰撞检测模型
- 提供可视化网格模型
- 支持 ROS2 控制接口
- 包含运动学和动力学参数

## 包结构

```
openarm_description/
├── config/          # 配置文件
│   ├── arm/         # 机械臂配置
│   ├── body/        # 机器人本体配置
│   └── hand/        # 末端执行器配置
├── launch/          # 启动文件
├── meshes/          # 3D 模型文件
│   ├── arm/         # 机械臂网格模型
│   ├── body/        # 本体网格模型
│   └── ee/          # 末端执行器网格模型
├── rviz/            # RViz 配置文件
└── urdf/            # URDF 描述文件
    ├── arm/         # 机械臂描述
    ├── body/        # 本体描述
    ├── ee/          # 末端执行器描述
    ├── robot/       # 完整机器人描述
    └── ros2_control/ # ROS2 控制配置
```

## 使用方法

### 启动可视化

```bash
ros2 launch openarm_description display_openarm.launch.py arm_type:=v10 bimanual:=true
```


### 在其他包中使用

```xml
<depend>openarm_description</depend>
```

## 支持的配置

- OpenArmX v10 - 7自由度机械臂
- OpenArm Hand - 夹爪末端执行器
- 双臂配置支持

## 开发者信息

**开发公司**: 成都长数机器人有限公司
**公司网址**: [openarmx.com](https://openarmx.com)
**版权所有**: © 2024 成都长数机器人有限公司。保留所有权利。

## 许可证

本软件包中的所有内容，包括但不限于源代码、文档、模型文件和配置文件，均为成都长数机器人有限公司的专有财产。未经明确书面许可，不得复制、分发或修改本软件包的任何部分。

## 技术支持

如有技术问题或需要支持，请联系成都长数机器人有限公司技术支持团队。