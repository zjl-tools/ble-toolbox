"""Read Windows metadata for an existing BLE connection and its advertisements."""

import asyncio
import ctypes
import struct
from ctypes import wintypes
from datetime import datetime

from bluetooth_info import (
    Detail, bluetooth_address, company_identifier, core_version, detail_group, hex_bytes, hex_value, yes_no,
)


# bthioctl.h, BTH_CTL(1) and the byte-packed BTH_RADIO_INFO result.
IOCTL_BTH_GET_RADIO_INFO = 0x00410004
BTH_RADIO_INFO = struct.Struct("<QHHB")
LE_PHY = {1: "LE 1M", 2: "LE 2M", 3: "LE Coded"}
ADVERTISEMENT_TYPES = {
    0: "可连接非定向广播", 1: "可连接定向广播", 2: "可扫描非定向广播",
    3: "不可连接非定向广播", 4: "扫描响应", 5: "扩展广播",
}
AD_TYPES = {
    0x01: "Flags", 0x02: "部分 16 位服务 UUID", 0x03: "完整 16 位服务 UUID",
    0x04: "部分 32 位服务 UUID", 0x05: "完整 32 位服务 UUID",
    0x06: "部分 128 位服务 UUID", 0x07: "完整 128 位服务 UUID",
    0x08: "缩短的本地名称", 0x09: "完整本地名称", 0x0A: "发射功率",
    0x16: "16 位 UUID 服务数据", 0x19: "Appearance", 0x20: "32 位 UUID 服务数据",
    0x21: "128 位 UUID 服务数据", 0xFF: "厂商数据",
}


def _optional(read):
    try:
        return read()
    except (AttributeError, OSError):
        return None


def _address_type(value: int | None) -> str | None:
    return {0: "公开地址（Public）", 1: "随机地址（Random）"}.get(value)


def windows_address_type(raw) -> str | None:
    packet = getattr(raw, "adv", None) or getattr(raw, "scan", None)
    return {0: "public", 1: "random"}.get(_optional(lambda: packet.bluetooth_address_type))


def _connection_phy(info) -> str | None:
    for name, current, legacy in (
        ("LE 1M", "is_uncoded_1m_phy", "is_uncoded1_m_phy"),
        ("LE 2M", "is_uncoded_2m_phy", "is_uncoded2_m_phy"),
        ("LE Coded", "is_coded_phy", None),
    ):
        selected = _optional(lambda: getattr(info, current))
        if selected is None and legacy:
            selected = _optional(lambda: getattr(info, legacy))
        if selected:
            return name
    return None


def _controller_info(addresses: tuple[int, ...]) -> Detail:
    bluetooth = ctypes.WinDLL("bthprops.cpl", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)

    def bind(library, name, result, *args):
        function = getattr(library, name)
        function.restype, function.argtypes = result, args
        return function

    handle, dword = wintypes.HANDLE, wintypes.DWORD
    first = bind(bluetooth, "BluetoothFindFirstRadio", handle, ctypes.POINTER(dword), ctypes.POINTER(handle))
    next_radio = bind(bluetooth, "BluetoothFindNextRadio", wintypes.BOOL, handle, ctypes.POINTER(handle))
    close_search = bind(bluetooth, "BluetoothFindRadioClose", wintypes.BOOL, handle)
    close_radio = bind(kernel, "CloseHandle", wintypes.BOOL, handle)
    query = bind(kernel, "DeviceIoControl", wintypes.BOOL, handle, dword, ctypes.c_void_p, dword,
                 ctypes.c_void_p, dword, ctypes.POINTER(dword), ctypes.c_void_p)

    radio = handle()
    params = dword(ctypes.sizeof(dword))
    search = first(ctypes.byref(params), ctypes.byref(radio))
    errors = []
    if search:
        try:
            while True:
                try:
                    for address in addresses:
                        target = ctypes.c_uint64(address)
                        response = ctypes.create_string_buffer(BTH_RADIO_INFO.size)
                        length = dword()
                        success = query(radio, IOCTL_BTH_GET_RADIO_INFO, ctypes.byref(target), ctypes.sizeof(target),
                                        response, ctypes.sizeof(response), ctypes.byref(length), None)
                        if not success:
                            errors.append(ctypes.get_last_error())
                            continue
                        if length.value == BTH_RADIO_INFO.size:
                            features, company, subversion, version = BTH_RADIO_INFO.unpack(response.raw)
                            # Version codes earlier than 4.0 describe a Classic record or an empty record.
                            if version < 6:
                                continue
                            version_label = core_version(version)
                            return Detail("远端控制器与协议", version_label, [
                                Detail("蓝牙 Core 对应版本", version_label),
                                Detail("LL/LMP 版本码", hex_value(version, 2)),
                                Detail("链路层子版本", hex_value(subversion)),
                                Detail("芯片厂商（SIG）", company_identifier(company)),
                                detail_group("Windows BTHPORT 记录", {
                                    "控制器功能位图（原值）": f"0x{features:016X}",
                                    "读取地址": bluetooth_address(address),
                                    "数据来源": "IOCTL_BTH_GET_RADIO_INFO",
                                }),
                            ], expanded=True)
                finally:
                    close_radio(radio)
                if not next_radio(search, ctypes.byref(radio)):
                    break
        finally:
            close_search(search)
    else:
        errors.append(ctypes.get_last_error())

    message = "系统未提供此 BLE 设备的远端控制器版本"
    if errors:
        message += f"（Win32 {', '.join(map(str, dict.fromkeys(errors)))}）"
    return detail_group("远端控制器与协议", {"读取状态": message}, expanded=True)


