# 云迹底盘连接基线（2026-07-16）

## 当前电脑网络口状态

- 正在承载外网的是 `WLAN`
  - 适配器描述：`MediaTek Wi-Fi 6E MT7922 (RZ616) 160MHz Wireless LAN Card`
  - IPv4：`10.209.78.238`
  - 默认网关：`10.209.64.1`
  - 接口索引：`15`
  - 路由度量：`35`

- 当前空闲、可用于底盘直连的是 `以太网`
  - 适配器描述：`Realtek PCIe GbE Family Controller`
  - 当前状态：`Media disconnected`
  - 接口索引：`10`

- 其他已存在虚拟网卡
  - `VMware Network Adapter VMnet1`：`192.168.18.1`
  - `VMware Network Adapter VMnet8`：`192.168.84.1`
  - `本地连接* 1` / `本地连接* 2`：Wi‑Fi Direct 虚拟口，当前断开

## 当前串口占用

- `COM11`：Bluetooth modem
- `COM12`：Bluetooth modem

如果插入 USB 后出现新的 `COM` 口，它大概率就是新设备带来的串口。

## 底盘文档里的关键信息

来源：`D:\Documents\xwechat_files\wxid_ynq7wwy12dcc22_01a0\msg\file\2026-07\yunji_water_development_guide.md`

- 底盘默认地址：`192.168.10.10`
- 底盘无线网卡名：`wlan0`
- 推荐开发机与底盘使用同一子网直连：
  - IP：`192.168.10.111`
  - Mask：`255.255.255.0`
  - Gateway：留空
  - DNS：留空

## 连接原则

- 不要改 `WLAN`，它是当前唯一在承载外网的接口。
- 给底盘用单独的有线口或新出现的 USB 网卡。
- 如果新口拿到了 DHCP 网关或 DNS，需要去掉，避免抢默认路由导致断网。
- 后续如果插上 USB 后网络断了，优先检查是不是新网卡被系统拿来当默认出口。
