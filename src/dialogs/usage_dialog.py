import tkinter as tk
from tkinter import ttk

from ..constants import (
    BG_PRIMARY, BG_SECONDARY, BG_SURFACE,
    TEXT_PRIMARY, TEXT_SECONDARY, ACCENT, GREEN, BORDER,
)
from ..usage_history import get_usage_summary
from ..ui.bandwidth_chart import UsageBarChart

_REFRESH_MS = 2000  # live-refresh interval


def _fmt(n):
    if n < 1024:
        return f"{n} B"
    if n < 1024 ** 2:
        return f"{n / 1024:.1f} KB"
    if n < 1024 ** 3:
        return f"{n / (1024 ** 2):.1f} MB"
    return f"{n / (1024 ** 3):.2f} GB"


def _populate_tree(tree, history):
    """Fill the treeview with usage data, preserving open-state."""
    # Remember which nodes were open
    open_set = set()
    for iid in tree.get_children():
        _collect_open(tree, iid, '', open_set)

    # Clear
    for iid in tree.get_children():
        tree.delete(iid)

    if not history:
        tree.insert('', 'end', text="No usage data recorded yet.",
                     values=('', '', ''))
        return

    # ── Aggregate: Daily & Hourly Totals ──
    daily_agg = {}
    hourly_agg = {}
    grand_rx = grand_tx = 0

    for days in history.values():
        for date_str, hours in days.items():
            for hour_str, hd in hours.items():
                rx = hd.get('rx', 0)
                tx = hd.get('tx', 0)
                grand_rx += rx
                grand_tx += tx
                d = daily_agg.setdefault(date_str, {'rx': 0, 'tx': 0})
                d['rx'] += rx
                d['tx'] += tx
                h = hourly_agg.setdefault(int(hour_str),
                                          {'rx': 0, 'tx': 0})
                h['rx'] += rx
                h['tx'] += tx

    daily_id = tree.insert(
        '', 'end', text='\u2211  Daily Totals',
        values=(_fmt(grand_rx), _fmt(grand_tx),
                _fmt(grand_rx + grand_tx)),
        open=('\u2211  Daily Totals' in open_set))
    for date_str in sorted(daily_agg.keys(), reverse=True):
        d = daily_agg[date_str]
        tree.insert(daily_id, 'end', text=date_str,
                    values=(_fmt(d['rx']), _fmt(d['tx']),
                            _fmt(d['rx'] + d['tx'])))

    hourly_id = tree.insert(
        '', 'end', text='\u2211  Hourly Totals',
        values=(_fmt(grand_rx), _fmt(grand_tx),
                _fmt(grand_rx + grand_tx)),
        open=('\u2211  Hourly Totals' in open_set))
    for hour_int in sorted(hourly_agg.keys()):
        h = hourly_agg[hour_int]
        tree.insert(hourly_id, 'end',
                    text=f"{hour_int:02d}:00",
                    values=(_fmt(h['rx']), _fmt(h['tx']),
                            _fmt(h['rx'] + h['tx'])))

    # ── Separator ──
    tree.insert('', 'end', text='\u2500' * 40,
                 values=('', '', ''))

    # ── Per-Config Breakdown ──
    for config_name in sorted(history.keys()):
        days = history[config_name]
        cfg_rx = cfg_tx = 0
        for day_data in days.values():
            for hour_data in day_data.values():
                cfg_rx += hour_data.get('rx', 0)
                cfg_tx += hour_data.get('tx', 0)
        cfg_id = tree.insert(
            '', 'end', text=config_name,
            values=(_fmt(cfg_rx), _fmt(cfg_tx),
                    _fmt(cfg_rx + cfg_tx)),
            open=(config_name in open_set))

        for date_str in sorted(days.keys(), reverse=True):
            hours = days[date_str]
            day_rx = day_tx = 0
            for hour_data in hours.values():
                day_rx += hour_data.get('rx', 0)
                day_tx += hour_data.get('tx', 0)
            day_path = f"{config_name}/{date_str}"
            day_id = tree.insert(
                cfg_id, 'end', text=date_str,
                values=(_fmt(day_rx), _fmt(day_tx),
                        _fmt(day_rx + day_tx)),
                open=(day_path in open_set))

            for hour_str in sorted(hours.keys(), key=int):
                hd = hours[hour_str]
                rx = hd.get('rx', 0)
                tx = hd.get('tx', 0)
                tree.insert(
                    day_id, 'end',
                    text=f"{int(hour_str):02d}:00",
                    values=(_fmt(rx), _fmt(tx), _fmt(rx + tx)))


def _collect_open(tree, iid, prefix, open_set):
    """Recursively collect text paths of open nodes."""
    text = tree.item(iid, 'text')
    path = f"{prefix}/{text}" if prefix else text
    if tree.item(iid, 'open'):
        open_set.add(path if not prefix else path)
        # For top-level, just store text; for nested, store parent/text
        open_set.add(text)
    for child in tree.get_children(iid):
        _collect_open(tree, child, path, open_set)


