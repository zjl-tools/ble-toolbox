# 变更记录

## [v0.2.0] · 2026-12-01

- 本机适配器支持 Windows 多适配器枚举，展示 HCI/LMP 版本、厂商、驱动、无线电状态和 BLE 能力。Linux 支持通过 BlueZ 查看本机适配器。
- 周边设备诊断增加远端控制器版本和厂商、连接 PHY 与参数、ATT MTU 及单次传输上限。Linux 在具备控制器读取权限时额外显示连接 RSSI、数据信道和 LE 功能位图。
- GATT 读取扩展到 GAP、DIS、协议能力、可读特征和描述符，保留十六进制原值与读取错误。Windows 广播详情展示包类型、PHY 与原始 AD 字段。
- 桌面界面改为本机适配器和周边设备两页，支持分组详情、单值或整份报告复制、日志导出，以及查看上次连接的读数。
- 提供 Windows 11 x64 单文件便携版，内置 Python、Tk 和 BLE 依赖，并提供可复用的 PowerShell 构建脚本。

[v0.2.0]: https://github.com/zjl-tools/ble-toolbox/releases/tag/v0.2.0
