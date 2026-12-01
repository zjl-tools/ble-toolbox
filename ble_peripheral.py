"""Scan and read BLE peripherals using the platform backend selected by Bleak."""

import asyncio
import sys
from dataclasses import dataclass, field
from datetime import datetime

from bleak import BleakClient, BleakScanner
from bleak.backends.device import BLEDevice
from bleak.backends.scanner import AdvertisementData
from bleak.exc import BleakError
from bleak.uuids import uuidstr_to_str

from bluetooth_info import Detail, company_identifier, detail_group, hex_bytes
from gatt_inspection import inspect_gatt


@dataclass
class Peripheral:
    device: BLEDevice
    advertisement: AdvertisementData
    advertisement_packets: list[Detail] = field(default_factory=list)

    @property
    def name(self) -> str:
        return self.advertisement.local_name or self.device.name or "未命名设备"

    @property
    def address(self) -> str:
        return self.device.address

    @property
    def rssi(self) -> int:
        return self.advertisement.rssi

    def advertisement_details(self) -> Detail:
        adv = self.advertisement
        fields = {
            "广播名称": adv.local_name,
            "观测地址": self.address,
            "接收信号强度": f"{adv.rssi} dBm",
            "广播发射功率": f"{adv.tx_power} dBm" if adv.tx_power is not None else None,
        }
        for index, uuid in enumerate(adv.service_uuids, 1):
            name = uuidstr_to_str(uuid)
            fields[f"广播服务 {index}"] = f"{uuid} · {name}" if name != "Unknown" else uuid
        for company, value in sorted(adv.manufacturer_data.items()):
            fields[f"厂商数据 0x{company:04X}"] = f"{company_identifier(company)} · {len(value)} 字节 · {hex_bytes(value)}"
        for uuid, value in sorted(adv.service_data.items()):
            fields[f"服务数据 {uuid}"] = f"{len(value)} 字节 · {hex_bytes(value)}"

        group = detail_group("广播数据", fields, expanded=True)
        group.children.extend(self.advertisement_packets)
        return group


async def scan_peripherals(seconds: int) -> list[Peripheral]:
    devices = await asyncio.wait_for(BleakScanner.discover(timeout=seconds, return_adv=True), seconds + 12)
    peers = [Peripheral(device, advertisement, _advertisement_packets(device)) for device, advertisement in devices.values()]
    return sorted(peers, key=lambda peer: (-peer.rssi, peer.address))


def _advertisement_packets(device: BLEDevice) -> list[Detail]:
    if sys.platform == "win32":
        from windows_peripheral import windows_advertisements

        return windows_advertisements(device.details)
    if sys.platform.startswith("linux"):
        properties = (device.details or {}).get("props", {})
        sections = [
            Detail(f"AD 类型 0x{key:02X}（BlueZ）", hex_bytes(bytes(value)))
            for key, value in (properties.get("AdvertisingData") or {}).items()
        ]
        if properties.get("AddressType"):
            sections.insert(0, Detail("地址类型（BlueZ）", properties["AddressType"]))
        return sections
    return []


class PeripheralSession:
    """Own the single BLE connection on the asyncio worker thread."""

    def __init__(self):
        self.client: BleakClient | None = None
        self.peer: Peripheral | None = None

    async def connect(self, peer: Peripheral, on_disconnected):
        def disconnected(client):
            if self.client is client:
                self.client = self.peer = None
            on_disconnected()

        winrt = {"use_cached_services": False}
        if sys.platform == "win32":
            from windows_peripheral import windows_address_type

            address_type = windows_address_type(peer.device.details)
            if address_type:
                winrt["address_type"] = address_type
        client = BleakClient(peer.device, disconnected_callback=disconnected, timeout=20, winrt=winrt)
        try:
            await asyncio.wait_for(client.connect(), 32)
            if not client.is_connected:
                raise BleakError("设备未保持连接。")
        except (Exception, asyncio.CancelledError):
            try:
                await asyncio.wait_for(client.disconnect(), 5)
            except (BleakError, OSError, asyncio.TimeoutError):
                pass
            raise
        self.client, self.peer = client, peer

    async def read(self) -> list[Detail]:
        if not self.client or not self.peer or not self.client.is_connected:
            raise BleakError("设备连接已断开。")
        return await _read_peripheral(self.client, self.peer)

    async def disconnect(self):
        client = self.client
        if client:
            await asyncio.wait_for(client.disconnect(), 8)
            self.client = self.peer = None


