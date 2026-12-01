# BLE 工具箱

[English](README.md) · **简体中文** · [日本語](README.ja.md) · [Español](README.es.md)

用于 Windows 和 Linux 的桌面 BLE 调试工具。左侧的「BLE 设备信息」模块包含「本机适配器」与「周边设备」两个标签页。

[查看版本变更](CHANGELOG.md)

## Windows 11 直接运行

在 Windows 11 x64 电脑上下载并双击便携版。单文件已包含 Python、Tk 和 BLE 运行依赖，蓝牙操作使用 Windows 已安装的适配器驱动。[下载 v0.2.0 Windows 11 x64 便携版](https://github.com/zjl-tools/ble-toolbox/releases/download/v0.2.0/BLE-Toolbox-0.2.0-Win11-x64.exe)

## 使用方式

1. 打开「本机适配器」。程序启动时自动读取，插拔适配器或切换 Windows 蓝牙状态后可点击「刷新适配器」。下拉列表可查看系统默认、其他可用和已禁用的适配器。
2. 在「周边设备」中设置 5–30 秒扫描时长。结果按 RSSI 从强到弱排列，支持按名称或地址过滤。选中设备可查看广播名称、发射功率、服务 UUID、厂商和服务数据，以及 Windows 提供的包类型、PHY、可连接标志和原始 AD 字段。
3. 选中目标设备，点击「连接」，再点击「读取设备信息」。展开控制器、传输、GAP、设备硬件或 GATT 分组查看读数。程序依次读取声明可读的特征并尝试读取描述符，保留十六进制原值和单项错误。GATT 读取阶段的时间预算为 45 秒，重新读取可刷新参数。
4. 点击「复制信息」将当前详情复制为文本。右键字段可查看和复制完整值，点击「保存日志」可导出 UTF-8 文本。

### 本机读取范围

| 类别 | Windows 11 |
| --- | --- |
| 适配器 | 名称、蓝牙地址、无线电状态、默认适配器、设备管理器状态 |
| 控制器 | HCI 版本与修订、LMP 版本与子版本、Bluetooth SIG 芯片厂商与编号、固件版本、功能位图 |
| 蓝牙能力 | BR/EDR、LE、Central、Peripheral、2M/Coded PHY、扩展广播、广播硬件卸载、广播容量、Secure Connections |
| 设备和驱动 | 制造商、驱动提供方与版本、日期、INF、服务、实例 ID、接口 ID、硬件 ID、总线和位置 |

信息来自 Windows PnP 和 WinRT。字段可用性取决于适配器、驱动和系统，缺失值显示为「未提供」。禁用适配器的控制器版本和能力为 Windows 保留的记录。周边设备扫描由 Windows 选择活动适配器，主机页的下拉框用于查看对应硬件详情。[Microsoft BluetoothAdapter 文档](https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.bluetoothadapter) · [Microsoft 蓝牙版本说明](https://support.microsoft.com/en-us/windows/hardware/bluetooth/what-bluetooth-version-is-on-a-windows-device)

### 从机读取范围

| 类别 | 展示内容 |
| --- | --- |
| 远端控制器 | 蓝牙 Core 对应版本、LL/LMP 版本码、厂商子版本、Bluetooth SIG 芯片厂商以及系统返回的功能位图 |
| 当前连接 | Windows 上的实际连接间隔、从机延迟、监督超时和双向 PHY，Windows GATT 会话或 BlueZ 上报的 ATT MTU |
| 传输上限 | 单次读响应、写入、通知、指示与 Prepare Write 的有效数据上限，以及各可无响应写入特征的系统上限 |
| GAP 0x1800 | 设备名称、外观、地址解析能力、从机首选连接参数及原值 |
| DIS 0x180A | 设备制造商、型号、序列号、硬件、固件、软件修订、系统 ID、PnP ID |
| GATT 0x1801 及服务清单 | 数据库哈希、服务器与客户端特性、所有服务与特征的 UUID 和句柄、属性、可读值与描述符。电池和发射功率服务存在时会单独解码 |

Windows 读取远端控制器记录和 WinRT 当前会话参数。Linux 通过 BlueZ 读取远端信息，在具备控制器权限时可额外获取活动连接 RSSI、数据通道和 LE 功能位图。[Windows 远端控制器记录](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/bthioctl/ni-bthioctl-ioctl_bth_get_radio_info) · [Windows 连接参数](https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.bluetoothleconnectionparameters) · [Windows PHY](https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.bluetoothledevice.getconnectionphy)

ATT MTU 和有效传输载荷按当前会话显示。典型的 251 字节 ATT MTU 对应 248 字节的单次写入或通知载荷。链路层的 DLE 长度是另一项参数，当前系统接口未上报时界面会标明。厂商协议栈构建号需要设备在厂商数据或特征中公开，软件修订和 PnP 产品版本按各自的含义显示。[Windows GATT MTU 文档](https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.genericattributeprofile.gattsession.maxpdusize) · [Bluetooth SIG ATT 规范](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/Core_v7.0/out/en/host/attributeprotocol-att--specification.html) · [Bluetooth SIG DIS 规范](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/DIS_v1.2/out/en/index-en.html)

## 源码结构

| 模块 | 职责 |
| --- | --- |
| `ble_lmp_tool_gui.py` | Tk 界面、设备详情、日志和后台任务 |
| `bluetooth_info.py` | 平台入口、详情数据结构与蓝牙编号格式化 |
| `windows_bluetooth.py`、`windows_peripheral.py` | Windows 本机适配器、周边设备广播和连接诊断 |
| `linux_bluetooth.py` | BlueZ 本机信息以及远端 HCI 诊断 |
| `ble_peripheral.py`、`gatt_inspection.py` | 周边设备扫描与连接、传输上限和 GATT 解码 |

## 从源码运行

使用 Python 3.10 或更新版本并确保安装了 `tkinter`。在 Windows PowerShell 中运行以下命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe ble_lmp_tool_gui.py
```

Ubuntu 需要 BlueZ 与 Tk。主机信息通过系统 D-Bus 读取，HCI 版本需要系统授予原始控制器访问权限。

```bash
sudo apt install bluez python3-tk python3-venv
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python ble_lmp_tool_gui.py
```

## 重新打包 Windows 版

在 Windows x64 上运行以下 PowerShell 命令。当前发布包使用 Python 3.13 构建。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\build_windows.ps1 -Python .\.venv\Scripts\python.exe
```

构建脚本将 GUI、图标以及 Windows BLE 依赖打包为 `dist/BLE-Toolbox-0.2.0-Win11-x64.exe`。

## 许可证

[MIT](LICENSE)
