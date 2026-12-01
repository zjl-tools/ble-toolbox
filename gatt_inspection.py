"""Decode standard BLE metadata and retain raw values from the GATT server."""

import asyncio
import struct
from dataclasses import dataclass

from bleak.exc import BleakError
from bleak.uuids import normalize_uuid_16, uuidstr_to_str

from bluetooth_info import Detail, company_identifier, detail_group, hex_bytes, hex_value, yes_no


GAP = normalize_uuid_16(0x1800)
GATT = normalize_uuid_16(0x1801)
DIS = normalize_uuid_16(0x180A)
TX_POWER = normalize_uuid_16(0x1804)
BATTERY = normalize_uuid_16(0x180F)
METADATA_SERVICES = {GAP, GATT, DIS, TX_POWER, BATTERY}
DIS_STRINGS = {
    0x2A29: "制造商", 0x2A24: "型号", 0x2A25: "序列号",
    0x2A27: "硬件修订", 0x2A26: "固件修订", 0x2A28: "软件修订（设备上报）",
}
APPEARANCE_CATEGORIES = {
    0: "未知", 1: "电话", 2: "计算机", 3: "手表", 4: "时钟", 5: "显示器", 6: "遥控器",
    7: "眼镜", 8: "标签", 9: "钥匙圈", 10: "媒体播放器", 11: "条码扫描器",
    12: "温度计", 13: "心率传感器", 14: "血压计", 15: "人机接口设备",
    16: "血糖仪", 17: "跑步或步行传感器", 18: "骑行设备",
}


@dataclass
class ReadValue:
    data: bytes | None = None
    error: str | None = None

    def text(self) -> str | None:
        if self.data is None:
            return self.error
        return self.data.decode("utf-8", errors="replace").strip("\0 \r\n\t") or "空值"

    def raw(self) -> str | None:
        if self.data is None:
            return self.error
        return f"{len(self.data)} 字节 · {hex_bytes(self.data)}"


def appearance_text(code: int) -> str:
    category, subcategory = code >> 6, code & 0x3F
    name = APPEARANCE_CATEGORIES.get(category, "外观编码")
    return f"{name} · 0x{code:04X}（类别 {category} / 子类 {subcategory}）"


async def _read_value(reader, item, deadline: float) -> ReadValue:
    remaining = deadline - asyncio.get_running_loop().time()
    if remaining <= 0:
        return ReadValue(error="已达本轮读取时限")
    try:
        data = await asyncio.wait_for(reader(item), min(4, remaining))
        return ReadValue(bytes(data))
    except (TimeoutError, asyncio.TimeoutError):
        return ReadValue(error="读取超时")
    except (BleakError, OSError) as error:
        return ReadValue(error=f"读取失败 · {error}")


async def inspect_gatt(client, services, write_limits: dict[int, int]) -> list[Detail]:
    ordered = sorted(services, key=lambda service: service.uuid.lower() not in METADATA_SERVICES)
    deadline = asyncio.get_running_loop().time() + 45
    values = {}
    descriptors = {}
    for service in ordered:
        for characteristic in service.characteristics:
            if "read" in characteristic.properties:
                values[characteristic.handle] = await _read_value(client.read_gatt_char, characteristic, deadline)
    for service in ordered:
        for characteristic in service.characteristics:
            for descriptor in characteristic.descriptors:
                descriptors[descriptor.handle] = await _read_value(client.read_gatt_descriptor, descriptor, deadline)

    standard = []
    for uuid, decode in ((GAP, _gap), (DIS, _device_information), (GATT, _gatt_features), (BATTERY, _battery),
                         (TX_POWER, _tx_power)):
        for service in services:
            if service.uuid.lower() == uuid:
                standard.append(decode(service, values))
    if not any(service.uuid.lower() == DIS for service in services):
        unavailable = detail_group("设备硬件与固件", {
            "设备信息服务": "设备未公开此服务",
            "厂商协议栈构建版本": "标准服务未提供",
        })
        unavailable.value = "DIS 0x180A 未公开"
        standard.insert(1, unavailable)

    inventory = [_service_detail(service, values, descriptors, write_limits) for service in services]
    summary = (
        f"{len(services)} 个服务 · {sum(len(service.characteristics) for service in services)} 个特征"
        f" · {len(descriptors)} 个描述符"
    )
    return [*standard, Detail("GATT 结构与原始值", summary, inventory)]


