# BLE Toolbox

[English](README.md) · [简体中文](README.zh-CN.md) · **日本語** · [Español](README.es.md)

Windows と Linux 向けの Bluetooth Low Energy（BLE）診断ツールです。**BLE デバイス情報**（`BLE 设备信息`）には、**ローカルアダプター**（`本机适配器`）と**周辺デバイス**（`周边设备`）のタブがあります。

[変更履歴（簡体字中国語）](CHANGELOG.md)

## Windows 11 で実行する

ポータブル版の実行ファイルをダウンロードし、Windows 11 x64 上でダブルクリックします。この単一ファイルに Python、Tk、BLE の依存ライブラリが含まれています。Bluetooth 操作には Windows にインストール済みのドライバーを使用します。[v0.2.0 Windows 11 x64 ポータブル版をダウンロード](https://github.com/zjl-tools/ble-toolbox/releases/download/v0.2.0/BLE-Toolbox-0.2.0-Win11-x64.exe)

## 使い方

1. **ローカルアダプター**（`本机适配器`）を開きます。起動時にアダプター情報を読み取ります。アダプターを接続・取り外した場合や、Windows の Bluetooth 状態を変更した場合は、**アダプターを更新**（`刷新适配器`）をクリックします。ドロップダウンには既定のアダプター、利用可能なその他のアダプター、無効なアダプターが表示されます。
2. **周辺デバイス**（`周边设备`）でスキャン時間を 5～30 秒の範囲で設定します。結果は RSSI が強い順に並び、名前やアドレスで絞り込めます。デバイスを選択すると、アドバタイジング名、送信電力、サービス UUID、メーカー固有データ、サービスデータを確認できます。Windows では、パケット種別、PHY、接続可否フラグ、未加工のアドバタイジングデータ（AD）フィールドも表示されます。
3. 対象デバイスを選択し、**接続**（`连接`）、**デバイス情報を読み取る**（`读取设备信息`）の順にクリックします。コントローラー、転送、GAP、ハードウェア、GATT の各グループを展開すると結果を確認できます。読み取り可能と宣言されたキャラクタリスティックを読み取り、ディスクリプターの読み取りも試みます。元の 16 進数値と項目ごとのエラーを保持します。GATT の読み取りには 45 秒の時間枠があり、再読み取りで値を更新できます。
4. **情報をコピー**（`复制信息`）をクリックすると、現在の詳細をテキストとしてコピーできます。フィールドを右クリックすると値全体を表示またはコピーできます。**ログを保存**（`保存日志`）では UTF-8 テキストとして出力できます。

### ローカルアダプター情報

| 分類 | Windows 11 |
| --- | --- |
| アダプター | 名前、Bluetooth アドレス、無線の状態、システムの既定設定、デバイスマネージャーでの状態 |
| コントローラー | HCI バージョンとリビジョン、LMP バージョンとサブバージョン、Bluetooth SIG のチップセットメーカーと識別子、ファームウェアバージョン、機能ビットマスク |
| Bluetooth 機能 | BR/EDR、LE、Central と Peripheral のロール、2M PHY と Coded PHY、拡張アドバタイジング、アドバタイジングのオフロードと容量、Secure Connections |
| デバイスとドライバー | メーカー、ドライバーの提供元、バージョン、日付、INF、サービス、インスタンス ID、インターフェイス ID、ハードウェア ID、バス、場所 |

情報は Windows PnP と WinRT から取得します。表示項目はアダプター、ドライバー、OS によって異なります。値を取得できない項目は `未提供` と表示されます。無効なアダプターのコントローラーバージョンと機能には、Windows に保持された情報が使われます。周辺デバイスのスキャンに使うアダプターは Windows が選択します。個別のアダプターの詳細はローカルアダプターのドロップダウンから確認できます。[Microsoft の BluetoothAdapter ドキュメント](https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.bluetoothadapter) · [Microsoft の Bluetooth バージョン確認ガイド](https://support.microsoft.com/en-us/windows/hardware/bluetooth/what-bluetooth-version-is-on-a-windows-device)

### 周辺デバイス情報

| 分類 | 表示内容 |
| --- | --- |
| リモートコントローラー | Bluetooth Core バージョン、LL/LMP バージョンコード、メーカー固有のサブバージョン、Bluetooth SIG のチップセットメーカー、OS が返す機能ビットマスク |
| 現在の接続 | Windows での実際の接続間隔、Peripheral レイテンシー、監視タイムアウト、送受信 PHY。Windows の GATT セッションまたは BlueZ が報告する ATT MTU |
| 転送上限 | 単一の読み取り応答、書き込み、通知、インディケーション、Prepare Write リクエストのペイロード上限と、対応キャラクタリスティックごとの応答なし書き込み上限 |
| GAP 0x1800 | デバイス名、Appearance、アドレス解決機能、Peripheral の優先接続パラメーターと元の値 |
| DIS 0x180A | デバイスメーカー、モデル、シリアル番号、ハードウェア・ファームウェア・ソフトウェアのリビジョン、System ID、PnP ID |
| GATT 0x1801 とサービス一覧 | データベースハッシュ、サーバーとクライアントの機能、サービスとキャラクタリスティックの UUID とハンドル、プロパティ、読み取り可能な値、ディスクリプター。Battery と Tx Power サービスが存在する場合は、これらもデコードします |

Windows ではリモートコントローラーの記録と現在の WinRT セッションパラメーターを読み取ります。Linux では BlueZ を使い、コントローラーへのアクセス権限がある場合は接続中の RSSI、データチャネル、LE 機能ビットマスクも取得できます。[Windows のリモートコントローラー情報](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/bthioctl/ni-bthioctl-ioctl_bth_get_radio_info) · [Windows の接続パラメーター](https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.bluetoothleconnectionparameters) · [Windows の PHY](https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.bluetoothledevice.getconnectionphy)

ATT MTU と有効なペイロードサイズは現在のセッションに基づいて表示します。ATT MTU が 251 バイトの場合、1 回の書き込みまたは通知で送信できるペイロードは 248 バイトです。リンク層の Data Length Extension（DLE）の値を OS が報告しない場合は、その状態を表示します。メーカー固有のプロトコルスタックのビルド番号を表示するには、デバイスがメーカー固有データやキャラクタリスティックで公開している必要があります。ソフトウェアのリビジョンと PnP 製品バージョンは、それぞれの仕様に従って表示します。[Windows の GATT MTU](https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.genericattributeprofile.gattsession.maxpdusize) · [Bluetooth SIG の ATT 仕様](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/Core_v7.0/out/en/host/attributeprotocol-att--specification.html) · [Bluetooth SIG の DIS 仕様](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/DIS_v1.2/out/en/index-en.html)

## ソース構成

| モジュール | 役割 |
| --- | --- |
| `ble_lmp_tool_gui.py` | Tk インターフェイス、デバイス詳細、ログ、バックグラウンド処理 |
| `bluetooth_info.py` | プラットフォーム別の処理入口、詳細情報のデータ構造、Bluetooth 識別子の整形 |
| `windows_bluetooth.py`、`windows_peripheral.py` | Windows のローカルアダプター、周辺デバイスのアドバタイジングと接続診断 |
| `linux_bluetooth.py` | BlueZ によるローカルアダプター情報とリモート HCI 診断 |
| `ble_peripheral.py`、`gatt_inspection.py` | 周辺デバイスの検出と接続、転送上限、GATT のデコード |

## ソースコードから実行する

Python 3.10 以降と `tkinter` が必要です。Windows では PowerShell で以下を実行します。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe ble_lmp_tool_gui.py
```

Ubuntu では BlueZ と Tk をインストールします。ローカルアダプター情報の取得にはシステム D-Bus を使います。HCI バージョンの読み取りにはコントローラーへの raw アクセス権限が必要です。

```bash
sudo apt install bluez python3-tk python3-venv
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python ble_lmp_tool_gui.py
```

## Windows ポータブル版をビルドする

Windows x64 上の PowerShell で次のコマンドを実行します。現在のリリースは Python 3.13 でビルドしています。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\build_windows.ps1 -Python .\.venv\Scripts\python.exe
```

ビルドスクリプトは GUI、アイコン、Windows 用の BLE 依存ライブラリを `dist/BLE-Toolbox-0.2.0-Win11-x64.exe` にまとめます。

## ライセンス

[MIT](LICENSE)
