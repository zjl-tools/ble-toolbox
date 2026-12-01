"""Read local Bluetooth radio properties using Windows Configuration Manager and WinRT."""

import asyncio
import ctypes
from ctypes import wintypes
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from bluetooth_info import AdapterInfo, bluetooth_address, company_identifier, core_version, detail_group, hex_value, yes_no


GUID = ctypes.c_ubyte * 16
BTHPORT_INTERFACE = GUID.from_buffer_copy(UUID("0850302a-b344-4fda-9be9-90576b8d46f0").bytes_le)
RADIO_INTERFACE = GUID.from_buffer_copy(UUID("92383b0e-f90e-4ac9-8d44-8c2d0d0ebda2").bytes_le)
ALL_INTERFACES = 1  # CM_GET_DEVICE_INTERFACE_LIST_ALL_DEVICES includes disabled interfaces.
BUFFER_SMALL = 0x1A  # CR_BUFFER_SMALL
DN_STARTED = 0x08
CM_PROB_DISABLED = 22


class DevicePropertyKey(ctypes.Structure):
    _fields_ = [("fmtid", GUID), ("pid", wintypes.DWORD)]


def _property_keys(guid: str, indices: dict[str, int]) -> dict[str, DevicePropertyKey]:
    fmtid = GUID.from_buffer_copy(UUID(guid).bytes_le)
    return {name: DevicePropertyKey(fmtid, index) for name, index in indices.items()}


INSTANCE_KEY = _property_keys("78c34fc8-104a-4aca-9ea4-524d52996e57", {"instance": 256})["instance"]
DEVICE_KEYS = {
    **_property_keys("a45c254e-df1c-4efd-8020-67d146a850e0", {
        "description": 2, "hardware_ids": 3, "service": 6, "manufacturer": 13,
        "friendly_name": 14, "location": 15, "bus": 24,
    }),
    **_property_keys("a8b865dd-2e3d-4094-ad97-e593a70c75d6", {
        "driver_date": 2, "driver_version": 3, "inf": 5, "provider": 9,
    }),
    **_property_keys("540b947e-8b40-45bc-a8a2-6a0b894cbda2", {"bus_name": 4, "firmware": 19}),
}
# Radio keys reported by the Windows Bluetooth stack on the device and BTHPORT interface.
RADIO_KEYS = _property_keys("a92f26ca-eda7-4b1d-9db2-27b68aa5a2eb", {
    "address": 1, "company_id": 2, "lmp_features": 3, "lmp_version": 4,
    "lmp_subversion": 5, "hci_version": 6, "hci_revision": 7, "vendor_features": 8,
})

CAPABILITY_LABELS = {
    "is_classic_supported": "经典蓝牙（BR/EDR）",
    "is_low_energy_supported": "低功耗蓝牙（LE）",
    "is_central_role_supported": "LE Central 角色",
    "is_peripheral_role_supported": "LE Peripheral 角色",
    "is_low_energy_uncoded2_m_phy_supported": "LE 2M PHY",
    "is_low_energy_coded_phy_supported": "LE Coded PHY",
    "is_extended_advertising_supported": "LE 扩展广播",
    "is_advertisement_offload_supported": "广播硬件卸载",
    "are_low_energy_secure_connections_supported": "LE Secure Connections",
    "are_classic_secure_connections_supported": "BR/EDR Secure Connections",
}


