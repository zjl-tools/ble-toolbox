"""BlueZ adapter information and read-only HCI version requests for Linux."""

import asyncio
import errno
import re
import socket
import struct
import time
from fcntl import ioctl

from bluetooth_info import AdapterInfo, Detail, company_identifier, core_version, detail_group, hex_bytes, hex_value, yes_no


HCIGETCONNINFO = 0x800448D5  # _IOR('H', 213, int), Linux asm-generic ABI.
HCI_COMMAND_PKT = 0x01
HCI_EVENT_PKT = 0x04
HCI_FILTER = 2
SOL_HCI = 0
LE_LINK = 0x80
REMOTE_VERSION_COMPLETE = 0x0C
COMMAND_COMPLETE = 0x0E
COMMAND_STATUS = 0x0F
LE_META_EVENT = 0x3E
READ_REMOTE_VERSION = 0x041D
READ_LOCAL_VERSION = 0x1001
READ_RSSI = 0x1405
LE_READ_CHANNEL_MAP = 0x2015
LE_READ_REMOTE_FEATURES = 0x2016
LE_READ_PHY = 0x2030
LE_REMOTE_FEATURES_COMPLETE = 0x04
LE_PHY = {1: "LE 1M", 2: "LE 2M", 3: "LE Coded"}


def _adapter_socket(index: int) -> socket.socket:
    radio = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_RAW, socket.BTPROTO_HCI)
    try:
        radio.bind((index,))
    except OSError:
        radio.close()
        raise
    return radio


def _hci_request(radio: socket.socket, opcode: int, parameters: bytes, event: int,
                 handle: int | None = None, subevent: int | None = None) -> bytes:
    event_mask = (1 << event) | (1 << COMMAND_STATUS)
    event_filter = struct.pack("=III", 1 << HCI_EVENT_PKT, event_mask & 0xFFFFFFFF, event_mask >> 32)
    event_filter += struct.pack("<Hxx", opcode)
    radio.setsockopt(SOL_HCI, HCI_FILTER, event_filter)
    radio.send(struct.pack("<BHB", HCI_COMMAND_PKT, opcode, len(parameters)) + parameters)
    deadline = time.monotonic() + 3

    while (remaining := deadline - time.monotonic()) > 0:
        radio.settimeout(remaining)
        packet = radio.recv(260)
        if len(packet) < 3 or packet[0] != HCI_EVENT_PKT or len(packet) != 3 + packet[2]:
            continue
        code, data = packet[1], packet[3:]
        if code == COMMAND_STATUS and len(data) == 4 and data[2:4] == struct.pack("<H", opcode):
            if data[0]:
                raise OSError(f"HCI 命令状态 0x{data[0]:02X}")
            continue
        if code != event:
            continue
        if event == COMMAND_COMPLETE:
            if len(data) >= 4 and data[1:3] == struct.pack("<H", opcode):
                return data[3:]
        else:
            if subevent is not None:
                if not data or data[0] != subevent:
                    continue
                data = data[1:]
            if len(data) >= 3 and struct.unpack_from("<H", data, 1)[0] == handle:
                return data
    raise TimeoutError("等待 HCI 版本响应超时。")


