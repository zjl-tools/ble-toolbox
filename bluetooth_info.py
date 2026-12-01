"""Information shared by the adapter readers and the device information view."""

import sys
from dataclasses import dataclass

from bluetooth_numbers import company


UNAVAILABLE = "未提供"

# Bluetooth SIG Assigned Numbers, section 2.1. The index is the on-air version code.
CORE_VERSIONS = (
    "1.0b", "1.1", "1.2", "2.0 + EDR", "2.1 + EDR", "3.0 + HS",
    "4.0", "4.1", "4.2", "5.0", "5.1", "5.2", "5.3", "5.4",
    "6.0", "6.1", "6.2", "6.3", "7.0",
)


def core_version(code: int | None, *, include_code: bool = True) -> str | None:
    if code is None:
        return None
    if 0 <= code < len(CORE_VERSIONS):
        name = f"Bluetooth {CORE_VERSIONS[code]}"
        return f"{name} (0x{code:02X})" if include_code else name
    return f"未知版本 (0x{code:02X})"


def hex_value(value: int | None, digits: int = 4) -> str | None:
    return None if value is None else f"0x{value:0{digits}X} ({value})"


def company_identifier(value: int | None) -> str | None:
    if value is None:
        return None
    name = company.get(value)
    return f"{name} · {hex_value(value)}" if name else hex_value(value)


def hex_bytes(value: bytes) -> str:
    return value.hex(" ").upper() or "空值"


def bluetooth_address(value: int | None) -> str | None:
    if value is None or not 0 < value < 1 << 48:
        return None
    return value.to_bytes(6, "big").hex(":").upper()


def yes_no(value: bool | None, yes: str = "支持", no: str = "不支持") -> str | None:
    return None if value is None else yes if value else no


@dataclass
class Detail:
    label: str
    value: str | None = None
    children: list["Detail"] | None = None
    expanded: bool = False


def detail_group(label: str, fields: dict[str, str | None], *, expanded: bool = False) -> Detail:
    return Detail(label, children=[Detail(key, value) for key, value in fields.items()], expanded=expanded)


@dataclass
class AdapterInfo:
    key: str
    name: str
    address: str | None
    version: str | None
    state: str
    is_default: bool | None
    details: list[Detail]


async def read_host_adapters() -> list[AdapterInfo]:
    if sys.platform == "win32":
        from windows_bluetooth import read_windows_adapters

        return await read_windows_adapters()
    if sys.platform.startswith("linux"):
        from linux_bluetooth import read_linux_adapters

        return await read_linux_adapters()
    raise RuntimeError("本机适配器读取支持 Windows 和 Linux。")