class ConfigurationManager:
    def __init__(self):
        cfg = ctypes.WinDLL("cfgmgr32")
        ulong = wintypes.ULONG
        ulong_ptr = ctypes.POINTER(ulong)
        key_params = (ctypes.POINTER(DevicePropertyKey), ulong_ptr, ctypes.c_void_p, ulong_ptr, ulong)

        def bind(name, *argtypes):
            func = getattr(cfg, name)
            func.argtypes = argtypes
            func.restype = ulong
            return func

        self.get_list_size = bind("CM_Get_Device_Interface_List_SizeW", ulong_ptr, ctypes.POINTER(GUID),
                                  wintypes.LPCWSTR, ulong)
        self.get_list = bind("CM_Get_Device_Interface_ListW", ctypes.POINTER(GUID), wintypes.LPCWSTR,
                             wintypes.LPWSTR, ulong, ulong)
        self.get_interface_property = bind("CM_Get_Device_Interface_PropertyW", wintypes.LPCWSTR, *key_params)
        self.locate_node = bind("CM_Locate_DevNodeW", ulong_ptr, wintypes.LPWSTR, ulong)
        self.get_node_property = bind("CM_Get_DevNode_PropertyW", ulong, *key_params)
        self.get_node_status = bind("CM_Get_DevNode_Status", ulong_ptr, ulong_ptr, ulong, ulong)

    def interfaces(self, guid: GUID) -> list[str]:
        for _ in range(3):
            length = wintypes.ULONG()
            result = self.get_list_size(ctypes.byref(length), ctypes.byref(guid), None, ALL_INTERFACES)
            if result == 0:
                buffer = ctypes.create_unicode_buffer(length.value)
                result = self.get_list(ctypes.byref(guid), None, buffer, length.value, ALL_INTERFACES)
                if result == 0:
                    return [path for path in buffer[:].split("\0") if path]
            if result != BUFFER_SMALL:
                break
        raise OSError(f"Windows 无法枚举蓝牙接口（CONFIGRET 0x{result:02X}）。")

    @staticmethod
    def property(getter, target, key: DevicePropertyKey):
        size = wintypes.ULONG(512)
        kind = wintypes.ULONG()
        for _ in range(3):
            buffer = ctypes.create_string_buffer(size.value)
            result = getter(target, ctypes.byref(key), ctypes.byref(kind), buffer, ctypes.byref(size), 0)
            if result == 0:
                break
            if result != BUFFER_SMALL or not size.value:
                return None
        else:
            return None

        data = buffer.raw[:size.value]
        if kind.value == 0x12:  # DEVPROP_TYPE_STRING
            return data.decode("utf-16-le", errors="replace").rstrip("\0") or None
        if kind.value == 0x2012:  # DEVPROP_TYPE_STRING_LIST
            return ", ".join(part for part in data.decode("utf-16-le", errors="replace").split("\0") if part) or None
        if kind.value == 0x10:  # DEVPROP_TYPE_FILETIME
            micros = int.from_bytes(data, "little") // 10
            try:
                return (datetime(1601, 1, 1) + timedelta(microseconds=micros)).date().isoformat() if micros else None
            except OverflowError:
                return None
        if kind.value in {0x03, 0x05, 0x07, 0x09}:  # BYTE, UINT16, UINT32, UINT64
            return int.from_bytes(data, "little")
        return None


@dataclass
class PnpRadio:
    instance: str
    radio_path: str | None
    state: str
    device: dict[str, str | None]
    controller: dict[str, int | None]
    problem: int | None


def _read_pnp_radios() -> list[PnpRadio]:
    api = ConfigurationManager()
    interface_paths: dict[str, dict[str, str]] = {}
    for kind, guid in (("port", BTHPORT_INTERFACE), ("radio", RADIO_INTERFACE)):
        for path in api.interfaces(guid):
            instance = api.property(api.get_interface_property, path, INSTANCE_KEY)
            if instance:
                interface_paths.setdefault(instance.upper(), {})[kind] = path

    result = []
    for instance, paths in interface_paths.items():
        node = wintypes.ULONG()
        # CM_LOCATE_DEVNODE_NORMAL excludes previously connected hardware that is absent now.
        if api.locate_node(ctypes.byref(node), instance, 0) != 0:
            continue
        flags = wintypes.ULONG()
        code = wintypes.ULONG()
        has_status = api.get_node_status(ctypes.byref(flags), ctypes.byref(code), node, 0) == 0
        problem = code.value if has_status else None
        if problem == CM_PROB_DISABLED:
            state = "已禁用"
        elif problem:
            state = "设备异常"
        elif has_status:
            state = "已启动" if flags.value & DN_STARTED else "未启动"
        else:
            state = "状态未知"

        device = {name: api.property(api.get_node_property, node, key) for name, key in DEVICE_KEYS.items()}
        controller = {}
        for name, key in RADIO_KEYS.items():
            value = api.property(api.get_node_property, node, key)
            if value is None and "port" in paths:
                value = api.property(api.get_interface_property, paths["port"], key)
            controller[name] = value
        result.append(PnpRadio(instance, paths.get("radio"), state, device, controller, problem))
    return result


