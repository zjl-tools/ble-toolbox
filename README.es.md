# BLE Toolbox

[English](README.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · **Español**

Herramienta de escritorio para diagnosticar dispositivos Bluetooth de baja energía (BLE) en Windows y Linux. La sección **Información de dispositivos BLE** (`BLE 设备信息`) contiene las pestañas **Adaptador local** (`本机适配器`) y **Dispositivos cercanos** (`周边设备`).

[Registro de cambios (chino simplificado)](CHANGELOG.md)

## Ejecutar en Windows 11

Descarga el ejecutable portátil y haz doble clic en él en Windows 11 x64. El archivo incluye Python, Tk y las dependencias de BLE. Las operaciones de Bluetooth utilizan los controladores instalados en Windows. [Descargar la versión portátil v0.2.0 para Windows 11 x64](https://github.com/zjl-tools/ble-toolbox/releases/download/v0.2.0/BLE-Toolbox-0.2.0-Win11-x64.exe)

## Uso

1. Abre **Adaptador local** (`本机适配器`). La aplicación lee la información del adaptador al iniciarse. Pulsa **Actualizar adaptadores** (`刷新适配器`) después de conectar o retirar un adaptador o cambiar el estado de Bluetooth en Windows. La lista desplegable muestra el adaptador predeterminado del sistema, los demás adaptadores disponibles y los deshabilitados.
2. En **Dispositivos cercanos** (`周边设备`), establece una duración de escaneo de 5 a 30 segundos. Los resultados se ordenan de mayor a menor RSSI y pueden filtrarse por nombre o dirección. Selecciona un dispositivo para consultar su nombre anunciado, potencia de transmisión, UUID de servicio, datos del fabricante y datos de servicio. En Windows también se muestran el tipo de paquete, la PHY, el indicador de si admite conexiones y los campos de datos de anuncio (AD) sin procesar.
3. Selecciona el dispositivo y pulsa **Conectar** (`连接`) y luego **Leer información del dispositivo** (`读取设备信息`). Expande los grupos de controlador, transferencia, GAP, hardware o GATT para ver los resultados. La aplicación lee las características que declaran admitir lectura e intenta leer los descriptores. Conserva los valores hexadecimales originales y los errores de cada operación. La fase de lectura GATT dispone de 45 segundos. Vuelve a leer los datos para actualizarlos.
4. Pulsa **Copiar información** (`复制信息`) para copiar los detalles actuales como texto. Haz clic con el botón derecho en un campo para ver o copiar su valor completo. Pulsa **Guardar registro** (`保存日志`) para exportarlo como texto UTF-8.

### Información del adaptador local

| Categoría | Windows 11 |
| --- | --- |
| Adaptador | Nombre, dirección Bluetooth, estado de la radio, indicador de adaptador predeterminado y estado en el Administrador de dispositivos |
| Controlador Bluetooth | Versión y revisión de HCI, versión y subversión de LMP, fabricante e identificador del chipset según Bluetooth SIG, versión del firmware y máscaras de funciones |
| Capacidades Bluetooth | BR/EDR, LE, roles Central y Peripheral, PHY 2M y Coded, anuncios extendidos, descarga de tareas de anuncios, capacidad de anuncios y Secure Connections |
| Dispositivo y controlador de Windows | Fabricante, proveedor, versión y fecha del controlador, INF, servicio, ID de instancia, ID de interfaz, ID de hardware, bus y ubicación |

Windows PnP y WinRT proporcionan estos datos. La disponibilidad depende del adaptador, del controlador y del sistema operativo. Los campos sin valor se identifican con `未提供` (no disponible). Windows conserva las versiones y capacidades del controlador de adaptadores deshabilitados. Windows decide qué adaptador se usa para detectar dispositivos cercanos. Usa la lista desplegable de **Adaptador local** para consultar un adaptador concreto. [Documentación de BluetoothAdapter de Microsoft](https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.bluetoothadapter) · [Guía de Microsoft para comprobar la versión de Bluetooth](https://support.microsoft.com/en-us/windows/hardware/bluetooth/what-bluetooth-version-is-on-a-windows-device)

### Información del periférico

| Categoría | Datos mostrados |
| --- | --- |
| Controlador remoto | Versión de Bluetooth Core, código de versión LL/LMP, subversión del fabricante, fabricante del chipset según Bluetooth SIG y máscaras de funciones comunicadas por el sistema |
| Conexión activa | Intervalo real de conexión, latencia del periférico, tiempo de espera de supervisión y PHY de transmisión y recepción en Windows. ATT MTU de la sesión GATT de Windows o de BlueZ |
| Límites de transferencia | Capacidad de carga útil de una respuesta de lectura, escritura, notificación, indicación o solicitud Prepare Write, y límite de escritura sin respuesta de cada característica compatible según el sistema |
| GAP 0x1800 | Nombre, apariencia, capacidad de resolución de direcciones, parámetros de conexión preferidos del periférico y valores originales |
| DIS 0x180A | Fabricante, modelo, número de serie, revisiones de hardware, firmware y software, identificador de sistema e identificador PnP |
| GATT 0x1801 e inventario de servicios | Hash de la base de datos, capacidades de servidor y cliente, UUID e identificadores de atributo de servicios y características, propiedades, valores legibles y descriptores. Si existen los servicios de batería y potencia de transmisión, también se descodifican |

Windows lee los registros del controlador remoto y los parámetros de la sesión WinRT activa. Linux utiliza BlueZ y también puede leer el RSSI de la conexión, los canales de datos y las máscaras de funciones LE cuando dispone de permisos de acceso al controlador. [Registros del controlador remoto en Windows](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/bthioctl/ni-bthioctl-ioctl_bth_get_radio_info) · [Parámetros de conexión en Windows](https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.bluetoothleconnectionparameters) · [PHY en Windows](https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.bluetoothledevice.getconnectionphy)

La aplicación muestra el ATT MTU y los tamaños efectivos de carga útil de la sesión actual. Un ATT MTU de 251 bytes permite una carga útil de 248 bytes en una sola escritura o notificación. Si el sistema no informa de la longitud de datos de la capa de enlace (DLE), la aplicación indica que ese valor no está disponible. El número de compilación de la pila de protocolos del fabricante depende de que el dispositivo lo publique en sus datos de fabricante o en una característica. La revisión de software y la versión del producto PnP se muestran con el significado que les atribuyen sus especificaciones. [Documentación de GATT MTU en Windows](https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.genericattributeprofile.gattsession.maxpdusize) · [Especificación ATT de Bluetooth SIG](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/Core_v7.0/out/en/host/attributeprotocol-att--specification.html) · [Especificación DIS de Bluetooth SIG](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/DIS_v1.2/out/en/index-en.html)

## Organización del código

| Módulo | Función |
| --- | --- |
| `ble_lmp_tool_gui.py` | Interfaz Tk, detalles del dispositivo, registro y tareas en segundo plano |
| `bluetooth_info.py` | Puntos de entrada por plataforma, estructuras de datos y formato de identificadores Bluetooth |
| `windows_bluetooth.py` y `windows_peripheral.py` | Adaptadores locales, anuncios de periféricos y diagnóstico de conexiones en Windows |
| `linux_bluetooth.py` | Información del adaptador local mediante BlueZ y diagnóstico HCI remoto |
| `ble_peripheral.py` y `gatt_inspection.py` | Detección y conexión de periféricos, límites de transferencia y descodificación GATT |

## Ejecutar desde el código fuente

Usa Python 3.10 o posterior con `tkinter` instalado. En Windows, ejecuta los siguientes comandos en PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe ble_lmp_tool_gui.py
```

En Ubuntu, instala BlueZ y Tk. La aplicación consulta la información del adaptador local a través del bus D-Bus del sistema. La lectura de versiones HCI requiere permisos para acceder directamente al controlador Bluetooth.

```bash
sudo apt install bluez python3-tk python3-venv
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python ble_lmp_tool_gui.py
```

## Generar el ejecutable portátil para Windows

Ejecuta los siguientes comandos en PowerShell en Windows x64. La versión actual se generó con Python 3.13.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\build_windows.ps1 -Python .\.venv\Scripts\python.exe
```

El script reúne la interfaz gráfica, el icono y las dependencias de BLE para Windows en `dist/BLE-Toolbox-0.2.0-Win11-x64.exe`.

## Licencia

[MIT](LICENSE)
