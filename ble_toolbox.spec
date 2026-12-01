from pathlib import Path
import sys

from PyInstaller.utils.hooks import collect_submodules, copy_metadata
from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo,
    StringFileInfo,
    StringStruct,
    StringTable,
    VarFileInfo,
    VarStruct,
    VSVersionInfo,
)


root = Path(SPECPATH)
app_version = "0.2.0"
file_version = (*map(int, app_version.split(".")), 0)
exe_name = f"BLE-Toolbox-{app_version}-Win11-x64"
icon = str(root / "ble_toolbox.ico")
data = [(icon, "."), (str(root / "LICENSE"), ".")]
data.extend(copy_metadata("bleak", recursive=True))
data.extend(copy_metadata("bluetooth-numbers"))
python_license = Path(sys.base_prefix) / "LICENSE.txt"
if python_license.is_file():
    data.append((str(python_license), "licenses/python"))

winrt_modules = collect_submodules("bleak.backends.winrt") + collect_submodules("winrt")
analysis = Analysis([str(root / "ble_lmp_tool_gui.py")], pathex=[str(root)], datas=data,
                    hiddenimports=winrt_modules)

version = VSVersionInfo(
    ffi=FixedFileInfo(filevers=file_version, prodvers=file_version, fileType=1),
    kids=[
        StringFileInfo([StringTable("080404b0", [
            StringStruct("FileDescription", "BLE 工具箱"),
            StringStruct("FileVersion", app_version),
            StringStruct("ProductName", "BLE Toolbox"),
            StringStruct("ProductVersion", app_version),
            StringStruct("OriginalFilename", f"{exe_name}.exe"),
        ])]),
        VarFileInfo([VarStruct("Translation", [0x0804, 1200])]),
    ],
)

exe = EXE(PYZ(analysis.pure), analysis.scripts, analysis.binaries, analysis.datas,
          name=exe_name, icon=icon, version=version, console=False,
          upx=False, uac_admin=False)