async def _read_peripheral(client: BleakClient, peer: Peripheral) -> list[Detail]:
    services = list(client.services)
    identity = {"广播名称": peer.name, "扫描地址": peer.address}
    link = {}
    source = None
    mtu = None
    if sys.platform == "win32":
        from windows_peripheral import read_windows_connection

        native_identity, link, controller = await read_windows_connection(client, peer.address)
        identity.update(native_identity)
        try:
            mtu = client.mtu_size
        except (BleakError, OSError, AttributeError, AssertionError):
            pass
        source = "Windows GattSession.MaxPduSize"
    elif sys.platform.startswith("linux"):
        from linux_bluetooth import read_linux_connection, read_remote_version

        controller, (native_identity, mtu) = await asyncio.gather(
            asyncio.to_thread(read_remote_version, peer.device), read_linux_connection(peer.device)
        )
        identity.update(native_identity)
        source = "BlueZ GattCharacteristic1.MTU"
    else:
        controller = detail_group("远端控制器与协议", {"读取状态": "该平台未提供远端控制器版本"})

    if not isinstance(mtu, int) or not 23 <= mtu <= 0xFFFF:
        mtu = None
    write_limits = _write_limits(services, mtu)
    transport = _transport_detail(mtu, source, link, write_limits)
    gatt = await inspect_gatt(client, services, write_limits)
    return [controller, transport, detail_group("设备身份与系统记录", identity), *gatt]


def _write_limits(services, mtu: int | None) -> dict[int, int]:
    result = {}
    for service in services:
        for char in service.characteristics:
            if "write-without-response" not in char.properties:
                continue
            if sys.platform.startswith("linux"):
                # Bleak falls back to 20 bytes on BlueZ without a readable MTU.
                if mtu is not None:
                    result[char.handle] = min(mtu - 3, 512)
                continue
            try:
                maximum = char.max_write_without_response_size
            except (AttributeError, BleakError, OSError, AssertionError):
                continue
            if maximum > 0:
                result[char.handle] = min(maximum, 512)
    return result


def _transport_detail(mtu, source, link, write_limits) -> Detail:
    fields = {}
    if mtu is not None:
        fields = {
            "当前 ATT MTU": f"{mtu} 字节",
            "单次读响应载荷": f"{min(mtu - 1, 512)} 字节",
            "单次写／通知／指示载荷": f"{min(mtu - 3, 512)} 字节",
            "Prepare Write 分片载荷": f"{min(mtu - 5, 512)} 字节",
        }
    else:
        fields["当前 ATT MTU"] = "系统未上报"
    if write_limits:
        fields["无响应写入上限"] = " / ".join(
            f"{value} 字节" for value in sorted(set(write_limits.values()))
        )
    fields["GATT 属性值上限"] = "512 字节（规范上限，实际按特征）"
    fields.update(link)
    fields["ATT MTU 来源"] = source if mtu is not None else None
    fields["链路层数据长度（DLE）"] = "当前系统接口未提供本连接的 LL Data PDU 长度"
    fields["采样时间"] = datetime.now().astimezone().isoformat(sep=" ", timespec="seconds")
    group = detail_group("当前连接与传输上限", fields)
    if mtu is not None:
        group.value = f"ATT MTU {mtu} B · 写入/通知 {min(mtu - 3, 512)} B"
    return group
