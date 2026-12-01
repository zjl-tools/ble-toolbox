#!/usr/bin/env python3
"""Tk desktop entry point for BLE Toolbox."""

import asyncio
import platform
import queue
import sys
import threading
import tkinter as tk
from collections import Counter
from contextlib import suppress
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, ttk

from ble_peripheral import Peripheral, PeripheralSession, scan_peripherals
from bluetooth_info import AdapterInfo, Detail, UNAVAILABLE, read_host_adapters


BACKGROUND = "#F2F5F9"
PANEL = "#FFFFFF"
BORDER = "#DCE5EF"
INK = "#15263D"
MUTED = "#526780"
ACCENT = "#087D73"
ACCENT_DARK = "#08685F"
ACCENT_LIGHT = "#DDF3EE"
NAVY = "#14253B"
RAIL_TEXT = "#EFF6FC"
RAIL_MUTED = "#A7BED0"
RAIL_SELECTED = "#244558"
WARNING = "#89521B"
ERROR = "#AB3E45"


def configure_styles(root: tk.Tk, row_height: int):
    style = ttk.Style(root)
    style.theme_use("clam")
    family = "Microsoft YaHei UI" if sys.platform == "win32" else "Sans"
    ui, bold = (family, 10), (family, 10, "bold")
    style.configure(".", font=ui, foreground=INK, background=BACKGROUND)
    style.configure("Workspace.TFrame", background=BACKGROUND)
    style.configure("Panel.TFrame", background=PANEL, borderwidth=1, relief="solid",
                    bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER)
    style.configure("Body.Panel.TLabel", background=PANEL, foreground=INK)
    style.configure("Muted.Panel.TLabel", background=PANEL, foreground=MUTED)
    style.configure("Section.Panel.TLabel", background=PANEL, foreground=INK, font=(family, 11, "bold"))
    style.configure("Adapter.Panel.TLabel", background=PANEL, foreground=INK, font=(family, 15, "bold"))
    style.configure("Title.TLabel", foreground=INK, font=(family, 23, "bold"))
    style.configure("Muted.TLabel", foreground=MUTED)
    style.configure("Rail.TFrame", background=NAVY)
    style.configure("RailTitle.TLabel", background=NAVY, foreground=RAIL_TEXT, font=(family, 14, "bold"))
    style.configure("RailMuted.TLabel", background=NAVY, foreground=RAIL_MUTED, font=(family, 9))

    style.configure("TButton", font=bold, width=0, padding=(12, 7), background=PANEL, bordercolor=BORDER,
                    lightcolor=PANEL, darkcolor=PANEL, focuscolor=ACCENT, focusthickness=1)
    style.map("TButton", background=[("disabled", "#F0F3F7"), ("pressed", "#E6EDF4"), ("active", "#F4F7FB")],
              foreground=[("disabled", "#7D8C9D")], bordercolor=[("disabled", BORDER), ("focus", ACCENT)])
    style.configure("Primary.TButton", background=ACCENT, foreground=PANEL, bordercolor=ACCENT,
                    lightcolor=ACCENT, darkcolor=ACCENT, focuscolor=PANEL)
    style.map("Primary.TButton", background=[("disabled", "#E6EEEF"), ("active", ACCENT_DARK)],
              bordercolor=[("disabled", "#E6EEEF"), ("active", ACCENT_DARK)],
              lightcolor=[("disabled", "#E6EEEF"), ("active", ACCENT_DARK)],
              darkcolor=[("disabled", "#E6EEEF"), ("active", ACCENT_DARK)],
              foreground=[("disabled", "#778C92"), ("!disabled", PANEL)])
    style.configure("Quiet.TButton", padding=(9, 4))

    style.layout("Navigation.TRadiobutton", style.layout("TButton"))
    style.configure("Navigation.TRadiobutton", anchor="w", padding=(13, 11), font=bold, background=NAVY,
                    foreground=RAIL_TEXT, bordercolor=NAVY, lightcolor=NAVY, darkcolor=NAVY, focuscolor="#58CCBA")
    for option in ("background", "bordercolor", "lightcolor", "darkcolor"):
        style.map("Navigation.TRadiobutton", **{option: [("selected", RAIL_SELECTED), ("active", "#1B354B")]})

    style.configure("Module.TNotebook", background=BACKGROUND, bordercolor=BACKGROUND,
                    lightcolor=BACKGROUND, darkcolor=BACKGROUND)
    style.layout("Module.TNotebook.Tab", [])
    style.configure("Page.TNotebook", background=BACKGROUND, bordercolor=BACKGROUND,
                    lightcolor=BACKGROUND, darkcolor=BACKGROUND, tabmargins=(0, 0, 0, 5))
    style.configure("Page.TNotebook.Tab", font=bold, background="#E8EEF5", foreground=MUTED,
                    padding=(19, 8), borderwidth=0, lightcolor=BACKGROUND, darkcolor=BACKGROUND,
                    focuscolor=ACCENT)
    style.map("Page.TNotebook.Tab", background=[("selected", ACCENT_LIGHT), ("active", "#E0EAF2"), ("!selected", "#E8EEF5")],
              foreground=[("selected", ACCENT_DARK)], padding=[("selected", (19, 8))],
              bordercolor=[("selected", ACCENT_LIGHT), ("!selected", BACKGROUND)],
              lightcolor=[("selected", ACCENT_LIGHT), ("!selected", BACKGROUND)])

    for widget in ("TCombobox", "TEntry", "TSpinbox"):
        style.configure(widget, padding=5, bordercolor=BORDER, fieldbackground=PANEL,
                        lightcolor=PANEL, darkcolor=PANEL, background=PANEL, arrowcolor=MUTED)
        style.map(widget, bordercolor=[("focus", ACCENT)], fieldbackground=[("readonly", PANEL), ("disabled", "#E8EEF5")],
                  selectbackground=[("readonly", PANEL)], selectforeground=[("readonly", INK)])
    root.option_add("*TCombobox*Listbox.font", ui)
    root.option_add("*TCombobox*Listbox.background", PANEL)
    root.option_add("*TCombobox*Listbox.selectBackground", ACCENT_LIGHT)
    root.option_add("*TCombobox*Listbox.selectForeground", INK)

    style.configure("Treeview", rowheight=row_height, background=PANEL, fieldbackground=PANEL,
                    bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER, foreground=INK)
    style.map("Treeview", background=[("selected", ACCENT_LIGHT)], foreground=[("selected", ACCENT_DARK)])
    style.configure("Treeview.Heading", padding=(7, 6), font=bold, background="#F1F5FA",
                    foreground=MUTED, borderwidth=0, lightcolor="#F1F5FA", darkcolor="#F1F5FA")
    style.map("Treeview.Heading", background=[("active", "#F1F5FA")])
    style.configure("TScrollbar", background="#E5EDF5", troughcolor=PANEL, lightcolor="#E5EDF5",
                    darkcolor="#E5EDF5", bordercolor=PANEL, arrowcolor=MUTED, arrowsize=12)
    return family