async def read_windows_connection(client, scanned_address: str) -> tuple[dict[str, str | None], dict[str, str | None], Detail]:
    # The pinned Bleak WinRT backend already holds the device for the open GATT session.
    requester = getattr(getattr(client, "_backend", None), "_requester", None)
    addresses = []
    try:
        scanned = int(scanned_address.replace(":", ""), 16)
        if bluetooth_address(scanned):
            addresses.append(scanned)
    except ValueError:
        pass
    identity = {}
    link = {}
    if requester is not None:
        actual = _optional(lambda: requester.bluetooth_address)
        if bluetooth_address(actual):
            addresses.insert(0, actual)
        kind = _optional(lambda: requester.bluetooth_address_type)
        pairing = _optional(lambda: requester.device_information.pairing)
        appearance = _optional(lambda: requester.appearance)
        identity = {
            "系统设备名称": _optional(lambda: requester.name) or None,
            "系统记录地址": bluetooth_address(actual),
            "地址类型": _address_type(kind),
            "地址分配前缀（公开地址）": (bluetooth_address(actual) or scanned_address)[:8] if kind == 0 else None,
            "系统配对状态": yes_no(_optional(lambda: pairing.is_paired), "已配对", "未配对"),
            "系统外观编码": hex_value(_optional(lambda: appearance.raw_value)),
            "设备 ID（Windows）": _optional(lambda: requester.device_id),
        }
        if _optional(lambda: requester.connection_status) == 1:
            parameters = _optional(lambda: requester.get_connection_parameters())
            interval = _optional(lambda: parameters.connection_interval)
            latency = _optional(lambda: parameters.connection_latency)
            timeout = _optional(lambda: parameters.link_timeout)
            if interval:
                link.update({
                    "实际连接间隔": f"{interval * 1.25:g} ms（{interval} × 1.25 ms）",
                    "实际从机延迟": f"{latency} 个连接事件" if latency is not None else None,
                    "实际链路监督超时": f"{timeout * 10} ms（{timeout} × 10 ms）" if timeout else None,
                })
            phy = _optional(lambda: requester.get_connection_phy())
            link["本机发送 PHY（TX）"] = _connection_phy(_optional(lambda: phy.transmit_info))
            link["本机接收 PHY（RX）"] = _connection_phy(_optional(lambda: phy.receive_info))

    try:
        if not addresses:
            raise ValueError("连接没有可查询的蓝牙地址")
        controller = await asyncio.wait_for(asyncio.to_thread(_controller_info, tuple(dict.fromkeys(addresses))), 5)
    except (OSError, ValueError, asyncio.TimeoutError) as error:
        controller = detail_group("远端控制器与协议", {"读取状态": str(error) or "Windows 查询超时"}, expanded=True)
    return identity, link, controller


def windows_advertisements(raw) -> list[Detail]:
    if raw is None:
        return []
    details = []
    for label, packet in (("广播包", getattr(raw, "adv", None)), ("扫描响应", getattr(raw, "scan", None))):
        if packet is None:
            continue
        received = _optional(lambda: packet.timestamp)
        kind = _optional(lambda: packet.advertisement_type)
        fields = {
            "接收时间": received.astimezone().isoformat(sep=" ", timespec="milliseconds")
            if isinstance(received, datetime) else None,
            "包类型": ADVERTISEMENT_TYPES.get(kind),
            "地址类型": _address_type(_optional(lambda: packet.bluetooth_address_type)),
            "可连接": yes_no(_optional(lambda: packet.is_connectable), "是", "否"),
            "可扫描": yes_no(_optional(lambda: packet.is_scannable), "是", "否"),
            "定向": yes_no(_optional(lambda: packet.is_directed), "是", "否"),
            "匿名": yes_no(_optional(lambda: packet.is_anonymous), "是", "否"),
            "主广播 PHY": LE_PHY.get(_optional(lambda: packet.primary_phy)),
            "辅助广播 PHY": LE_PHY.get(_optional(lambda: packet.secondary_phy)),
        }
        sections = _optional(lambda: [(int(section.data_type), bytes(section.data))
                                     for section in packet.advertisement.data_sections])
        group = detail_group(label, {name: value for name, value in fields.items() if value is not None})
        if sections:
            group.value = f"{sum(len(data) + 2 for _, data in sections)} 字节 AD 数据"
            count_by_type = {}
            for code, data in sections:
                count_by_type[code] = count_by_type.get(code, 0) + 1
                suffix = f" #{count_by_type[code]}" if count_by_type[code] > 1 else ""
                name = AD_TYPES.get(code, "AD 数据")
                group.children.append(Detail(f"0x{code:02X} · {name}{suffix}", f"{len(data)} 字节 · {hex_bytes(data)}"))
        details.append(group)
    return details