async def read_windows_adapters() -> list[AdapterInfo]:
    from winrt.windows.devices.bluetooth import BluetoothAdapter
    from winrt.windows.devices.radios import RadioState

    pnp_radios = await asyncio.to_thread(_read_pnp_radios)
    if not pnp_radios:
        return []

    try:
        default = await asyncio.wait_for(BluetoothAdapter.get_default_async(), 5)
        default_path = default.device_id.casefold() if default else ""
    except (OSError, asyncio.TimeoutError):
        default, default_path = None, None

    async def describe(pnp: PnpRadio) -> AdapterInfo:
        device, controller = pnp.device, pnp.controller
        path = pnp.radio_path.casefold() if pnp.radio_path else None
        is_default = path == default_path if default_path is not None else None
        adapter = default if is_default else None
        if adapter is None and pnp.radio_path:
            try:
                adapter = await asyncio.wait_for(BluetoothAdapter.from_id_async(pnp.radio_path), 5)
            except (OSError, asyncio.TimeoutError):
                pass

        address = bluetooth_address(controller["address"])
        capabilities = dict.fromkeys(CAPABILITY_LABELS.values())
        adv_length = None
        state = pnp.state
        radio_name = None
        if adapter:
            if address is None:
                address = bluetooth_address(_winrt_property(adapter, "bluetooth_address"))
            for attr, label in CAPABILITY_LABELS.items():
                capabilities[label] = yes_no(_winrt_property(adapter, attr))
            max_length = _winrt_property(adapter, "max_advertisement_data_length")
            if max_length is not None:
                adv_length = f"{max_length} 字节"
            if pnp.state not in {"已禁用", "设备异常"}:
                try:
                    radio = await asyncio.wait_for(adapter.get_radio_async(), 5)
                    if radio:
                        radio_name = radio.name
                        state = {RadioState.ON: "已开启", RadioState.OFF: "已关闭",
                                 RadioState.DISABLED: "已禁用"}.get(radio.state, state)
                except (OSError, asyncio.TimeoutError):
                    pass

        capabilities["最大广播数据长度"] = adv_length
        name = device["friendly_name"] or device["description"] or device["bus_name"] or "蓝牙适配器"
        details = [
            detail_group("控制器", {
                "LMP 版本": core_version(controller["lmp_version"]),
                "LMP 子版本": hex_value(controller["lmp_subversion"]),
                "HCI 版本": core_version(controller["hci_version"]),
                "HCI 修订号": hex_value(controller["hci_revision"]),
                "Bluetooth SIG 芯片厂商": company_identifier(controller["company_id"]),
                "固件版本": device["firmware"],
                "LMP 功能位图": _feature_mask(controller["lmp_features"]),
                "HCI 厂商功能位图": _feature_mask(controller["vendor_features"]),
            }, expanded=True),
            detail_group("蓝牙能力", capabilities),
            detail_group("设备与驱动", {
                "设备管理器状态": pnp.state,
                "Windows 问题代码": str(pnp.problem) if pnp.problem is not None else None,
                "系统默认适配器": yes_no(is_default, "是", "否"),
                "无线电名称": radio_name,
                "设备制造商": device["manufacturer"],
                "驱动提供者": device["provider"],
                "驱动版本": device["driver_version"],
                "驱动日期": device["driver_date"],
                "驱动 INF": device["inf"],
                "驱动服务": device["service"],
                "总线枚举器": device["bus"],
                "总线报告名称": device["bus_name"],
                "设备位置": device["location"],
                "设备实例 ID": pnp.instance,
                "蓝牙接口 ID": pnp.radio_path,
                "硬件 ID": device["hardware_ids"],
            }),
        ]
        return AdapterInfo(pnp.instance, name, address, core_version(controller["lmp_version"], include_code=False),
                           state, is_default, details)

    adapters = await asyncio.gather(*(describe(pnp) for pnp in pnp_radios))
    return sorted(adapters, key=lambda item: (item.is_default is not True, item.name.casefold(), item.key.casefold()))


def _winrt_property(adapter, name: str):
    try:
        return getattr(adapter, name)
    except (OSError, AttributeError):
        return None


def _feature_mask(value: int | None) -> str | None:
    return None if value is None else f"0x{value:016X}"