def read_remote_version(device) -> Detail:
    device_path = (device.details or {}).get("path", "")
    match = re.match(r"^/org/bluez/hci(\d+)/", device_path)
    if not match:
        return detail_group("远端控制器与协议", {"读取状态": "找不到该连接对应的本机适配器。"})
    index = int(match[1])
    try:
        with _adapter_socket(index) as radio:
            # hci_conn_info_req has a seven-byte key, one byte of alignment and a 16-byte result.
            address = bytes.fromhex(device.address.replace(":", ""))[::-1]
            request = bytearray(struct.pack("=6sBx16x", address, LE_LINK))
            ioctl(radio.fileno(), HCIGETCONNINFO, request)
            handle = struct.unpack_from("=H", request, 8)[0]
            version_data = _read_connection_value(radio, handle, READ_REMOTE_VERSION, 5, REMOTE_VERSION_COMPLETE)
            rssi = _read_connection_value(radio, handle, READ_RSSI, 1)
            phy = _read_connection_value(radio, handle, LE_READ_PHY, 2)
            channel_map = _read_connection_value(radio, handle, LE_READ_CHANNEL_MAP, 5)
            features = _read_connection_value(radio, handle, LE_READ_REMOTE_FEATURES, 8,
                                              LE_META_EVENT, LE_REMOTE_FEATURES_COMPLETE)
    except (OSError, ValueError) as error:
        return detail_group("远端控制器与协议", {"读取状态": _hci_error(error)})

    fields = {}
    version_label = None
    if version_data:
        version, company, subversion = struct.unpack("<BHH", version_data)
        version_label = core_version(version)
        fields = {
            "蓝牙 Core 对应版本": version_label,
            "链路层版本码（LE LL）": hex_value(version, 2),
            "链路层子版本": hex_value(subversion),
            "芯片厂商（SIG）": company_identifier(company),
        }
    else:
        fields["链路层版本读取状态"] = "控制器未返回远端版本"
    if phy is not None:
        fields["本机发送 PHY（TX）"] = LE_PHY.get(phy[0])
        fields["本机接收 PHY（RX）"] = LE_PHY.get(phy[1])
    if rssi and rssi[0] != 127:
        fields["已连接信号强度"] = f"{struct.unpack('<b', rssi)[0]} dBm"
    if channel_map is not None:
        bits = int.from_bytes(channel_map, "little")
        fields["已启用 LE 数据信道"] = ", ".join(str(channel) for channel in range(37) if bits & (1 << channel))
        fields["信道图原值"] = hex_bytes(channel_map)
    if features is not None:
        fields["LE 特性位图"] = hex_bytes(features)
        fields["连接支持数据长度扩展（DLE）"] = yes_no(bool(features[0] & 0x20))
    fields["连接句柄"] = hex_value(handle)
    fields["数据来源"] = f"BlueZ HCI / hci{index}"
    group = detail_group("远端控制器与协议", fields, expanded=True)
    group.value = version_label
    return group


def _read_connection_value(radio, handle: int, opcode: int, length: int,
                           event: int = COMMAND_COMPLETE, subevent: int | None = None) -> bytes | None:
    try:
        raw = _hci_request(radio, opcode, struct.pack("<H", handle), event, handle, subevent)
    except OSError:
        return None
    if len(raw) == length + 3 and raw[0] == 0 and struct.unpack_from("<H", raw, 1)[0] == handle:
        return raw[3:]
    return None


def _hci_error(error: Exception) -> str:
    if isinstance(error, PermissionError) or getattr(error, "errno", None) in {errno.EACCES, errno.EPERM}:
        return "系统拒绝 HCI 读取。该操作需要 Linux 蓝牙控制器访问权限。"
    if isinstance(error, TimeoutError):
        return "等待 HCI 版本响应超时。"
    return str(error)


def _local_version(index: int) -> tuple[dict[str, str | None], str | None]:
    try:
        with _adapter_socket(index) as radio:
            raw = _hci_request(radio, READ_LOCAL_VERSION, b"", COMMAND_COMPLETE)
        if len(raw) != 9 or raw[0]:
            raise OSError("控制器未返回有效的本机版本。")
        _, hci, revision, lmp, company, subversion = struct.unpack("<BBHBHH", raw)
    except OSError as error:
        return {"读取状态": _hci_error(error)}, None
    return {
        "LMP 版本": core_version(lmp),
        "LMP 子版本": hex_value(subversion),
        "HCI 版本": core_version(hci),
        "HCI 修订号": hex_value(revision),
        "Bluetooth SIG 厂商编号": hex_value(company),
    }, core_version(lmp, include_code=False)