def scroll_tree(parent, columns, show):
    frame = ttk.Frame(parent, style="Workspace.TFrame")
    tree = ttk.Treeview(frame, columns=columns, show=show, selectmode="browse", height=3)
    scrollbar = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=tree.yview)
    tree.configure(yscrollcommand=scrollbar.set)
    frame.columnconfigure(0, weight=1)
    frame.rowconfigure(0, weight=1)
    tree.grid(row=0, column=0, sticky="nsew")
    scrollbar.grid(row=0, column=1, sticky="ns")
    return frame, tree


class DetailTable(ttk.Frame):
    def __init__(self, parent, label_width: int, family: str):
        super().__init__(parent, style="Panel.TFrame", borderwidth=0)
        frame, self.tree = scroll_tree(self, ("value",), "tree headings")
        frame.pack(fill=tk.BOTH, expand=True)
        self.tree.heading("#0", text="项目", anchor=tk.W)
        self.tree.heading("value", text="值", anchor=tk.W)
        self.tree.column("#0", width=label_width, minwidth=label_width, stretch=False)
        self.tree.column("value", width=175, minwidth=140, stretch=True)
        self.tree.tag_configure("section", background="#EBF2F8", foreground=INK, font=(family, 10, "bold"))
        self.tree.tag_configure("empty", foreground=MUTED)
        self.empty_label = ttk.Label(frame, style="Muted.Panel.TLabel", anchor=tk.CENTER, justify=tk.CENTER)

        self.menu = tk.Menu(self, tearoff=False)
        self.menu.add_command(label="查看完整值", command=self.view_value)
        self.menu.add_command(label="复制字段值", command=self.copy_value)
        self.tree.bind("<Button-3>", self._open_menu)
        self.tree.bind("<Control-c>", lambda _event: self.copy_value())

    def show(self, details: list[Detail], empty_message: str = ""):
        self.tree.delete(*self.tree.get_children())
        self.empty_label.place_forget()
        for detail in details:
            self._insert("", detail)
        if not details:
            self.empty_label.configure(text=empty_message)
            self.empty_label.place(relx=0.49, rely=0.53, anchor=tk.CENTER)

    def _insert(self, parent: str, detail: Detail):
        tag = "section" if not parent and detail.children is not None else ""
        value = detail.value
        if value is None:
            value = UNAVAILABLE if detail.children is None else ""
            if detail.children is None:
                tag = "empty"
        item = self.tree.insert(parent, tk.END, text=detail.label, values=(value,), open=detail.expanded, tags=(tag,))
        for child in detail.children or []:
            self._insert(item, child)

    def _open_menu(self, event):
        item = self.tree.identify_row(event.y)
        if item:
            self.tree.selection_set(item)
            self.menu.tk_popup(event.x_root, event.y_root)

    def copy_value(self):
        selection = self.tree.selection()
        if selection:
            value = self.tree.set(selection[0], "value") or self.tree.item(selection[0], "text")
            self.clipboard_clear()
            self.clipboard_append(value)
        return "break"

    def view_value(self):
        selection = self.tree.selection()
        if not selection:
            return
        field = self.tree.item(selection[0], "text")
        value = self.tree.set(selection[0], "value")
        dialog = tk.Toplevel(self)
        dialog.title(field)
        dialog.transient(self.winfo_toplevel())
        dialog.geometry("550x225")
        dialog.configure(background=BACKGROUND)
        body = ttk.Frame(dialog, style="Panel.TFrame")
        body.pack(fill=tk.BOTH, expand=True, padx=12, pady=(12, 8))
        text = tk.Text(body, wrap=tk.WORD, padx=12, pady=10, borderwidth=0, font="TkDefaultFont")
        scrollbar = ttk.Scrollbar(body, orient=tk.VERTICAL, command=text.yview)
        text.configure(yscrollcommand=scrollbar.set)
        text.insert("1.0", value)
        text.configure(state=tk.DISABLED)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        ttk.Button(dialog, text="关闭", command=dialog.destroy).pack(anchor=tk.E, padx=12, pady=(0, 10))
        dialog.bind("<Escape>", lambda _event: dialog.destroy())