def _extract_chart_data(history):
    """Extract daily and hourly aggregates for charts.

    Returns (daily_data, hourly_data) where each is a list of
    (label, rx_bytes, tx_bytes) sorted appropriately.
    """
    daily_agg = {}
    hourly_agg = {}

    for days in history.values():
        for date_str, hours in days.items():
            for hour_str, hd in hours.items():
                rx = hd.get('rx', 0)
                tx = hd.get('tx', 0)
                d = daily_agg.setdefault(date_str, {'rx': 0, 'tx': 0})
                d['rx'] += rx
                d['tx'] += tx
                h = hourly_agg.setdefault(int(hour_str), {'rx': 0, 'tx': 0})
                h['rx'] += rx
                h['tx'] += tx

    # Daily: last 7 days, newest first then reversed for chart
    daily_sorted = sorted(daily_agg.keys(), reverse=True)[:7]
    daily_data = [(d[-5:], daily_agg[d]['rx'], daily_agg[d]['tx'])
                  for d in reversed(daily_sorted)]

    # Hourly: all 24 hours
    hourly_data = [(f"{h:02d}:00", hourly_agg.get(h, {}).get('rx', 0),
                    hourly_agg.get(h, {}).get('tx', 0))
                   for h in range(24) if h in hourly_agg]

    return daily_data, hourly_data


def open_usage_dialog(root):
    """Open a modal dialog showing per-config bandwidth usage history.

    The dialog refreshes its data every few seconds while open.
    """
    dlg = tk.Toplevel(root)
    dlg.title("Usage History")
    dlg.geometry("900x700")
    dlg.configure(bg=BG_PRIMARY)
    dlg.transient(root)
    dlg.grab_set()
    dlg.update_idletasks()
    x = root.winfo_x() + (root.winfo_width() - 900) // 2
    y = root.winfo_y() + (root.winfo_height() - 700) // 2
    dlg.geometry(f"+{x}+{y}")
    dlg.minsize(600, 500)

    # Header
    hdr = tk.Frame(dlg, bg=BG_SECONDARY)
    hdr.pack(fill=tk.X, padx=10, pady=(10, 0))
    tk.Label(hdr, text="Bandwidth Usage History",
             font=("Segoe UI", 12, "bold"),
             fg=TEXT_PRIMARY, bg=BG_SECONDARY).pack(
                 side=tk.LEFT, padx=8, pady=6)

    live_label = tk.Label(hdr, text="\u25CF live", font=("Segoe UI", 8),
                          fg=GREEN, bg=BG_SECONDARY)
    live_label.pack(side=tk.LEFT, padx=(6, 0), pady=6)

    # ── Charts Row ──
    charts_frame = tk.Frame(dlg, bg=BG_PRIMARY)
    charts_frame.pack(fill=tk.X, padx=10, pady=(10, 0))
    charts_frame.columnconfigure(0, weight=1)
    charts_frame.columnconfigure(1, weight=1)

    daily_chart = UsageBarChart(charts_frame, title="Daily Totals (Last 7 Days)")
    daily_chart.grid(row=0, column=0, sticky='nsew', padx=(0, 5))

    hourly_chart = UsageBarChart(charts_frame, title="Hourly Totals")
    hourly_chart.grid(row=0, column=1, sticky='nsew', padx=(5, 0))

    # Treeview
    tree_frame = tk.Frame(dlg, bg=BG_PRIMARY)
    tree_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

    scroll = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL)
    scroll.pack(side=tk.RIGHT, fill=tk.Y)

    tree = ttk.Treeview(tree_frame, style="Server.Treeview",
                        yscrollcommand=scroll.set)
    tree.pack(fill=tk.BOTH, expand=True)
    scroll.config(command=tree.yview)

    tree['columns'] = ('rx', 'tx', 'total')
    tree.heading('#0', text='Config / Date / Hour', anchor='w')
    tree.heading('rx', text='Download', anchor='e')
    tree.heading('tx', text='Upload', anchor='e')
    tree.heading('total', text='Total', anchor='e')

    tree.column('#0', width=220, minwidth=150)
    tree.column('rx', width=100, minwidth=80, anchor='e')
    tree.column('tx', width=100, minwidth=80, anchor='e')
    tree.column('total', width=100, minwidth=80, anchor='e')

    # Initial populate
    history = get_usage_summary()
    _populate_tree(tree, history)
    daily_data, hourly_data = _extract_chart_data(history)
    daily_chart.set_data(daily_data)
    hourly_chart.set_data(hourly_data)

    # Live refresh loop
    _after_id = [None]

    def _refresh():
        if not dlg.winfo_exists():
            return
        history = get_usage_summary()
        _populate_tree(tree, history)
        daily_data, hourly_data = _extract_chart_data(history)
        daily_chart.set_data(daily_data)
        hourly_chart.set_data(hourly_data)
        _after_id[0] = dlg.after(_REFRESH_MS, _refresh)

    _after_id[0] = dlg.after(_REFRESH_MS, _refresh)

    def _on_close():
        if _after_id[0]:
            dlg.after_cancel(_after_id[0])
        dlg.destroy()

    dlg.protocol("WM_DELETE_WINDOW", _on_close)