async def _read_bluez_objects():
    from dbus_fast import BusType, Message, MessageType
    from dbus_fast.aio import MessageBus

    bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
    try:
        reply = await bus.call(Message(destination="org.bluez", path="/",
                                       interface="org.freedesktop.DBus.ObjectManager", member="GetManagedObjects"))
        if reply.message_type == MessageType.ERROR:
            message = reply.body[0] if reply.body else reply.error_name
            raise OSError(f"BlueZ 无法查询本机蓝牙适配器。{message}")
        return reply.body[0]
    finally:
        bus.disconnect()
        await bus.wait_for_disconnect()


async def read_linux_connection(device) -> tuple[dict[str, str | None], int | None]:
    path = (device.details or {}).get("path")
    if not path:
        return {}, None
    try:
        objects = await asyncio.wait_for(_read_bluez_objects(), 5)
    except (OSError, asyncio.TimeoutError):
        return {}, None

    properties = {key: value.value for key, value in objects.get(path, {}).get("org.bluez.Device1", {}).items()}
    identity = {
        "系统设备名称": properties.get("Name"),
        "BlueZ 设备别名": properties.get("Alias"),
        "系统记录地址": properties.get("Address"),
        "地址类型": {"public": "公开地址（Public）", "random": "随机地址（Random）"}.get(properties.get("AddressType")),
        "系统配对状态": yes_no(properties.get("Paired"), "已配对", "未配对"),
        "系统绑定状态": yes_no(properties.get("Bonded"), "已绑定", "未绑定"),
        "设备硬件标识（Modalias）": properties.get("Modalias"),
        "系统外观编码": hex_value(properties.get("Appearance")),
        "BlueZ 设备路径": path,
        "BlueZ 适配器路径": properties.get("Adapter"),
    }
    mtu_values = set()
    for object_path, interfaces in objects.items():
        if object_path.startswith(path + "/"):
            mtu = interfaces.get("org.bluez.GattCharacteristic1", {}).get("MTU")
            if mtu is not None and 23 <= mtu.value <= 0xFFFF:
                mtu_values.add(mtu.value)
    if len(mtu_values) == 1:
        return identity, mtu_values.pop()
    if mtu_values:
        identity["BlueZ 各特征记录的 ATT MTU"] = " / ".join(f"{value} 字节" for value in sorted(mtu_values))
    return identity, None


async def read_linux_adapters() -> list[AdapterInfo]:
    objects = await asyncio.wait_for(_read_bluez_objects(), 8)

    async def describe(path: str, interfaces) -> AdapterInfo:
        props = {key: value.value for key, value in interfaces["org.bluez.Adapter1"].items()}
        adv = {key: value.value for key, value in interfaces.get("org.bluez.LEAdvertisingManager1", {}).items()}
        controller, version = {"读取状态": "蓝牙已关闭。"}, None
        hci = path.rsplit("/", 1)[-1]
        if props.get("Powered") and hci.startswith("hci") and hci[3:].isdigit():
            controller, version = await asyncio.to_thread(_local_version, int(hci[3:]))
        cod = props.get("Class")
        details = [
            detail_group("控制器", controller, expanded=True),
            detail_group("蓝牙能力", {
                "设备类别（CoD）": hex_value(cod, 6),
                "蓝牙角色": ", ".join(props.get("Roles", [])) or None,
                "广播实例上限": str(adv["SupportedInstances"]) if "SupportedInstances" in adv else None,
                "广播 PHY": ", ".join(adv.get("SupportedSecondaryChannels", [])) or None,
                "广播功能": ", ".join(adv.get("SupportedFeatures", [])) or None,
                "可配对": yes_no(props.get("Pairable"), "是", "否"),
                "可发现": yes_no(props.get("Discoverable"), "是", "否"),
            }),
            detail_group("设备与驱动", {"内核适配器": hci, "BlueZ 路径": path, "硬件 ID": props.get("Modalias")}),
        ]
        state = "已开启" if props.get("Powered") else "已关闭"
        return AdapterInfo(path, props.get("Alias") or props.get("Name") or hci,
                           props.get("Address"), version, state, None, details)

    return await asyncio.gather(*(describe(path, interfaces) for path, interfaces in sorted(objects.items())
                                  if "org.bluez.Adapter1" in interfaces))