def detail_text(details: list[Detail], depth: int = 0) -> list[str]:
    lines = []
    for detail in details:
        line = "  " * depth + detail.label
        if detail.value is not None or detail.children is None:
            line += f"  {detail.value if detail.value is not None else UNAVAILABLE}"
        lines.append(line)
        if detail.children:
            lines.extend(detail_text(detail.children, depth + 1))
    return lines


class AsyncWorker:
    def __init__(self):
        self.events = queue.SimpleQueue()
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self._run, name="Bluetooth event loop", daemon=True)
        self.thread.start()

    def _run(self):
        asyncio.set_event_loop(self.loop)
        try:
            # WinRT opens its COM apartment on this thread, away from the Tk message loop.
            self.loop.run_forever()
        finally:
            self.loop.close()

    def post(self, callback, *args):
        self.events.put((callback, args))

    def submit(self, coroutine, callback):
        future = asyncio.run_coroutine_threadsafe(coroutine, self.loop)
        future.add_done_callback(lambda done: self.post(callback, done))

    def close(self, session: PeripheralSession):
        async def cleanup():
            pending = asyncio.all_tasks() - {asyncio.current_task()}
            for task in pending:
                task.cancel()
            await asyncio.gather(*pending, return_exceptions=True)
            with suppress(Exception):
                await session.disconnect()

        future = asyncio.run_coroutine_threadsafe(cleanup(), self.loop)
        future.add_done_callback(lambda _: self.loop.call_soon_threadsafe(self.loop.stop))


