# BLE Toolbox

**English** · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [Español](README.es.md)

A desktop Bluetooth Low Energy (BLE) diagnostics tool for Windows and Linux. The **BLE Device Information** section (`BLE 设备信息`) has tabs for **Local Adapter** (`本机适配器`) and **Nearby Devices** (`周边设备`).

[Changelog (Simplified Chinese)](CHANGELOG.md)

## Run on Windows 11

Download the portable executable and double-click it on Windows 11 x64. The single file bundles Python, Tk, and the BLE dependencies. Bluetooth operations use the drivers installed in Windows. [Download the v0.2.0 Windows 11 x64 portable build](https://github.com/zjl-tools/ble-toolbox/releases/download/v0.2.0/BLE-Toolbox-0.2.0-Win11-x64.exe)

## Usage

1. Open **Local Adapter** (`本机适配器`). The app reads adapter information at startup. Click **Refresh Adapters** (`刷新适配器`) after connecting or removing an adapter or changing the Windows Bluetooth state. The dropdown lists the system default, other available adapters, and disabled adapters.
2. On **Nearby Devices** (`周边设备`), set a scan duration of 5–30 seconds. The list is sorted from strongest to weakest RSSI and can be filtered by name or address. Select a device to see its advertised name, transmit power, service UUIDs, manufacturer data, and service data. On Windows, the app also shows the packet type, PHY, connectability flag, and raw advertising data (AD) fields.
3. Select the device, click **Connect** (`连接`), then click **Read Device Information** (`读取设备信息`). Expand the controller, transfer, GAP, hardware, or GATT groups to see the results. The app reads characteristics that advertise read support and attempts to read descriptors, retaining raw hex values and individual errors. The GATT read phase has a 45-second budget. Read again to refresh the values.
4. Click **Copy Information** (`复制信息`) to copy the current details as text. Right-click a field to view or copy its full value. Click **Save Log** (`保存日志`) to export the log as UTF-8 text.

### Local adapter information

| Category | Windows 11 |
| --- | --- |
| Adapter | Name, Bluetooth address, radio state, system default, and Device Manager status |
| Controller | HCI version and revision, LMP version and subversion, Bluetooth SIG chipset manufacturer and identifier, firmware version, and feature masks |
| Bluetooth capabilities | BR/EDR, LE, Central and Peripheral roles, 2M and Coded PHY, extended advertising, advertising offload, advertising capacity, and Secure Connections |
| Device and driver | Manufacturer, driver provider, version, date, INF, service, instance ID, interface ID, hardware IDs, bus, and location |

Windows PnP and WinRT provide these fields. Availability depends on the adapter, driver, and OS. The app labels missing fields as `未提供` (unavailable). Windows retains controller versions and capabilities for disabled adapters. Windows selects the active adapter for nearby-device scans. Use the Local Adapter dropdown to inspect a particular adapter. [Microsoft BluetoothAdapter documentation](https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.bluetoothadapter) · [Microsoft Bluetooth version guide](https://support.microsoft.com/en-us/windows/hardware/bluetooth/what-bluetooth-version-is-on-a-windows-device)

### Peripheral information

| Category | Reported information |
| --- | --- |
| Remote controller | Bluetooth Core version, LL/LMP version code, vendor subversion, Bluetooth SIG chipset manufacturer, and feature masks from the OS |
| Active connection | Actual connection interval, peripheral latency, supervision timeout, and transmit and receive PHY on Windows. ATT MTU reported by the Windows GATT session or BlueZ |
| Transfer limits | Payload limits for a single read response, write, notification, indication, or Prepare Write request, plus the system-reported write-without-response limit for each supporting characteristic |
| GAP 0x1800 | Device name, appearance, address resolution capability, preferred peripheral connection parameters, and raw values |
| DIS 0x180A | Device manufacturer, model, serial number, hardware, firmware and software revisions, System ID, and PnP ID |
| GATT 0x1801 and service inventory | Database hash, server and client features, service and characteristic UUIDs and handles, properties, readable values, and descriptors. The app also decodes the Battery and Tx Power services when present |

Windows reads remote controller records and active WinRT session parameters. Linux uses BlueZ and can also read active-link RSSI, data channels, and LE feature masks when it has permission to access the controller. [Windows remote controller records](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/bthioctl/ni-bthioctl-ioctl_bth_get_radio_info) · [Windows connection parameters](https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.bluetoothleconnectionparameters) · [Windows PHY](https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.bluetoothledevice.getconnectionphy)

The app shows the ATT MTU and effective payload sizes for the current session. An ATT MTU of 251 bytes allows 248 bytes of payload in a single write or notification. The app flags missing Link Layer Data Length Extension (DLE) values. A vendor stack build number requires the device to expose it in manufacturer data or a characteristic. Software revision and PnP product version retain their standard meanings. [Windows GATT MTU documentation](https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.genericattributeprofile.gattsession.maxpdusize) · [Bluetooth SIG ATT specification](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/Core_v7.0/out/en/host/attributeprotocol-att--specification.html) · [Bluetooth SIG DIS specification](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/DIS_v1.2/out/en/index-en.html)

## Source layout

| Module | Responsibility |
| --- | --- |
| `ble_lmp_tool_gui.py` | Tk interface, device details, logging, and background tasks |
| `bluetooth_info.py` | Platform entry points, detail data structures, and Bluetooth identifier formatting |
| `windows_bluetooth.py`, `windows_peripheral.py` | Windows local adapters, peripheral advertising, and connection diagnostics |
| `linux_bluetooth.py` | BlueZ local adapter information and remote HCI diagnostics |
| `ble_peripheral.py`, `gatt_inspection.py` | Peripheral discovery and connection, transfer limits, and GATT decoding |

## Run from source

Use Python 3.10 or later with `tkinter` installed. On Windows, run the following commands in PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe ble_lmp_tool_gui.py
```

On Ubuntu, install BlueZ and Tk. The app queries local adapter information over the system D-Bus. Reading HCI versions requires permission to access the raw controller.

```bash
sudo apt install bluez python3-tk python3-venv
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python ble_lmp_tool_gui.py
```

## Build the Windows portable executable

Run the following commands in PowerShell on Windows x64. The current release was built with Python 3.13.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\build_windows.ps1 -Python .\.venv\Scripts\python.exe
```

The build script packages the GUI, icon, and Windows BLE dependencies into `dist/BLE-Toolbox-0.2.0-Win11-x64.exe`.

## License

[MIT](LICENSE)
