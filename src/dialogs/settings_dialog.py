import tkinter as tk
from tkinter import ttk, messagebox

from ..constants import BG_PRIMARY, BG_SURFACE, ACCENT, TEXT_PRIMARY
from ..settings import save_settings
from ..utils import manage_startup
from ..tray import HAS_TRAY


def open_settings_dialog(root, settings):
    dlg = tk.Toplevel(root)
    dlg.title("Settings")
    dlg.geometry("420x600")
    dlg.configure(bg=BG_PRIMARY)
    dlg.transient(root)
    dlg.grab_set()
    dlg.resizable(False, True)
    dlg.update_idletasks()
    x = root.winfo_x() + (root.winfo_width() - 420) // 2
    y = root.winfo_y() + (root.winfo_height() - 600) // 2
    dlg.geometry(f"+{x}+{y}")

    # Scrollable canvas
    canvas = tk.Canvas(dlg, bg=BG_PRIMARY, highlightthickness=0)
    scrollbar = ttk.Scrollbar(dlg, orient=tk.VERTICAL, command=canvas.yview)
    inner = tk.Frame(canvas, bg=BG_PRIMARY)
    inner.bind("<Configure>",
               lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.create_window((0, 0), window=inner, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)
    canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    def _on_mousewheel(event):
        canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
    canvas.bind_all("<MouseWheel>", _on_mousewheel)
    dlg.bind("<Destroy>", lambda e: canvas.unbind_all("<MouseWheel>"))

    pad = {"padx": 16, "pady": (10, 0)}
    entry_opts = dict(bg=BG_SURFACE, fg=TEXT_PRIMARY,
                      insertbackground=TEXT_PRIMARY, font=("Segoe UI", 10),
                      relief=tk.FLAT, bd=6)
    cb_opts = dict(bg=BG_PRIMARY, fg=TEXT_PRIMARY, selectcolor=BG_SURFACE,
                   activebackground=BG_PRIMARY, activeforeground=TEXT_PRIMARY,
                   font=("Segoe UI", 10))

    tk.Label(inner, text="Settings", font=("Segoe UI", 14, "bold"),
             bg=BG_PRIMARY, fg=TEXT_PRIMARY).pack(pady=(16, 4))

    # ── Proxy ──
    tk.Label(inner, text="\u2500\u2500  Proxy", font=("Segoe UI", 10, "bold"),
             bg=BG_PRIMARY, fg=ACCENT).pack(anchor='w', **pad)

    tk.Label(inner, text="SOCKS5 Port:", bg=BG_PRIMARY, fg=TEXT_PRIMARY,
             font=("Segoe UI", 10)).pack(anchor='w', **pad)
    socks_var = tk.StringVar(value=str(settings.get("socks_port", 20080)))
    tk.Entry(inner, textvariable=socks_var, **entry_opts).pack(
        fill=tk.X, padx=16, pady=(4, 0))

    http_var = tk.BooleanVar(value=settings.get("http_enabled", False))
    tk.Checkbutton(inner, text="Enable HTTP Proxy", variable=http_var,
                   **cb_opts).pack(anchor='w', **pad)

    tk.Label(inner, text="HTTP Port:", bg=BG_PRIMARY, fg=TEXT_PRIMARY,
             font=("Segoe UI", 10)).pack(anchor='w', **pad)
    http_port_var = tk.StringVar(value=str(settings.get("http_port", 20081)))
    tk.Entry(inner, textvariable=http_port_var, **entry_opts).pack(
        fill=tk.X, padx=16, pady=(4, 0))

    # ── Connection ──
    tk.Label(inner, text="\u2500\u2500  Connection", font=("Segoe UI", 10, "bold"),
             bg=BG_PRIMARY, fg=ACCENT).pack(anchor='w', padx=16, pady=(16, 0))

    auto_conn_var = tk.BooleanVar(value=settings.get("auto_connect", False))
    tk.Checkbutton(inner, text="Auto-connect on launch",
                   variable=auto_conn_var, **cb_opts).pack(anchor='w', **pad)

    auto_recon_var = tk.BooleanVar(value=settings.get("auto_reconnect", True))
    tk.Checkbutton(inner, text="Auto-reconnect on disconnect",
                   variable=auto_recon_var, **cb_opts).pack(anchor='w', **pad)

    auto_free_var = tk.BooleanVar(value=settings.get("auto_free_ports", False))
    tk.Checkbutton(inner, text="Auto-free ports before starting proxy",
                   variable=auto_free_var, **cb_opts).pack(anchor='w', **pad)

    tk.Label(inner, text="Reconnect Max Retries:", bg=BG_PRIMARY, fg=TEXT_PRIMARY,
             font=("Segoe UI", 10)).pack(anchor='w', **pad)
    recon_retries_var = tk.StringVar(
        value=str(settings.get("reconnect_max_retries", 5)))
    tk.Entry(inner, textvariable=recon_retries_var, **entry_opts).pack(
        fill=tk.X, padx=16, pady=(4, 0))

    tk.Label(inner, text="Reconnect Delay (seconds):", bg=BG_PRIMARY,
             fg=TEXT_PRIMARY, font=("Segoe UI", 10)).pack(anchor='w', **pad)
    recon_delay_var = tk.StringVar(
        value=str(settings.get("reconnect_delay", 3)))
    tk.Entry(inner, textvariable=recon_delay_var, **entry_opts).pack(
        fill=tk.X, padx=16, pady=(4, 0))

    # ── Testing ──
    tk.Label(inner, text="\u2500\u2500  Testing", font=("Segoe UI", 10, "bold"),
             bg=BG_PRIMARY, fg=ACCENT).pack(anchor='w', padx=16, pady=(16, 0))

    tk.Label(inner, text="Speed Test Size (MB):", bg=BG_PRIMARY, fg=TEXT_PRIMARY,
             font=("Segoe UI", 10)).pack(anchor='w', **pad)
    speed_mb = settings.get("speed_test_bytes", 1048576) / (1024 * 1024)
    speed_var = tk.StringVar(value=f"{speed_mb:.1f}")
    tk.Entry(inner, textvariable=speed_var, **entry_opts).pack(
        fill=tk.X, padx=16, pady=(4, 0))

    tk.Label(inner, text="Ping Timeout (seconds):", bg=BG_PRIMARY, fg=TEXT_PRIMARY,
             font=("Segoe UI", 10)).pack(anchor='w', **pad)
    ping_timeout_var = tk.StringVar(
        value=str(settings.get("ping_timeout", 3)))
    tk.Entry(inner, textvariable=ping_timeout_var, **entry_opts).pack(
        fill=tk.X, padx=16, pady=(4, 0))

    tk.Label(inner, text="IP Check Timeout (seconds):", bg=BG_PRIMARY,
             fg=TEXT_PRIMARY, font=("Segoe UI", 10)).pack(anchor='w', **pad)
    ip_timeout_var = tk.StringVar(
        value=str(settings.get("ip_check_timeout", 10)))
    tk.Entry(inner, textvariable=ip_timeout_var, **entry_opts).pack(
        fill=tk.X, padx=16, pady=(4, 0))

    tk.Label(inner, text="Parallel Workers (1\u20138):", bg=BG_PRIMARY,
             fg=TEXT_PRIMARY, font=("Segoe UI", 10)).pack(anchor='w', **pad)
    workers_var = tk.StringVar(
        value=str(settings.get("parallel_workers", 8)))
    tk.Spinbox(inner, from_=1, to=16, textvariable=workers_var,
               bg=BG_SURFACE, fg=TEXT_PRIMARY, insertbackground=TEXT_PRIMARY,
               font=("Segoe UI", 10), relief=tk.FLAT, bd=6,
               buttonbackground=BG_SURFACE).pack(
        fill=tk.X, padx=16, pady=(4, 0))

    # ── System ──
    tk.Label(inner, text="\u2500\u2500  System", font=("Segoe UI", 10, "bold"),
             bg=BG_PRIMARY, fg=ACCENT).pack(anchor='w', padx=16, pady=(16, 0))

    tray_var = tk.BooleanVar(value=settings.get("minimize_to_tray", True))
    if HAS_TRAY:
        tk.Checkbutton(inner, text="Minimize to system tray on close",
                       variable=tray_var, **cb_opts).pack(anchor='w', **pad)

    startup_var = tk.BooleanVar(
        value=settings.get("start_with_windows", False))
    tk.Checkbutton(inner, text="Start with Windows",
                   variable=startup_var, **cb_opts).pack(anchor='w', **pad)

    def _save():
        try:
            sp = int(socks_var.get())
            hp = int(http_port_var.get())
            if not (1024 <= sp <= 65535) or not (1024 <= hp <= 65535):
                raise ValueError("port")
        except ValueError:
            messagebox.showerror(
                "Error", "Ports must be numbers between 1024 and 65535.",
                parent=dlg)
            return

        try:
            rr = int(recon_retries_var.get())
            rd = int(recon_delay_var.get())
            if rr < 0 or rd < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Error",
                "Reconnect retries and delay must be non-negative integers.",
                parent=dlg)
            return

        try:
            st_mb = float(speed_var.get())
            if st_mb <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Error", "Speed test size must be a positive number (MB).",
                parent=dlg)
            return

        try:
            pt = int(ping_timeout_var.get())
            it = int(ip_timeout_var.get())
            if pt < 1 or it < 1:
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Error", "Timeouts must be positive integers (seconds).",
                parent=dlg)
            return

        try:
            pw = int(workers_var.get())
            if not (1 <= pw <= 16):
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Error", "Parallel workers must be between 1 and 16.",
                parent=dlg)
            return

        settings["socks_port"] = sp
        settings["http_enabled"] = http_var.get()
        settings["http_port"] = hp
        settings["auto_connect"] = auto_conn_var.get()
        settings["auto_reconnect"] = auto_recon_var.get()
        settings["auto_free_ports"] = auto_free_var.get()
        settings["reconnect_max_retries"] = rr
        settings["reconnect_delay"] = rd
        settings["speed_test_bytes"] = int(st_mb * 1024 * 1024)
        settings["ping_timeout"] = pt
        settings["ip_check_timeout"] = it
        settings["parallel_workers"] = pw
        settings["minimize_to_tray"] = tray_var.get()
        settings["start_with_windows"] = startup_var.get()
        manage_startup(startup_var.get())
        save_settings(settings)
        dlg.destroy()

    ttk.Button(inner, text="Save", style="Accent.TButton",
               command=_save).pack(pady=20)
