#!/bin/bash

# 简化版 - 直接启用所有接口上的电机

CAN_INTERFACES=("can0" "can1" "can3" "can4")

for can_if in "${CAN_INTERFACES[@]}"; do
    # 检查接口是否存在且已启用
    if ip link show "$can_if" &> /dev/null && ip link show "$can_if" | grep -q "state UP"; then
        echo "正在启用 $can_if 上的电机..."
        for id in {1..8}; do
            cansend $can_if $(printf "%03d" $id)#FFFFFFFFFFFFFFFC 2>/dev/null && \
            echo "  Motor $(printf "%03d" $id) enabled"
            sleep 0.05
        done
    else
        echo "跳过 $can_if (不可用或未启用)"
    fi
done

echo "完成！"