def _standard_value(service, values, number: int) -> ReadValue:
    uuid = normalize_uuid_16(number)
    characteristic = next((char for char in service.characteristics if char.uuid.lower() == uuid), None)
    if characteristic is None:
        return ReadValue()
    return values.get(characteristic.handle, ReadValue(error="特征未声明读取属性"))


def _uint(value: ReadValue, length: int, decode) -> str | None:
    if value.data is None:
        return value.error
    if len(value.data) != length:
        return f"长度异常 · {value.raw()}"
    return decode(int.from_bytes(value.data, "little"))


def _gap(service, values) -> Detail:
    def get(number):
        return _standard_value(service, values, number)

    fields = {
        "GATT 设备名称": get(0x2A00).text(),
        "外观（Appearance）": _uint(get(0x2A01), 2, appearance_text),
        "Central 地址解析": _uint(get(0x2AA6), 1, lambda n: yes_no(bool(n)) if n < 2 else hex_value(n, 2)),
        "仅用可解析私有地址": _uint(get(0x2AC9), 1,
                                lambda n: "仅使用 RPA" if n == 0 else hex_value(n, 2)),
    }
    preferred = get(0x2A04)
    if preferred.data is not None and len(preferred.data) == 8:
        minimum, maximum, latency, timeout = struct.unpack("<HHHH", preferred.data)
        fields.update({
            "首选最短连接间隔": _preferred(minimum, 1.25, "ms"),
            "首选最长连接间隔": _preferred(maximum, 1.25, "ms"),
            "首选从机延迟": _preferred(latency, 1, "个连接事件"),
            "首选监督超时": _preferred(timeout, 10, "ms"),
            "首选连接参数原始值": preferred.raw(),
        })
    else:
        fields["首选连接参数"] = preferred.raw()
    group = detail_group("GAP 与从机首选参数", fields)
    group.value = "通用访问服务 0x1800"
    return group


def _preferred(value: int, scale: float, unit: str) -> str:
    if value == 0xFFFF:
        return "未指定（0xFFFF）"
    return f"{value * scale:g} {unit}（0x{value:04X}）"


def _device_information(service, values) -> Detail:
    def get(number):
        return _standard_value(service, values, number)

    fields = {label: get(number).text() for number, label in DIS_STRINGS.items()}
    fields["IEEE 监管认证数据"] = get(0x2A2A).raw()
    system_id = get(0x2A23)
    fields["系统 ID"] = system_id.raw()
    if system_id.data is not None and len(system_id.data) == 8:
        fields["系统 ID 组织编号（OUI）"] = f"0x{int.from_bytes(system_id.data[5:8], 'little'):06X}"
        fields["系统 ID 厂商自定义编号"] = f"0x{int.from_bytes(system_id.data[:5], 'little'):010X}"

    pnp = get(0x2A50)
    fields["PnP ID 原始值"] = pnp.raw()
    if pnp.data is not None and len(pnp.data) == 7:
        source, vendor, product, version = struct.unpack("<BHHH", pnp.data)
        fields["PnP 厂商编号来源"] = {1: "Bluetooth SIG", 2: "USB-IF"}.get(source, hex_value(source, 2))
        fields["PnP 厂商编号"] = company_identifier(vendor) if source == 1 else hex_value(vendor)
        fields["PnP 产品编号"] = hex_value(product)
        fields["PnP 产品版本"] = hex_value(version)
    elif pnp.data is not None:
        fields["PnP ID 原始值"] = f"长度异常 · {pnp.raw()}"
    group = detail_group("设备硬件与固件", fields)
    group.value = "设备信息服务 0x180A"
    return group


