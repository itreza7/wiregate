import re
import tkinter as tk
from tkinter import ttk

from ..constants import (
    BG_PRIMARY, BG_SECONDARY, RED, TEXT_SECONDARY, ACCENT,
    GREEN, YELLOW,
)
from .bandwidth_chart import BandwidthChart


def build_main_window(root, callbacks):
    """Build all main window widgets.

    Args:
        root: The Tk root window.
        callbacks: Dict mapping action names to callables.

    Returns:
        Dict of widget references needed by the App controller.
    """
    # ── Menu Bar ──
    menubar = tk.Menu(root, tearoff=False)
    root.config(menu=menubar)

    server_menu = tk.Menu(menubar, tearoff=False)
    menubar.add_cascade(label="Server", menu=server_menu)
    server_menu.add_command(label="Refresh Configs",
                            command=callbacks["refresh"],
                            accelerator="Ctrl+R")
    server_menu.add_command(label="Edit Config\u2026",
                            command=callbacks["edit_config"])
    server_menu.add_separator()
    server_menu.add_command(label="Test Latency",
                            command=callbacks["test_latency"])
    server_menu.add_command(label="Speed Test",
                            command=callbacks["test_speed_all"])
    server_menu.add_command(label="Fetch Info",
                            command=callbacks["fetch_info"])
    server_menu.add_separator()
    server_menu.add_command(label="Fastest Server",
                            command=callbacks["fastest_server"])
    server_menu.add_command(label="Best Server",
                            command=callbacks["best_server"])

    proxy_menu = tk.Menu(menubar, tearoff=False)
    menubar.add_cascade(label="Proxy", menu=proxy_menu)
    proxy_menu.add_command(label="Start Proxy",
                           command=callbacks["start"],
                           accelerator="Ctrl+S")
    proxy_menu.add_command(label="Stop Proxy",
                           command=callbacks["stop"],
                           accelerator="Ctrl+Q")
    proxy_menu.add_separator()
    proxy_menu.add_command(label="Free Ports",
                           command=callbacks["free_ports"])

    tools_menu = tk.Menu(menubar, tearoff=False)
    menubar.add_cascade(label="Tools", menu=tools_menu)
    tools_menu.add_command(label="Logs\u2026",
                           command=callbacks["open_logs"])
    tools_menu.add_command(label="Usage History\u2026",
                           command=callbacks["open_usage"])
    tools_menu.add_separator()
    tools_menu.add_command(label="Settings\u2026",
                           command=callbacks["open_settings"],
                           accelerator="Ctrl+,")

    # Exit as separate menu item
    menubar.add_command(label="Exit", command=callbacks["exit_app"])

    # ── Main Container (grid-based for proportional sizing) ──
    main = ttk.Frame(root, style="TFrame")
    main.pack(fill=tk.BOTH, expand=True, padx=16, pady=12)
    main.rowconfigure(0, weight=0)  # header
    main.rowconfigure(1, weight=0)  # separator
    main.rowconfigure(2, weight=5)  # server table  (50%)
    main.rowconfigure(3, weight=0)  # action buttons
    main.rowconfigure(4, weight=5)  # bandwidth chart (50%)
    main.columnconfigure(0, weight=1)

    # ── Header Row ──
    header_frame = ttk.Frame(main, style="TFrame")
    header_frame.grid(row=0, column=0, sticky='ew')

    ttk.Label(header_frame, text="WireGate",
              style="Header.TLabel").pack(side=tk.LEFT)

    status_frame = ttk.Frame(header_frame, style="TFrame")
    status_frame.pack(side=tk.RIGHT)

    ip_label = tk.Label(status_frame, text="", font=("Segoe UI", 9),
                        fg=TEXT_SECONDARY, bg=BG_PRIMARY)
    ip_label.pack(side=tk.RIGHT, padx=(8, 0))

    timer_label = tk.Label(status_frame, text="",
                           font=("Cascadia Mono", 10, "bold"),
                           fg=TEXT_SECONDARY, bg=BG_PRIMARY)
    timer_label.pack(side=tk.RIGHT, padx=(8, 0))

    status_text = tk.Label(status_frame, text="Stopped",
                           font=("Segoe UI", 10, "bold"), fg=RED,
                           bg=BG_PRIMARY)
    status_text.pack(side=tk.RIGHT)

    status_dot = tk.Label(status_frame, text="\u25CF",
                          font=("Segoe UI", 14), fg=RED, bg=BG_PRIMARY)
    status_dot.pack(side=tk.RIGHT, padx=(0, 4))

    # ── Separator ──
    sep = ttk.Separator(main, orient=tk.HORIZONTAL)
    sep.grid(row=1, column=0, sticky='ew', pady=(10, 10))

    # ── Server Table Card ──
    table_card = ttk.Frame(main, style="Card.TFrame", padding=10)
    table_card.grid(row=2, column=0, sticky='nsew')

    table_top = ttk.Frame(table_card, style="Card.TFrame")
    table_top.pack(fill=tk.X)

    ttk.Label(table_top, text="Servers", style="Card.TLabel",
              font=("Segoe UI", 11, "bold")).pack(side=tk.LEFT)

    # Inline quick-action buttons
    refresh_btn = ttk.Button(table_top, text="\u21BB  Refresh",
                             style="Small.TButton",
                             command=callbacks["refresh"],
                             cursor="hand2")
    refresh_btn.pack(side=tk.RIGHT)

    free_btn = ttk.Button(table_top, text="Free Ports",
                          style="Small.TButton",
                          command=callbacks["free_ports"],
                          cursor="hand2")
    free_btn.pack(side=tk.RIGHT, padx=(0, 6))

    # ── Treeview Table ──
    columns = ('action', 'config', 'endpoint', 'ip', 'country', 'city',
               'latency', 'real_ping', 'speed')
    table_frame = ttk.Frame(table_card, style="Card.TFrame")
    table_frame.pack(fill=tk.BOTH, expand=True, pady=(8, 0))

    table_scroll = ttk.Scrollbar(table_frame, orient=tk.VERTICAL,
                                 style="Table.Vertical.TScrollbar")
    table_scroll.pack(side=tk.RIGHT, fill=tk.Y)

    server_table = ttk.Treeview(
        table_frame, columns=columns, show='headings',
        selectmode='browse', style="Server.Treeview",
        yscrollcommand=table_scroll.set)
    server_table.pack(fill=tk.BOTH, expand=True)
    table_scroll.config(command=server_table.yview)

    # Column sort state: {col: bool} — True = ascending next click
    _sort_state = {}

    _col_labels = {
        'config': 'Config', 'endpoint': 'Endpoint', 'ip': 'IP',
        'country': 'Country', 'city': 'City',
        'latency': 'Ping', 'real_ping': 'Real Ping', 'speed': 'Speed',
    }

    def _sort_by(col):
        ascending = _sort_state.get(col, True)
        rows = []
        for iid in server_table.get_children():
            val = server_table.set(iid, col)
            rows.append((val, iid))

        if col in ('latency', 'real_ping', 'speed'):
            def _num_key(item):
                s = item[0]
                try:
                    return float(re.sub(r'[^\d.]', '', s))
                except (ValueError, TypeError):
                    return float('inf')
            rows.sort(key=_num_key, reverse=not ascending)
        else:
            rows.sort(key=lambda x: x[0].lower(), reverse=not ascending)

        for idx, (_, iid) in enumerate(rows):
            server_table.move(iid, '', idx)

        _sort_state[col] = not ascending
        arrow = ' \u25B2' if ascending else ' \u25BC'
        for c, lbl in _col_labels.items():
            server_table.heading(
                c, text=lbl + (arrow if c == col else ''))

    # Column definitions
    server_table.heading('action', text='', anchor='center')
    server_table.heading('config', text='Config', anchor='w',
                         command=lambda: _sort_by('config'))
    server_table.heading('endpoint', text='Endpoint', anchor='w',
                         command=lambda: _sort_by('endpoint'))
    server_table.heading('ip', text='IP', anchor='w',
                         command=lambda: _sort_by('ip'))
    server_table.heading('country', text='Country', anchor='w',
                         command=lambda: _sort_by('country'))
    server_table.heading('city', text='City', anchor='w',
                         command=lambda: _sort_by('city'))
    server_table.heading('latency', text='Ping', anchor='w',
                         command=lambda: _sort_by('latency'))
    server_table.heading('real_ping', text='Real Ping', anchor='w',
                         command=lambda: _sort_by('real_ping'))
    server_table.heading('speed', text='Speed', anchor='w',
                         command=lambda: _sort_by('speed'))

    server_table.column('action', width=30, minwidth=30, stretch=False,
                         anchor='center')
    server_table.column('config', width=90, minwidth=70)
    server_table.column('endpoint', width=130, minwidth=80)
    server_table.column('ip', width=110, minwidth=80)
    server_table.column('country', width=80, minwidth=60)
    server_table.column('city', width=80, minwidth=60)
    server_table.column('latency', width=60, minwidth=50)
    server_table.column('real_ping', width=80, minwidth=60)
    server_table.column('speed', width=70, minwidth=50)

    # Tag colours for latency indicators
    server_table.tag_configure('good', foreground=GREEN)
    server_table.tag_configure('medium', foreground=YELLOW)
    server_table.tag_configure('bad', foreground=RED)

    # Click handler for action column (per-row refresh icon)
    def _on_table_click(event):
        region = server_table.identify_region(event.x, event.y)
        if region != 'cell':
            return
        col = server_table.identify_column(event.x)
        if col == '#1':  # action column
            row_id = server_table.identify_row(event.y)
            if row_id:
                config = server_table.set(row_id, 'config')
                if config:
                    callbacks['refresh_single'](config)

    server_table.bind('<Button-1>', _on_table_click)

    def _on_table_motion(event):
        region = server_table.identify_region(event.x, event.y)
        col = server_table.identify_column(event.x)
        if region == 'cell' and col == '#1':
            server_table.configure(cursor='hand2')
        else:
            server_table.configure(cursor='')

    server_table.bind('<Motion>', _on_table_motion)

    # ── Action Buttons ──
    btn_frame = ttk.Frame(main, style="TFrame")
    btn_frame.grid(row=3, column=0, sticky='ew', pady=(10, 0))

    start_btn = ttk.Button(btn_frame, text="\u25B6  Start Proxy",
                           style="Accent.TButton",
                           command=callbacks["start"],
                           cursor="hand2")
    start_btn.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 6))

    ttk.Button(btn_frame, text="\u25A0  Stop Proxy",
               style="Secondary.TButton",
               command=callbacks["stop"],
               cursor="hand2").pack(
                   side=tk.LEFT, expand=True, fill=tk.X, padx=(6, 0))

    # ── Bandwidth Chart ──
    bandwidth_chart = BandwidthChart(main)
    # Store grid options for show/hide
    bandwidth_chart._grid_opts = {
        'row': 4, 'column': 0, 'sticky': 'nsew', 'pady': (10, 0)}

    return {
        "server_table": server_table,
        "status_dot": status_dot,
        "status_text": status_text,
        "timer_label": timer_label,
        "ip_label": ip_label,
        "bandwidth_chart": bandwidth_chart,
        "start_btn": start_btn,
        "refresh_btn": refresh_btn,
        "free_btn": free_btn,
    }
