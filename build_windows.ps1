[CmdletBinding()]
param(
    [string] $Python = 'python'
)

$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    & $Python -c "import platform, struct, sys; sys.exit(0 if sys.platform == 'win32' and platform.machine().upper() in ('AMD64', 'X86_64') and struct.calcsize('P') == 8 else 1)"
    if ($LASTEXITCODE -ne 0) { throw 'Use a Windows x64 Python interpreter to build this executable.' }

    & $Python -m PyInstaller --noconfirm --workpath 'build\pyinstaller' --distpath 'dist' 'ble_toolbox.spec'
    if ($LASTEXITCODE -ne 0) { throw 'PyInstaller could not build BLE Toolbox.' }
}
finally {
    Pop-Location
}