class BLELMPToolGUI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("BLE 工具箱")
        self.scale = max(1.0, self.root.winfo_fpixels("1i") / 96)
        self._configure_window()
        self.family = configure_styles(root, self.pixels(27))
        self.adapters: list[AdapterInfo] = []
        self.host_busy = False
        self.devices: dict[str, Peripheral] = {}
        self.selected_address: str | None = None
        self.connected_peer: Peripheral | None = None
        self.connection_token = None
        self.reports: dict[str, list[Detail]] = {}
        self.remote_busy: str | None = None
        self.has_scanned = False
        self.closing = False
        self.session = PeripheralSession()
        self.worker = AsyncWorker()
        self._create_widgets()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(40, self._poll_events)
        self.root.after(120, self.refresh_adapters)

    def pixels(self, value: int) -> int:
        return round(value * self.scale)

    def _configure_window(self):
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        width = min(self.pixels(1180), screen_width - 32)
        height = min(self.pixels(780), screen_height - 96)
        self.root.geometry(f"{width}x{height}+{max(0, (screen_width - width) // 2)}+{max(0, (screen_height - height) // 3)}")
        self.root.minsize(min(self.pixels(930), width), min(self.pixels(650), height))
        if sys.platform == "win32":
            icon = Path(__file__).with_name("ble_toolbox.ico")
            if icon.is_file():
                self.root.iconbitmap(default=str(icon))

    def _create_widgets(self):
        self.root.configure(background=BACKGROUND)
        self.root.columnconfigure(1, weight=1)
        self.root.rowconfigure(0, weight=1)

        rail = ttk.Frame(self.root, style="Rail.TFrame", width=self.pixels(208))
        rail.grid(row=0, column=0, sticky="nsew")
        rail.grid_propagate(False)
        rail.columnconfigure(0, weight=1)
        rail.rowconfigure(3, weight=1)

        brand = ttk.Frame(rail, style="Rail.TFrame")
        brand.grid(row=0, column=0, sticky="ew", padx=18, pady=(25, 34))
        logo = tk.Canvas(brand, width=self.pixels(36), height=self.pixels(36), background=NAVY, highlightthickness=0)
        logo.grid(row=0, column=0, padx=(0, 9))
        logo.create_rectangle(1, 1, self.pixels(35), self.pixels(35), fill=ACCENT, outline="")
        logo.create_oval(self.pixels(9), self.pixels(15), self.pixels(15), self.pixels(21), fill=PANEL, outline="")
        for bounds in ((6, 10, 22, 26), (0, 4, 28, 32)):
            logo.create_arc(*(self.pixels(value) for value in bounds), start=-47, extent=94, style=tk.ARC,
                            outline=PANEL, width=self.pixels(2))
        ttk.Label(brand, text="BLE 工具箱", style="RailTitle.TLabel").grid(row=0, column=1, sticky="w")

        ttk.Label(rail, text="功能导航", style="RailMuted.TLabel").grid(row=1, column=0, sticky="w", padx=21, pady=(0, 9))
        self.navigation = ttk.Frame(rail, style="Rail.TFrame")
        self.navigation.grid(row=2, column=0, sticky="ew", padx=10)
        self.module_var = tk.StringVar()
        footer = tk.Frame(rail, background=NAVY, highlightthickness=0)
        footer.grid(row=4, column=0, sticky="ew", padx=20, pady=(0, 20))
        tk.Frame(footer, height=1, background="#31485C").pack(fill=tk.X, pady=(0, 10))
        system = "Windows 11" if sys.platform == "win32" and sys.getwindowsversion().build >= 22000 else platform.system()
        ttk.Label(footer, text=system, style="RailMuted.TLabel").pack(anchor=tk.W)

        workspace = ttk.Frame(self.root, style="Workspace.TFrame", padding=(23, 19, 23, 10))
        workspace.grid(row=0, column=1, sticky="nsew")
        workspace.columnconfigure(0, weight=1)
        workspace.rowconfigure(1, weight=1)
        header = ttk.Frame(workspace, style="Workspace.TFrame")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        self.module_title = ttk.Label(header, style="Title.TLabel")
        self.module_title.pack(anchor=tk.W)
        self.modules = ttk.Notebook(workspace, style="Module.TNotebook")
        self.modules.grid(row=1, column=0, sticky="nsew")
        self._create_device_info_module()
        self._create_log(workspace)

        self.status_var = tk.StringVar(value="就绪")
        ttk.Label(workspace, textvariable=self.status_var, style="Muted.TLabel").grid(row=3, column=0, sticky="ew", pady=(6, 0))
        self._set_remote_buttons()
        self._render_peer()

    def _add_module(self, label: str, page):
        def select():
            self.modules.select(page)
            self.module_title.configure(text=label)

        self.modules.add(page, text=label)
        tab = ttk.Radiobutton(self.navigation, text=label, variable=self.module_var, value=label,
                              command=select, style="Navigation.TRadiobutton")
        tab.pack(fill=tk.X, pady=(0, 4))
        if not self.module_var.get():
            self.module_var.set(label)
            select()

    def _create_device_info_module(self):
        module = ttk.Frame(self.modules, style="Workspace.TFrame")
        self._add_module("BLE 设备信息", module)
        self.device_pages = ttk.Notebook(module, style="Page.TNotebook")
        self.device_pages.pack(fill=tk.BOTH, expand=True)
        host = ttk.Frame(self.device_pages, style="Workspace.TFrame")
        remote = ttk.Frame(self.device_pages, style="Workspace.TFrame")
        self.device_pages.add(host, text="本机适配器")
        self.device_pages.add(remote, text="周边设备")
        self.device_pages.enable_traversal()
        self._create_host_page(host)
        self._create_remote_page(remote)

    def _create_host_page(self, page):
        page.columnconfigure(0, weight=1)
        page.rowconfigure(2, weight=1)
        toolbar = ttk.Frame(page, style="Workspace.TFrame")
        toolbar.grid(row=0, column=0, sticky="ew", pady=(6, 11))
        toolbar.columnconfigure(1, weight=1)
        ttk.Label(toolbar, text="适配器", style="Muted.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 9))
        self.adapter_select = ttk.Combobox(toolbar, state="disabled", width=32)
        self.adapter_select.grid(row=0, column=1, sticky="ew", padx=(0, 10))
        self.adapter_select.bind("<<ComboboxSelected>>", lambda _event: self._render_adapter())
        self.refresh_button = ttk.Button(toolbar, text="刷新适配器", command=self.refresh_adapters, style="Primary.TButton")
        self.refresh_button.grid(row=0, column=2, sticky="e")

        summary = ttk.Frame(page, padding=(16, 11), style="Panel.TFrame")
        summary.grid(row=1, column=0, sticky="ew", pady=(0, 11))
        summary.columnconfigure(0, weight=1)
        self.adapter_name = ttk.Label(summary, style="Adapter.Panel.TLabel", text="正在检测本机适配器")
        self.adapter_name.grid(row=0, column=0, sticky="w")
        self.adapter_meta = ttk.Label(summary, style="Muted.Panel.TLabel")
        self.adapter_meta.grid(row=1, column=0, sticky="w", pady=(3, 0))
        self.adapter_state = tk.Label(summary, font=(self.family, 9, "bold"), padx=11, pady=4, borderwidth=0)
        self.adapter_state.grid(row=0, column=1, rowspan=2, sticky="e", padx=(10, 0))

        details = ttk.Frame(page, padding=(10, 7, 8, 7), style="Panel.TFrame")
        details.grid(row=2, column=0, sticky="nsew")
        bar = ttk.Frame(details, style="Panel.TFrame", borderwidth=0)
        bar.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(bar, text="适配器详情", style="Section.Panel.TLabel").pack(side=tk.LEFT, padx=(4, 0))
        self.copy_adapter_button = ttk.Button(bar, text="复制信息", style="Quiet.TButton", command=self.copy_adapter)
        self.copy_adapter_button.pack(side=tk.RIGHT, padx=(0, 3))
        self.copy_adapter_button.state(["disabled"])
        self.adapter_table = DetailTable(details, self.pixels(222), self.family)
        self.adapter_table.pack(fill=tk.BOTH, expand=True)
        self.adapter_table.show([], "正在读取 Windows 蓝牙信息…" if sys.platform == "win32" else "正在读取本机蓝牙信息…")

    def _create_remote_page(self, page):
        page.columnconfigure((0, 1), weight=1, uniform="remote")
        page.rowconfigure(1, weight=1)
        toolbar = ttk.Frame(page, style="Workspace.TFrame")
        toolbar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(6, 11))
        toolbar.columnconfigure(1, weight=1)
        ttk.Label(toolbar, text="名称或地址", style="Muted.TLabel").grid(row=0, column=0, padx=(0, 8))
        self.filter_var = tk.StringVar()
        ttk.Entry(toolbar, textvariable=self.filter_var, width=12).grid(row=0, column=1, sticky="ew")
        self.filter_var.trace_add("write", lambda *_: self._render_scan_results())
        ttk.Button(toolbar, text="清除", command=lambda: self.filter_var.set(""), style="Quiet.TButton").grid(
            row=0, column=2, padx=(6, 15))
        ttk.Label(toolbar, text="扫描时长", style="Muted.TLabel").grid(row=0, column=3, padx=(0, 6))
        self.scan_time_var = tk.StringVar(value="5")
        self.scan_time_input = ttk.Spinbox(toolbar, from_=5, to=30, textvariable=self.scan_time_var, width=4)
        self.scan_time_input.grid(row=0, column=4)
        ttk.Label(toolbar, text="秒", style="Muted.TLabel").grid(row=0, column=5, padx=(5, 11))
        self.scan_button = ttk.Button(toolbar, text="扫描设备", style="Primary.TButton", command=self.start_scan)
        self.scan_button.grid(row=0, column=6, sticky="e")

        results = ttk.Frame(page, style="Panel.TFrame", padding=(10, 8))
        results.grid(row=1, column=0, sticky="nsew", padx=(0, 6))
        result_bar = ttk.Frame(results, style="Panel.TFrame", borderwidth=0)
        result_bar.pack(fill=tk.X, pady=(0, 7))
        ttk.Label(result_bar, text="扫描结果", style="Section.Panel.TLabel").pack(side=tk.LEFT, padx=(4, 0))
        self.device_count = ttk.Label(result_bar, text="0 个设备", style="Muted.Panel.TLabel")
        self.device_count.pack(side=tk.RIGHT, padx=(0, 3))

        frame, self.device_tree = scroll_tree(results, ("name", "address", "rssi"), "headings")
        frame.pack(fill=tk.BOTH, expand=True)
        for name, label, width, anchor, stretch in (
            ("name", "设备名称", 143, tk.W, True),
            ("address", "蓝牙地址", 140, tk.W, False),
            ("rssi", "RSSI", 64, tk.CENTER, False),
        ):
            self.device_tree.heading(name, text=label, anchor=anchor)
            self.device_tree.column(name, width=self.pixels(width), minwidth=self.pixels(70 if stretch else width),
                                    anchor=anchor, stretch=stretch)
        self.device_tree.tag_configure("alternate", background="#F7FAFD")
        self.device_tree.bind("<<TreeviewSelect>>", self._select_peer)
        self.scan_empty = ttk.Label(frame, text="点击「扫描设备」搜索周边 BLE 设备", style="Muted.Panel.TLabel")
        self.scan_empty.place(relx=0.49, rely=0.53, anchor=tk.CENTER)
        actions = ttk.Frame(results, style="Panel.TFrame", borderwidth=0)
        actions.pack(fill=tk.X, pady=(7, 0))
        self.connect_button = ttk.Button(actions, text="连接", command=self.connect_device, style="Primary.TButton")
        self.connect_button.pack(side=tk.LEFT, padx=(0, 5))
        self.disconnect_button = ttk.Button(actions, text="断开", command=self.disconnect_device)
        self.disconnect_button.pack(side=tk.LEFT)

        details = ttk.Frame(page, style="Panel.TFrame", padding=(10, 8))
        details.grid(row=1, column=1, sticky="nsew", padx=(6, 0))
        detail_bar = ttk.Frame(details, style="Panel.TFrame", borderwidth=0)
        detail_bar.pack(fill=tk.X, pady=(0, 5))
        ttk.Label(detail_bar, text="设备详情", style="Section.Panel.TLabel").pack(side=tk.LEFT, padx=(4, 0))
        self.copy_peer_button = ttk.Button(detail_bar, text="复制信息", command=self.copy_peer, style="Quiet.TButton")
        self.copy_peer_button.pack(side=tk.RIGHT, padx=(0, 3))
        self.peer_summary = ttk.Label(details, text="请选择一个扫描结果", style="Muted.Panel.TLabel", anchor=tk.W)
        self.peer_summary.pack(fill=tk.X, padx=4, pady=(0, 7))
        self.peer_table = DetailTable(details, self.pixels(174), self.family)
        self.peer_table.pack(fill=tk.BOTH, expand=True)
        self.read_button = ttk.Button(details, text="读取设备信息", command=self.read_device, style="Primary.TButton")
        self.read_button.pack(anchor=tk.E, pady=(7, 0))

    def _create_log(self, workspace):
        log_panel = ttk.Frame(workspace, style="Panel.TFrame", padding=(11, 5, 8, 5))
        log_panel.grid(row=2, column=0, sticky="ew", pady=(11, 0))
        log_panel.columnconfigure(0, weight=1)
        ttk.Label(log_panel, text="运行日志", style="Section.Panel.TLabel").grid(row=0, column=0, sticky="w", padx=3)
        ttk.Button(log_panel, text="保存日志", style="Quiet.TButton", command=self.save_log).grid(
            row=0, column=1, sticky="e", padx=(0, 3))
        log_frame = ttk.Frame(log_panel, style="Panel.TFrame", borderwidth=0)
        log_frame.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(3, 0))
        log_frame.columnconfigure(0, weight=1)
        self.log = tk.Text(log_frame, font=(self.family, 9), height=4, wrap=tk.WORD, state=tk.DISABLED,
                           background="#F4F7FB", foreground=INK, padx=8, pady=5, borderwidth=0, highlightthickness=0)
        scroll = ttk.Scrollbar(log_frame, orient=tk.VERTICAL, command=self.log.yview)
        self.log.configure(yscrollcommand=scroll.set)
        self.log.grid(row=0, column=0, sticky="ew")
        scroll.grid(row=0, column=1, sticky="ns")
        for tag, color in (("time", MUTED), ("success", ACCENT_DARK), ("warning", WARNING), ("error", ERROR)):
            self.log.tag_configure(tag, foreground=color)

    def log_message(self, message: str, level: str = "info"):
        self.log.configure(state=tk.NORMAL)
        self.log.insert(tk.END, datetime.now().strftime("%H:%M:%S") + "   ", "time")
        self.log.insert(tk.END, message + "\n", level)
        if int(self.log.index("end-1c").split(".")[0]) > 1200:
            self.log.delete("1.0", "201.0")
        self.log.see(tk.END)
        self.log.configure(state=tk.DISABLED)

    def _report_status(self, message: str, level: str = "info"):
        self.status_var.set(message)
        self.log_message(message, level)

    def save_log(self):
        filename = filedialog.asksaveasfilename(parent=self.root, title="保存运行日志", defaultextension=".txt",
                                                initialfile=datetime.now().strftime("BLE-Toolbox-%Y%m%d-%H%M%S.txt"),
                                                filetypes=[("文本文件", "*.txt"), ("所有文件", "*.*")])
        if filename:
            try:
                Path(filename).write_text(self.log.get("1.0", "end-1c"), encoding="utf-8")
                self._report_status(f"日志已保存 · {Path(filename).name}", "success")
            except OSError as error:
                self._report_status(f"保存日志失败 · {error}", "error")

    def _poll_events(self):
        if self.closing:
            return
        try:
            while True:
                callback, args = self.worker.events.get_nowait()
                callback(*args)
        except queue.Empty:
            pass
        finally:
            self.root.after(40, self._poll_events)

    def _request(self, coroutine, success, failure):
        def completed(future):
            try:
                result = future.result()
            except (TimeoutError, asyncio.TimeoutError):
                failure("操作超时")
            except Exception as error:
                failure(str(error) or type(error).__name__)
            else:
                success(result)

        self.worker.submit(coroutine, completed)

    def _selected_adapter(self) -> AdapterInfo | None:
        index = self.adapter_select.current()
        return self.adapters[index] if 0 <= index < len(self.adapters) else None

    def refresh_adapters(self):
        if self.host_busy or self.closing:
            return
        self.host_busy = True
        previous = self._selected_adapter()
        self.refresh_button.state(["disabled"])
        self.refresh_button.configure(text="正在刷新…")
        self.adapter_select.state(["disabled"])
        self._report_status("正在读取本机蓝牙适配器")

        def success(adapters):
            self.adapters = adapters
            name_count = Counter(adapter.name for adapter in adapters)
            names = []
            for adapter in adapters:
                name = adapter.name
                if name_count[name] > 1:
                    name += f"  ·  {adapter.address or adapter.key}"
                if adapter.is_default:
                    name += "（默认）"
                names.append(name)
            self.adapter_select.configure(values=names)
            if adapters:
                index = next((i for i, adapter in enumerate(adapters) if previous and adapter.key == previous.key), 0)
                self.adapter_select.current(index)
            else:
                self.adapter_select.set("")
            self._finish_host_refresh()
            self._render_adapter()
            message = f"本机适配器读取完成 · {len(adapters)} 个适配器" if adapters else "未发现本机蓝牙适配器"
            self._report_status(message, "success" if adapters else "warning")

        def failure(error):
            self.adapters = []
            self.adapter_select.configure(values=[])
            self.adapter_select.set("")
            self._finish_host_refresh()
            self._render_adapter(error=error)
            self._report_status(f"读取本机适配器失败 · {error}", "error")

        self._request(read_host_adapters(), success, failure)

    def _finish_host_refresh(self):
        self.host_busy = False
        self.refresh_button.state(["!disabled"])
        self.refresh_button.configure(text="刷新适配器")
        self.adapter_select.configure(state="readonly" if self.adapters else "disabled")

    def _render_adapter(self, error=None):
        adapter = self._selected_adapter()
        self.copy_adapter_button.state(["!disabled"] if adapter else ["disabled"])
        if not adapter:
            heading = "本机适配器读取失败" if error else "未发现蓝牙适配器"
            self.adapter_name.configure(text=heading)
            self.adapter_meta.configure(text="可在运行日志中查看错误详情。" if error else "连接适配器并确认系统已加载蓝牙驱动。")
            self.adapter_state.configure(text="读取失败" if error else "无设备", background="#F0F3F7", foreground=MUTED)
            self.adapter_table.show([], "刷新后在此查看控制器、蓝牙能力和驱动信息")
            return

        self.adapter_name.configure(text=adapter.name)
        metadata = [adapter.address or "地址未提供", adapter.version or "控制器版本未提供"]
        if adapter.is_default:
            metadata.append("系统默认")
        self.adapter_meta.configure(text="   ·   ".join(metadata))
        good = adapter.state in {"已开启", "已启动"}
        self.adapter_state.configure(text=adapter.state, background=ACCENT_LIGHT if good else "#F7EEE1",
                                     foreground=ACCENT_DARK if good else WARNING)
        self.adapter_table.show(adapter.details)

    def copy_adapter(self):
        adapter = self._selected_adapter()
        if adapter:
            self._copy_report([adapter.name, f"蓝牙地址  {adapter.address or UNAVAILABLE}",
                               f"适配器状态  {adapter.state}", "", *detail_text(adapter.details)])

    def _render_scan_results(self):
        query = self.filter_var.get().strip().casefold()
        address_query = query.replace(":", "").replace("-", "")
        self.device_tree.delete(*self.device_tree.get_children())
        rendered = 0
        for peer in self.devices.values():
            address = peer.address.casefold()
            matches_name = query in peer.name.casefold() or query in (peer.device.name or "").casefold()
            matches_address = query in address or (address_query and address_query in address.replace(":", ""))
            if not (matches_name or matches_address):
                continue
            self.device_tree.insert("", tk.END, iid=peer.address, values=(peer.name, peer.address, f"{peer.rssi} dBm"),
                                    tags=("alternate",) if rendered % 2 else ())
            rendered += 1

        total = len(self.devices)
        self.device_count.configure(text=f"{rendered}/{total} 个设备" if rendered != total else f"{total} 个设备")
        self.scan_empty.place_forget()
        if not rendered:
            if self.remote_busy == "scan":
                empty_message = "正在扫描周边设备…"
            elif total:
                empty_message = "没有匹配的设备"
            elif self.has_scanned:
                empty_message = "未扫描到广播中的 BLE 设备"
            else:
                empty_message = "点击「扫描设备」搜索周边 BLE 设备"
            self.scan_empty.configure(text=empty_message)
            self.scan_empty.place(relx=0.49, rely=0.53, anchor=tk.CENTER)
        if self.selected_address is not None and self.device_tree.exists(self.selected_address):
            self.device_tree.selection_set(self.selected_address)
        else:
            self.selected_address = None
        self._render_peer()
        self._set_remote_buttons()

    def _select_peer(self, _event):
        selection = self.device_tree.selection()
        address = selection[0] if selection else None
        if self.selected_address != address:
            self.selected_address = address
            self._render_peer()
            self._set_remote_buttons()

    def _peer_context(self):
        peer = self.connected_peer or self.devices.get(self.selected_address)
        if not peer:
            return None, []
        adv = peer.advertisement_details()
        report = self.reports.get(peer.address)
        if report:
            adv.expanded = False
            return peer, [*report, adv]
        return peer, [adv]

    def _render_peer(self):
        peer, details = self._peer_context()
        self.copy_peer_button.state(["!disabled"] if peer else ["disabled"])
        if peer:
            status = ""
            if self.connected_peer:
                status = "已连接 · "
            elif peer.address in self.reports:
                status = "上次连接 · "
            self.peer_summary.configure(text=f"{status}{peer.name}  ·  {peer.address}")
            self.peer_table.show(details)
        else:
            self.peer_summary.configure(text="请选择一个扫描结果")
            self.peer_table.show([], "选择设备后查看广播数据")

    def _set_remote_buttons(self):
        idle = self.remote_busy is None
        self.scan_button.state(["!disabled"] if idle else ["disabled"])
        self.scan_button.configure(text="扫描中…" if self.remote_busy == "scan" else "扫描设备")
        self.connect_button.state(["!disabled"] if idle and not self.connected_peer and self.selected_address else ["disabled"])
        self.disconnect_button.state(["!disabled"] if idle and self.connected_peer else ["disabled"])
        self.read_button.state(["!disabled"] if idle and self.connected_peer else ["disabled"])

    def _set_remote_busy(self, action=None):
        self.remote_busy = action
        self._set_remote_buttons()

    def _remote_failure(self, action: str, error: str):
        self._set_remote_busy()
        self._render_scan_results()
        self._report_status(f"{action}失败 · {error}", "error")

    def start_scan(self):
        if self.remote_busy:
            return
        try:
            seconds = int(self.scan_time_var.get())
        except ValueError:
            seconds = 0
        if not 5 <= seconds <= 30:
            self._report_status("扫描时长请输入 5–30 秒之间的整数", "warning")
            self.scan_time_input.focus_set()
            return
        self._set_remote_busy("scan")
        self._render_scan_results()
        self._report_status(f"正在扫描周边设备 · {seconds} 秒")

        def complete(peers):
            self.devices = {peer.address: peer for peer in peers}
            self.has_scanned = True
            active = self.connected_peer.address if self.connected_peer else None
            self.reports = {address: report for address, report in self.reports.items() if address == active}
            self._set_remote_busy()
            self._render_scan_results()
            self._report_status(f"扫描完成 · 发现 {len(peers)} 个 BLE 设备", "success")

        self._request(scan_peripherals(seconds), complete, lambda error: self._remote_failure("扫描", error))

    def connect_device(self):
        peer = self.devices.get(self.selected_address)
        if not peer or self.remote_busy or self.connected_peer:
            return
        self._set_remote_busy("connect")
        token = self.connection_token = object()
        self._report_status(f"正在连接 · {peer.name} · {peer.address}")

        def complete(_result):
            self._set_remote_busy()
            if self.connection_token is not token:
                self._report_status(f"设备连接已断开 · {peer.name}", "warning")
                return
            self.connected_peer = peer
            self.reports.pop(peer.address, None)
            self._set_remote_buttons()
            self._render_peer()
            self._report_status(f"已连接 · {peer.name} · {peer.address}", "success")

        def failure(error):
            self.connection_token = None
            self._remote_failure("连接", error)

        self._request(self.session.connect(peer, lambda: self.worker.post(self._device_disconnected, token)), complete, failure)

    def _device_disconnected(self, token):
        if self.connection_token is not token:
            return
        peer = self.connected_peer
        self.connection_token = self.connected_peer = None
        self._set_remote_buttons()
        self._render_peer()
        if peer and self.remote_busy != "disconnect":
            self._report_status(f"设备连接已断开 · {peer.name}", "warning")

    def disconnect_device(self):
        if not self.connected_peer or self.remote_busy:
            return
        peer = self.connected_peer
        self._set_remote_busy("disconnect")
        self._report_status(f"正在断开 · {peer.name}")

        def complete(_result):
            self.connection_token = self.connected_peer = None
            self._set_remote_busy()
            self._render_peer()
            self._report_status(f"连接已断开 · {peer.name}", "success")

        self._request(self.session.disconnect(), complete, lambda error: self._remote_failure("断开", error))

    def read_device(self):
        if not self.connected_peer or self.remote_busy:
            return
        peer = self.connected_peer
        self._set_remote_busy("read")
        self._report_status(f"正在读取设备信息 · {peer.name}")

        def complete(details):
            self.reports[peer.address] = details
            self._set_remote_busy()
            self._render_peer()
            self._report_status(f"设备信息读取完成 · {peer.name}", "success")
            for line in detail_text(details):
                self.log_message(line)

        self._request(self.session.read(), complete, lambda error: self._remote_failure("读取设备信息", error))

    def copy_peer(self):
        peer, details = self._peer_context()
        if peer:
            self._copy_report([peer.name, f"蓝牙地址  {peer.address}", "", *detail_text(details)])

    def _copy_report(self, lines: list[str]):
        self.root.clipboard_clear()
        self.root.clipboard_append("\n".join(lines))
        self.status_var.set("信息已复制到剪贴板")

    def close(self):
        if self.closing:
            return
        self.closing = True
        self.root.withdraw()
        self.worker.close(self.session)

        def wait_for_worker(remaining=180):
            if self.worker.thread.is_alive() and remaining:
                self.root.after(50, wait_for_worker, remaining - 1)
            else:
                self.root.destroy()

        wait_for_worker()


def main():
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.SetProcessDPIAware()
    root = tk.Tk()
    BLELMPToolGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