def _gatt_features(service, values) -> Detail:
    client_flags = _standard_value(service, values, 0x2B29)
    server_flags = _standard_value(service, values, 0x2B3A)
    database_hash = _standard_value(service, values, 0x2B2A)
    fields = {
        "服务器特性原始值": server_flags.raw(),
        "GATT 数据库哈希": database_hash.raw(),
        "客户端特性原始值（此客户端）": client_flags.raw(),
    }
    if server_flags.data:
        fields["服务器支持 EATT"] = yes_no(bool(server_flags.data[0] & 0x01))
    if client_flags.data:
        fields["客户端 Robust Caching"] = yes_no(bool(client_flags.data[0] & 0x01))
        fields["客户端 EATT"] = yes_no(bool(client_flags.data[0] & 0x02))
        fields["客户端多值通知"] = yes_no(bool(client_flags.data[0] & 0x04))
    group = detail_group("GATT 数据库与协议能力", fields)
    group.value = "通用属性服务 0x1801"
    return group


def _battery(service, values) -> Detail:
    value = _standard_value(service, values, 0x2A19)
    return detail_group("电池服务（0x180F）", {
        "电池电量": _uint(value, 1, lambda n: f"{n}%" if n <= 100 else hex_value(n, 2)),
    })


def _tx_power(service, values) -> Detail:
    value = _standard_value(service, values, 0x2A07)
    return detail_group("发射功率服务（0x1804）", {
        "GATT 发射功率": _uint(value, 1, lambda n: f"{n if n < 128 else n - 256} dBm"),
    })


def _service_detail(service, values, descriptors, write_limits) -> Detail:
    children = []
    for char in service.characteristics:
        raw = values.get(char.handle)
        properties = ", ".join(char.properties) or "无属性"
        fields = [Detail("UUID", char.uuid), Detail("特征属性", properties)]
        if char.handle in write_limits:
            fields.append(Detail("单次无响应写入上限（系统）", f"{write_limits[char.handle]} 字节"))
        if raw is not None:
            fields.append(Detail("读取原始值", raw.raw()))
            if raw.data:
                text = raw.data.decode("utf-8", errors="replace").rstrip("\0")
                if text and "\ufffd" not in text and text.isprintable():
                    fields.append(Detail("可打印 UTF-8", text))
        for descriptor in char.descriptors:
            name = uuidstr_to_str(descriptor.uuid)
            value = descriptors[descriptor.handle]
            desc_fields = [Detail("UUID", descriptor.uuid), Detail("读取原始值", value.raw())]
            if value.data is not None:
                desc_fields.extend(_decode_descriptor(descriptor.uuid, value))
            fields.append(Detail(f"{name} · 0x{descriptor.handle:04X}", value.raw(), desc_fields))
        summary = f"{char.uuid}  |  {properties}"
        if raw is not None and raw.data is not None:
            summary += f"  |  {len(raw.data)} 字节"
        elif raw is not None and raw.error:
            summary += "  |  未取得读数"
        children.append(Detail(f"{char.description} · 0x{char.handle:04X}", summary, fields))
    return Detail(f"{service.description} · 0x{service.handle:04X}", service.uuid, children or None)


def _decode_descriptor(uuid: str, value: ReadValue) -> list[Detail]:
    data = value.data
    if uuid == normalize_uuid_16(0x2901):
        return [Detail("用户描述", value.text())]
    if uuid == normalize_uuid_16(0x2902) and len(data) == 2:
        bits = int.from_bytes(data, "little")
        return [Detail("本客户端通知", yes_no(bool(bits & 1), "已启用", "未启用")),
                Detail("本客户端指示", yes_no(bool(bits & 2), "已启用", "未启用"))]
    if uuid == normalize_uuid_16(0x2900) and len(data) == 2:
        bits = int.from_bytes(data, "little")
        return [Detail("可靠写入", yes_no(bool(bits & 1))), Detail("辅助描述符可写", yes_no(bool(bits & 2)))]
    if uuid == normalize_uuid_16(0x2904) and len(data) == 7:
        fmt, exponent, unit, namespace, description = struct.unpack("<BbHBH", data)
        return [Detail("格式", hex_value(fmt, 2)), Detail("十进制指数", str(exponent)), Detail("单位", hex_value(unit)),
                Detail("命名空间", hex_value(namespace, 2)), Detail("描述引用", hex_value(description))]
    return []
