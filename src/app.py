import os
import re
import subprocess
import threading
import time
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor, as_completed
from tkinter import messagebox

from .constants import (
    APP_NAME, BASE_DIR, CONFIGS_DIR, EXE_PATH,
    BG_PRIMARY, GREEN, RED,
)
from .settings import load_settings, save_settings
from .utils import (
    get_config_files, parse_endpoint, ping_host, check_public_ip,
    make_temp_config, cleanup_temp_configs,
    get_port_processes, kill_port_processes,
    fetch_geo_info_via_proxy, run_with_temp_tunnel,
    real_ping_via_proxy, speed_test_via_proxy,
    query_wireproxy_stats,
)
from .tray import HAS_TRAY, setup_tray, update_tray_icon
from .dialogs.settings_dialog import open_settings_dialog
from .dialogs.config_editor import open_config_editor
from .dialogs.logs_dialog import LogsDialog
from .dialogs.usage_dialog import open_usage_dialog
from .usage_history import record_usage
from .ui.styles import setup_styles
from .ui.main_window import build_main_window


class App:
    def __init__(self):
        self.settings = load_settings()

        # State
        self.proxy_process = None
        self.user_stopped = False
        self.reconnect_count = 0
        self.connection_start_time = None
        self.timer_after_id = None
        self.ping_results = {}
        self.real_ping_results = {}
        self.speed_results = {}
        self.geo_info = {}
        self.tray_icon = None
        self.ping_running = False
        self.speed_testing = False
        self.fetching_info = False
        self._cancel_speed = threading.Event()
        self._cancel_fetch = threading.Event()
        self._proxy_temp_path = None
        self._refreshing_rows = set()

        # Root window
        self.root = tk.Tk()
        self.root.title(APP_NAME)
        self.root.geometry("1050x800")
        self.root.minsize(780, 600)
        self.root.configure(bg=BG_PRIMARY)
        self.root.eval('tk::PlaceWindow . center')
        self.root.protocol("WM_DELETE_WINDOW", self._on_closing)

        # Keyboard shortcuts
        self.root.bind('<Control-s>', self.start_proxy)
        self.root.bind('<Control-q>', self.stop_proxy)
        self.root.bind('<Control-r>', lambda e: self.refresh_configs())
        self.root.bind('<Control-comma>',
                       lambda e: open_settings_dialog(self.root, self.settings))

        # Styles & widgets
        setup_styles(self.root)

        self._logs_dialog = LogsDialog(self.root)
        self.log_box = self._logs_dialog.log_box

        widgets = build_main_window(self.root, {
            "refresh": self.refresh_configs,
            "edit_config": self._open_config_editor,
            "open_settings": lambda: open_settings_dialog(
                self.root, self.settings),
            "test_latency": self.test_latency,
            "test_speed_all": self.test_speed_all,
            "best_server": self.select_best_server,
            "fastest_server": self.select_fastest_server,
            "start": self.start_proxy,
            "stop": self.stop_proxy,
            "free_ports": self.free_ports,
            "open_logs": self._logs_dialog.open,
            "open_usage": lambda: open_usage_dialog(self.root),
            "exit_app": self.quit_app,
            "fetch_info": self.fetch_server_info,
            "refresh_single": self.refresh_single_server,
        })

        self.server_table = widgets["server_table"]
        self.status_dot = widgets["status_dot"]
        self.status_text = widgets["status_text"]
        self.timer_label = widgets["timer_label"]
        self.ip_label = widgets["ip_label"]
        self.start_btn = widgets["start_btn"]
        self.refresh_btn = widgets["refresh_btn"]
        self.free_btn = widgets["free_btn"]
        self.bandwidth_chart = widgets["bandwidth_chart"]
        self._last_io = None
        self._last_io_time = None
        self._bandwidth_after_id = None
        self._last_recorded_io = None  # last (rx, tx) saved to history

        # Initialize
        self.refresh_configs()
        self.tray_icon = setup_tray(self)

        # Select last used config in table
        last = self.settings.get('last_config', '')
        if last:
            for iid in self.server_table.get_children():
                if self.server_table.set(iid, 'config') == last:
                    self.server_table.selection_set(iid)
                    self.server_table.focus(iid)
                    self.server_table.see(iid)
                    break

        if self.settings.get("auto_connect") and self._get_selected_config():
            self.root.after(500, self.start_proxy)

    def run(self):
        self.root.mainloop()

    # ═══════════════════════════════════════
    #  Config helpers
    # ═══════════════════════════════════════

    def _get_selected_config(self):
        sel = self.server_table.selection()
        if not sel:
            return ''
        return self.server_table.set(sel[0], 'config')

    def _select_config_in_table(self, config_name):
        for iid in self.server_table.get_children():
            if self.server_table.set(iid, 'config') == config_name:
                self.server_table.selection_set(iid)
                self.server_table.focus(iid)
                self.server_table.see(iid)
                return True
        return False

    def refresh_configs(self):
        # Remember current selection
        prev_sel = self._get_selected_config()

        # Clear existing rows
        for iid in self.server_table.get_children():
            self.server_table.delete(iid)

        conf_files = get_config_files()
        for f in conf_files:
            endpoint = parse_endpoint(os.path.join(CONFIGS_DIR, f)) or ''
            geo = self.geo_info.get(f, {})
            ip = geo.get('ip', '')
            country = geo.get('country', '')
            city = geo.get('city', '')

            ping_val = ''
            if f in self.ping_results:
                if self.ping_results[f] is not None:
                    ping_val = f"{self.ping_results[f]}ms"
                else:
                    ping_val = 'timeout'

            real_ping_val = ''
            if f in self.real_ping_results:
                if self.real_ping_results[f] is not None:
                    real_ping_val = f"{self.real_ping_results[f]}ms"
                else:
                    real_ping_val = 'failed'

            speed_val = ''
            if f in self.speed_results:
                if self.speed_results[f] is not None:
                    speed_val = f"{self.speed_results[f]:.2f} Mbps"
                else:
                    speed_val = 'failed'

            self.server_table.insert(
                '', 'end',
                values=('\u21bb', f, endpoint, ip, country, city,
                        ping_val, real_ping_val, speed_val))

        # Restore selection
        if prev_sel and not self._select_config_in_table(prev_sel):
            pass
        if not self.server_table.selection():
            last = self.settings.get('last_config', '')
            if last:
                self._select_config_in_table(last)
            if not self.server_table.selection():
                children = self.server_table.get_children()
                if children:
                    self.server_table.selection_set(children[0])
                    self.server_table.focus(children[0])

    def _open_config_editor(self):
        open_config_editor(self.root, self._get_selected_config())

    def _update_table_column(self, col, data):
        """Update a single column in the server table from a dict {config: value}."""
        for iid in self.server_table.get_children():
            cfg = self.server_table.set(iid, 'config')
            if cfg in data:
                self.server_table.set(iid, col, data[cfg])

    def _set_row_action_icon(self, config_name, icon):
        for iid in self.server_table.get_children():
            if self.server_table.set(iid, 'config') == config_name:
                self.server_table.set(iid, 'action', icon)
                break

    def refresh_single_server(self, config_name):
        """Run latency, geo-info, and speed test for one server."""
        if config_name in self._refreshing_rows:
            return
        if self.speed_testing or self.fetching_info:
            self.append_log(
                "[Wait for bulk operation to finish]\n", "warning")
            return

        self._refreshing_rows.add(config_name)
        self._set_row_action_icon(config_name, '\u23f3')  # hourglass
        self.append_log(f"[Refreshing {config_name}\u2026]\n", "success")

        def _do():
            try:
                conf_path = os.path.join(CONFIGS_DIR, config_name)
                endpoint = parse_endpoint(conf_path)

                # Ping host directly (no tunnel needed)
                timeout = self.settings.get('ping_timeout', 3)
                ping_ms = ping_host(endpoint, timeout=timeout) if endpoint else None
                self.ping_results[config_name] = ping_ms
                ping_label = f"{ping_ms}ms" if ping_ms is not None else 'timeout'
                self.root.after(0, self._update_table_column,
                                'latency', {config_name: ping_label})
                self.root.after(0, self.append_log,
                                f"  {config_name}: ping {ping_label}\n")

                # Temp tunnel for geo + speed
                port_base = self.settings.get('temp_port_base', 30080)
                configs = get_config_files()
                try:
                    idx = configs.index(config_name)
                except ValueError:
                    idx = 0
                port = port_base + idx
                tmp_path = make_temp_config(conf_path, port)
                cancel = threading.Event()

                ctx = run_with_temp_tunnel(
                    tmp_path, port, cancel, tunnel_timeout=15)
                with ctx as ok:
                    if not ok:
                        reason = getattr(ctx, 'error', '') or 'unknown'
                        self.root.after(
                            0, self.append_log,
                            f"  {config_name}: tunnel not ready"
                            f" ({reason})\n", "error")
                        self.real_ping_results[config_name] = None
                        self.speed_results[config_name] = None
                        self.root.after(
                            0, self._update_table_column,
                            'real_ping', {config_name: '\u2014'})
                        self.root.after(
                            0, self._update_table_column,
                            'speed', {config_name: '\u2014'})
                        self.root.after(0, _finish)
                        return

                    # Fetch geo info
                    info = fetch_geo_info_via_proxy(port)
                    if info:
                        self.geo_info[config_name] = info
                        self.root.after(
                            0, lambda gi=info: self._apply_geo_row(
                                config_name, gi))
                        self.root.after(
                            0, self.append_log,
                            f"  {config_name}: "
                            f"{info.get('country', '')} / "
                            f"{info.get('city', '')} "
                            f"({info.get('ip', '')})\n")
                    else:
                        self.root.after(
                            0, self.append_log,
                            f"  {config_name}: geo info unavailable\n",
                            "warning")

                    # Real ping
                    rp_ms = real_ping_via_proxy(port, timeout=10)
                    self.real_ping_results[config_name] = rp_ms
                    rp_label = f"{rp_ms}ms" if rp_ms is not None else 'failed'
                    self.root.after(
                        0, self._update_table_column,
                        'real_ping', {config_name: rp_label})
                    self.root.after(
                        0, self.append_log,
                        f"  {config_name}: real ping {rp_label}\n")

                    # Speed test
                    dl_bytes = self.settings.get('speed_test_bytes', 1048576)
                    speed_timeout = self.settings.get(
                        'speed_test_timeout', 60)
                    speed, err = speed_test_via_proxy(
                        port, dl_bytes, max_time=speed_timeout)
                    if speed is not None:
                        self.speed_results[config_name] = speed
                        self.root.after(
                            0, self._update_table_column,
                            'speed',
                            {config_name: f'{speed:.2f} Mbps'})
                        self.root.after(
                            0, self.append_log,
                            f"  {config_name}: {speed:.2f} Mbps\n")
                    else:
                        self.speed_results[config_name] = None
                        self.root.after(
                            0, self._update_table_column,
                            'speed', {config_name: 'failed'})
                        self.root.after(
                            0, self.append_log,
                            f"  {config_name}: speed failed ({err})\n",
                            "error")

                self.root.after(0, _finish)
            except Exception as exc:
                self.root.after(
                    0, self.append_log,
                    f"  {config_name}: refresh error: {exc}\n", "error")
                self.root.after(0, _finish)

        def _finish():
            self._refreshing_rows.discard(config_name)
            self._set_row_action_icon(config_name, '\u21bb')
            cleanup_temp_configs(exclude=self._proxy_temp_path)
            self.append_log(
                f"[Refresh complete for {config_name}]\n", "success")

        threading.Thread(target=_do, daemon=True).start()

    def fetch_server_info(self, _event=None):
        """Connect to each server and fetch geo/IP info via ip-api.com."""
        if self.fetching_info:
            self._cancel_fetch.set()
            return

        self._cancel_fetch.clear()
        self.fetching_info = True
        self.append_log("[Fetching server info\u2026]\n", "success")

        def _do():
            configs = get_config_files()
            workers = self.settings.get('parallel_workers', 4)
            port_base = self.settings.get('temp_port_base', 30080)

            def _fetch_one(idx, f):
                if self._cancel_fetch.is_set():
                    return f, None, None
                port = port_base + idx
                conf_path = os.path.join(CONFIGS_DIR, f)
                tmp_path = make_temp_config(conf_path, port)
                self.root.after(0, self.append_log,
                                f"  Connecting {f}\u2026\n")

                ctx = run_with_temp_tunnel(
                    tmp_path, port, self._cancel_fetch, tunnel_timeout=10)
                with ctx as ok:
                    if self._cancel_fetch.is_set():
                        return f, None, None
                    if not ok:
                        reason = getattr(ctx, 'error', '') or 'unknown'
                        self.root.after(
                            0, self.append_log,
                            f"    {f}: tunnel not ready"
                            f" ({reason})\n", "error")
                        return f, None, None
                    info = fetch_geo_info_via_proxy(port)
                    rp_ms = real_ping_via_proxy(port, timeout=10)
                return f, info, rp_ms

            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = [
                    pool.submit(_fetch_one, i, f)
                    for i, f in enumerate(configs)
                ]
                for fut in as_completed(futures):
                    if self._cancel_fetch.is_set():
                        break
                    f, info, rp_ms = fut.result()
                    if info:
                        self.geo_info[f] = info
                        self.root.after(
                            0, lambda cf=f, gi=info:
                                self._apply_geo_row(cf, gi))
                        self.root.after(
                            0, self.append_log,
                            f"    {f}: {info.get('country', '')} / "
                            f"{info.get('city', '')}"
                            f" ({info.get('ip', '')})\n")
                    elif info is None and not self._cancel_fetch.is_set():
                        self.root.after(
                            0, self.append_log,
                            f"    {f}: info unavailable\n", "warning")
                    self.real_ping_results[f] = rp_ms
                    rp_label = (f"{rp_ms}ms"
                                if rp_ms is not None else "failed")
                    self.root.after(
                        0, self._update_table_column,
                        'real_ping', {f: rp_label})
                    self.root.after(
                        0, self.append_log,
                        f"    {f}: real ping \u2192 {rp_label}\n")

            if self._cancel_fetch.is_set():
                self.root.after(
                    0, self.append_log,
                    "[Fetch cancelled by user]\n", "warning")
            self.root.after(0, _finish)

        def _finish():
            self.fetching_info = False
            self._cancel_fetch.clear()
            cleanup_temp_configs(exclude=self._proxy_temp_path)
            self.append_log("[Server info fetch complete]\n", "success")

        threading.Thread(target=_do, daemon=True).start()

    def _apply_geo_row(self, config_name, geo):
        """Apply geo info to the matching row in the server table."""
        for iid in self.server_table.get_children():
            if self.server_table.set(iid, 'config') == config_name:
                self.server_table.set(iid, 'ip', geo.get('ip', ''))
                self.server_table.set(iid, 'country', geo.get('country', ''))
                self.server_table.set(iid, 'city', geo.get('city', ''))
                break

    # ═══════════════════════════════════════
    #  Logging
    # ═══════════════════════════════════════

    def append_log(self, message, tag=None):
        self.log_box.config(state=tk.NORMAL)
        actual_tag = tag
        if tag:
            self.log_box.insert(tk.END, message, tag)
        else:
            lower = message.lower()
            if any(w in lower for w in ('error', 'fail', 'crash')):
                actual_tag = "error"
                self.log_box.insert(tk.END, message, "error")
            elif any(w in lower for w in
                     ('started', 'connected', 'listening',
                      'complete', 'public ip')):
                actual_tag = "success"
                self.log_box.insert(tk.END, message, "success")
            else:
                self.log_box.insert(tk.END, message)
        self.log_box.see(tk.END)
        self.log_box.config(state=tk.DISABLED)
        self._logs_dialog.append_sync(message, actual_tag)

    # ═══════════════════════════════════════
    #  Proxy management
    # ═══════════════════════════════════════

    def _get_active_ports(self):
        """Return list of ports the app will bind to."""
        ports = [self.settings.get("socks_port", 20080)]
        if self.settings.get("http_enabled", False):
            ports.append(self.settings.get("http_port", 20081))
        ports.append(self.settings.get('info_port', 19280))
        return ports

    def _get_exclude_pids(self):
        """Return PIDs to exclude (our currently running proxy, if any)."""
        if (self.proxy_process is not None
                and self.proxy_process.poll() is None):
            return {self.proxy_process.pid}
        return set()

    def free_ports(self, _event=None):
        """Find and kill processes occupying our configured ports."""
        ports = self._get_active_ports()
        exclude = self._get_exclude_pids()
        procs = [
            p for p in get_port_processes(ports)
            if p["pid"] not in exclude
        ]
        if not procs:
            self.append_log(
                f"[Ports {', '.join(map(str, ports))} are free]\n",
                "success")
            return True

        desc = ", ".join(
            f"{p['name']} (PID {p['pid']}, port {p['port']})" for p in procs)
        self.append_log(
            f"[Processes using our ports: {desc}]\n", "warning")

        if not messagebox.askyesno(
                "Free Ports",
                f"The following processes are using ports "
                f"{', '.join(map(str, ports))}:\n\n"
                + "\n".join(f"  {p['name']}  (PID {p['pid']}, "
                            f"port {p['port']})" for p in procs)
                + "\n\nKill them to free the ports?"):
            return False

        killed, failed = kill_port_processes(ports, exclude_pids=exclude)
        for p in killed:
            self.append_log(
                f"  Killed {p['name']} (PID {p['pid']})\n", "success")
        for p in failed:
            self.append_log(
                f"  Failed to kill {p['name']} (PID {p['pid']})\n", "error")

        if failed:
            self.append_log("[Some processes could not be killed]\n", "error")
            return False
        self.append_log("[Ports freed successfully]\n", "success")
        return True

    def _auto_free_ports(self):
        """Silently kill processes occupying our ports (no confirmation)."""
        ports = self._get_active_ports()
        exclude = self._get_exclude_pids()
        procs = [
            p for p in get_port_processes(ports)
            if p["pid"] not in exclude
        ]
        if not procs:
            return True
        desc = ", ".join(
            f"{p['name']} (PID {p['pid']}, port {p['port']})" for p in procs)
        self.append_log(
            f"[Auto-freeing ports \u2013 found: {desc}]\n", "warning")
        killed, failed = kill_port_processes(ports, exclude_pids=exclude)
        for p in killed:
            self.append_log(
                f"  Killed {p['name']} (PID {p['pid']})\n", "success")
        for p in failed:
            self.append_log(
                f"  Failed to kill {p['name']} (PID {p['pid']})\n", "error")
        return not failed

    def start_proxy(self, _event=None, _reconnect=False):
        selected = self._get_selected_config()
        if not selected:
            if not _reconnect:
                messagebox.showerror(
                    "Error",
                    "No config file selected! "
                    "Add a .conf file to the 'configs' folder.")
            return

        if (self.proxy_process is not None
                and self.proxy_process.poll() is None):
            if not _reconnect:
                messagebox.showinfo("Info", "WireGate is already running.")
            return

        # Auto-free ports if the setting is enabled
        if self.settings.get("auto_free_ports", False):
            self._auto_free_ports()

        self.user_stopped = False
        if not _reconnect:
            self.reconnect_count = 0

        try:
            conf_path = os.path.join(CONFIGS_DIR, selected)
            tmp_path = make_temp_config(
                conf_path,
                self.settings.get("socks_port", 20080),
                self.settings.get("http_enabled", False),
                self.settings.get("http_port", 20081),
            )
            self._proxy_temp_path = tmp_path

            if not _reconnect:
                self.log_box.config(state=tk.NORMAL)
                self.log_box.delete(1.0, tk.END)
                self.log_box.config(state=tk.DISABLED)

            info_port = self.settings.get('info_port', 19280)
            self.proxy_process = subprocess.Popen(
                [EXE_PATH, "-c", tmp_path,
                 "-i", f"127.0.0.1:{info_port}"],
                creationflags=subprocess.CREATE_NO_WINDOW,
                cwd=BASE_DIR,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )

            self.connection_start_time = time.time()
            self.status_dot.config(fg=GREEN)
            self.status_text.config(text="Running", fg=GREEN)
            self.start_btn.config(state=tk.DISABLED)
            self._update_tray()
            self._update_timer()
            self._last_io = None
            self._last_io_time = None
            self._last_recorded_io = None
            self.bandwidth_chart.clear()
            self.bandwidth_chart.grid(**self.bandwidth_chart._grid_opts)
            self._bandwidth_after_id = self.root.after(
                5000, self._update_bandwidth)

            self.settings["last_config"] = selected
            save_settings(self.settings)

            threading.Thread(target=self._monitor_logs,
                             args=(self.proxy_process,),
                             daemon=True).start()

            self.root.after(5000, self._check_ip_async)

        except FileNotFoundError:
            messagebox.showerror(
                "Error",
                f"Could not find wireproxy.exe at:\n{EXE_PATH}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to start: {e}")

    def stop_proxy(self, _event=None):
        if (self.proxy_process is not None
                and self.proxy_process.poll() is None):
            self.user_stopped = True
            self.proxy_process.terminate()
            self.append_log("\n[Stopped by user]\n", "warning")
        else:
            messagebox.showinfo("Info", "WireGate is not running.")

    def _monitor_logs(self, process):
        for line in iter(process.stdout.readline, ''):
            self.root.after(0, self.append_log, line)

        process.stdout.close()
        return_code = process.wait()

        if (return_code != 0
                and self.proxy_process is not None
                and not self.user_stopped):
            self.root.after(
                0, self.append_log,
                f"\n[WireGate exited with code {return_code}]\n", "error")
            self.root.after(0, self._attempt_reconnect)
        else:
            self.root.after(0, self._reset_ui)

    def _attempt_reconnect(self):
        if (not self.settings.get("auto_reconnect", True)
                or self.user_stopped):
            self._reset_ui()
            return

        mx = self.settings.get("reconnect_max_retries", 5)
        delay = self.settings.get("reconnect_delay", 3)

        if self.reconnect_count >= mx:
            self.append_log(
                f"\n[Auto-reconnect failed after {mx} attempts]\n", "error")
            self.reconnect_count = 0
            self._reset_ui()
            return

        self.reconnect_count += 1
        self.append_log(
            f"\n[Reconnecting\u2026 {self.reconnect_count}/{mx} "
            f"in {delay}s]\n", "warning")
        self.root.after(delay * 1000, self._do_reconnect)

    def _do_reconnect(self):
        self.proxy_process = None
        self.start_proxy(_reconnect=True)

    def _reset_ui(self):
        self.proxy_process = None
        self._proxy_temp_path = None
        self.connection_start_time = None
        if self.timer_after_id:
            self.root.after_cancel(self.timer_after_id)
            self.timer_after_id = None

        self.status_dot.config(fg=RED)
        self.status_text.config(text="Stopped", fg=RED)
        self.timer_label.config(text="")
        self.ip_label.config(text="")
        if self._bandwidth_after_id:
            self.root.after_cancel(self._bandwidth_after_id)
            self._bandwidth_after_id = None
        # Record remaining usage before clearing
        self._record_usage_delta()
        self._last_io = None
        self._last_io_time = None
        self._last_recorded_io = None
        self.bandwidth_chart.clear()
        self.bandwidth_chart.grid_forget()
        self.start_btn.config(state=tk.NORMAL)
        self.refresh_btn.config(state=tk.NORMAL)
        self._update_tray()
        cleanup_temp_configs()

    def _update_timer(self):
        if (self.connection_start_time
                and self.proxy_process
                and self.proxy_process.poll() is None):
            elapsed = int(time.time() - self.connection_start_time)
            h, rem = divmod(elapsed, 3600)
            m, s = divmod(rem, 60)
            self.timer_label.config(text=f"{h:02d}:{m:02d}:{s:02d}")
            self.timer_after_id = self.root.after(1000, self._update_timer)

    @staticmethod
    def _format_bytes(n):
        if n < 1024:
            return f"{n} B"
        if n < 1024 ** 2:
            return f"{n / 1024:.1f} KB"
        if n < 1024 ** 3:
            return f"{n / (1024 ** 2):.1f} MB"
        return f"{n / (1024 ** 3):.2f} GB"

    def _update_bandwidth(self):
        if (self.proxy_process is None
                or self.proxy_process.poll() is not None):
            return

        def _query():
            info_port = self.settings.get('info_port', 19280)
            return query_wireproxy_stats(info_port)

        def _apply(result):
            if (self.proxy_process is None
                    or self.proxy_process.poll() is not None):
                return
            if result:
                rx, tx = result
                now = time.time()
                speed_down = 0
                speed_up = 0
                if self._last_io and self._last_io_time:
                    dt = now - self._last_io_time
                    if dt > 0:
                        speed_down = (rx - self._last_io[0]) / dt
                        speed_up = (tx - self._last_io[1]) / dt
                self._last_io = (rx, tx)
                self._last_io_time = now
                self.bandwidth_chart.set_totals(rx, tx)
                self.bandwidth_chart.add_point(speed_down, speed_up)
                self._record_usage_delta()
            self._bandwidth_after_id = self.root.after(
                2000, self._update_bandwidth)

        def _do():
            result = _query()
            self.root.after(0, lambda: _apply(result))

        threading.Thread(target=_do, daemon=True).start()

    def _record_usage_delta(self):
        """Save only the new bytes since last record to usage history."""
        if not self._last_io:
            return
        config_name = self.settings.get('last_config', '')
        if not config_name:
            return
        rx, tx = self._last_io
        prev_rx, prev_tx = self._last_recorded_io or (0, 0)
        delta_rx = rx - prev_rx
        delta_tx = tx - prev_tx
        if delta_rx > 0 or delta_tx > 0:
            record_usage(config_name, delta_rx, delta_tx)
            self._last_recorded_io = (rx, tx)

    def _check_ip_async(self):
        if (self.proxy_process is None
                or self.proxy_process.poll() is not None):
            return

        def _do():
            ip = check_public_ip(
                self.settings.get("socks_port", 20080),
                timeout=self.settings.get("ip_check_timeout", 10))
            if ip:
                self.root.after(
                    0, lambda: self.ip_label.config(text=f"IP: {ip}"))
                self.root.after(
                    0, lambda: self.append_log(
                        f"[Public IP: {ip}]\n", "success"))
            else:
                self.root.after(
                    0, lambda: self.ip_label.config(
                        text="IP: check failed"))

        threading.Thread(target=_do, daemon=True).start()

    # ═══════════════════════════════════════
    #  Testing
    # ═══════════════════════════════════════

    def test_latency(self, _event=None):
        if self.ping_running:
            return
        self.ping_running = True
        self.append_log("[Testing server latency\u2026]\n", "success")

        def _do():
            results = {}
            real_results = {}
            timeout = self.settings.get('ping_timeout', 3)
            workers = self.settings.get('parallel_workers', 4)
            port_base = self.settings.get('temp_port_base', 30080)
            configs = get_config_files()
            hosts = {}
            for f in configs:
                host = parse_endpoint(os.path.join(CONFIGS_DIR, f))
                if host:
                    hosts[f] = host
                else:
                    results[f] = None

            def _ping_one(cfg, host):
                return cfg, host, ping_host(host, timeout=timeout)

            # ICMP ping phase
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = [
                    pool.submit(_ping_one, f, h)
                    for f, h in hosts.items()
                ]
                for fut in as_completed(futures):
                    cfg, host, ms = fut.result()
                    results[cfg] = ms
                    label = f"{ms}ms" if ms is not None else "timeout"
                    self.root.after(
                        0, self.append_log,
                        f"  {cfg}: {host} \u2192 {label}\n")

            self.root.after(0, lambda: self._update_table_column(
                'latency', {
                    f: (f'{ms}ms' if ms is not None else 'timeout')
                    for f, ms in results.items()
                }))

            # Real ping phase (through temp tunnels)
            self.root.after(
                0, self.append_log,
                "[Testing real ping via proxy\u2026]\n", "success")

            def _real_ping_one(idx, f):
                port = port_base + idx
                conf_path = os.path.join(CONFIGS_DIR, f)
                tmp_path = make_temp_config(conf_path, port)
                ctx = run_with_temp_tunnel(
                    tmp_path, port, cancel_event=None, tunnel_timeout=15)
                with ctx as ok:
                    if not ok:
                        reason = getattr(ctx, 'error', '')
                        if reason:
                            self.root.after(
                                0, self.append_log,
                                f"  {f}: tunnel failed ({reason})\n",
                                "error")
                        return f, None
                    ms = real_ping_via_proxy(port, timeout=10)
                    return f, ms

            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = [
                    pool.submit(_real_ping_one, i, f)
                    for i, f in enumerate(configs)
                ]
                for fut in as_completed(futures):
                    cfg, ms = fut.result()
                    real_results[cfg] = ms
                    label = f"{ms}ms" if ms is not None else "failed"
                    self.root.after(
                        0, self.append_log,
                        f"  {cfg}: real ping \u2192 {label}\n")

            self.root.after(0, lambda: _finish(results, real_results))

        def _finish(results, real_results):
            self.ping_results = results
            self.real_ping_results = real_results
            self.ping_running = False
            self._update_table_column('latency', {
                f: (f'{ms}ms' if ms is not None else 'timeout')
                for f, ms in results.items()
            })
            self._update_table_column('real_ping', {
                f: (f'{ms}ms' if ms is not None else 'failed')
                for f, ms in real_results.items()
            })
            cleanup_temp_configs(exclude=self._proxy_temp_path)
            self.append_log("[Latency test complete]\n", "success")

        threading.Thread(target=_do, daemon=True).start()

    def test_speed(self, _event=None):
        if (self.proxy_process is None
                or self.proxy_process.poll() is not None):
            messagebox.showinfo(
                "Info", "Proxy must be running to test speed.")
            return

        self.append_log("[Testing download speed\u2026]\n", "success")

        def _do():
            socks_port = self.settings.get("socks_port", 20080)
            dl_bytes = self.settings.get("speed_test_bytes", 1048576)
            speed_timeout = self.settings.get('speed_test_timeout', 60)
            speed, err = speed_test_via_proxy(socks_port, dl_bytes,
                                              max_time=speed_timeout)
            if speed is not None:
                self.root.after(
                    0, self.append_log,
                    f"  {speed:.2f} Mbps\n")
            else:
                self.root.after(
                    0, self.append_log,
                    f"  Speed test failed ({err})\n", "error")
            self.root.after(
                0, self.append_log, "[Speed test complete]\n", "success")

        threading.Thread(target=_do, daemon=True).start()

    def test_speed_all(self, _event=None):
        """Test download speed on all servers via temp tunnels."""
        if self.speed_testing:
            self._cancel_speed.set()
            return

        self._cancel_speed.clear()
        self.speed_testing = True
        self.append_log("[Testing download speed on all servers\u2026]\n",
                        "success")

        def _do():
            results = {}
            configs = get_config_files()
            workers = self.settings.get('parallel_workers', 4)
            port_base = self.settings.get('temp_port_base', 30080)
            dl_bytes = self.settings.get('speed_test_bytes', 1048576)
            speed_timeout = self.settings.get('speed_test_timeout', 60)

            def _speed_one(idx, f):
                if self._cancel_speed.is_set():
                    return f, None
                port = port_base + idx
                conf_path = os.path.join(CONFIGS_DIR, f)
                tmp_path = make_temp_config(conf_path, port)
                self.root.after(0, self.append_log,
                                f"  Testing {f}\u2026\n")

                ctx = run_with_temp_tunnel(
                    tmp_path, port, self._cancel_speed, tunnel_timeout=15)
                with ctx as ok:
                    if self._cancel_speed.is_set():
                        return f, None
                    if not ok:
                        reason = getattr(ctx, 'error', '') or 'unknown'
                        self.root.after(
                            0, self.append_log,
                            f"    {f}: tunnel not ready"
                            f" ({reason})\n", "error")
                        return f, None
                    speed, err = speed_test_via_proxy(
                        port, dl_bytes, max_time=speed_timeout)
                    if speed is not None:
                        self.root.after(
                            0, self.append_log,
                            f"    {f}: {speed:.2f} Mbps\n")
                        return f, speed
                    self.root.after(
                        0, self.append_log,
                        f"    {f}: download failed ({err})\n", "error")
                    return f, None

            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = [
                    pool.submit(_speed_one, i, f)
                    for i, f in enumerate(configs)
                ]
                for fut in as_completed(futures):
                    if self._cancel_speed.is_set():
                        break
                    f, speed = fut.result()
                    results[f] = speed
                    label = (f'{speed:.2f} Mbps'
                             if speed is not None else 'failed')
                    self.root.after(
                        0, self._update_table_column,
                        'speed', {f: label})

            if self._cancel_speed.is_set():
                self.root.after(
                    0, self.append_log,
                    "[Speed test cancelled by user]\n", "warning")
            self.root.after(0, lambda: _finish(results))

        def _finish(results):
            self.speed_results = results
            self.speed_testing = False
            self._cancel_speed.clear()
            cleanup_temp_configs(exclude=self._proxy_temp_path)

            valid = {k: v for k, v in results.items()
                     if v is not None}
            if not valid:
                self.append_log(
                    "[No servers completed speed test]\n", "error")
                return
            self.append_log("[Speed test complete]\n", "success")

        threading.Thread(target=_do, daemon=True).start()

    def select_fastest_server(self, _event=None):
        """Test download speed on each server and select the fastest."""
        if self.speed_testing:
            self._cancel_speed.set()
            return

        self._cancel_speed.clear()
        self.speed_testing = True
        self.append_log("[Testing download speed on all servers\u2026]\n",
                        "success")

        def _do():
            results = {}
            configs = get_config_files()
            workers = self.settings.get('parallel_workers', 4)
            port_base = self.settings.get('temp_port_base', 30080)
            dl_bytes = self.settings.get('speed_test_bytes', 1048576)
            speed_timeout = self.settings.get('speed_test_timeout', 60)

            def _speed_one(idx, f):
                if self._cancel_speed.is_set():
                    return f, None
                port = port_base + idx
                conf_path = os.path.join(CONFIGS_DIR, f)
                tmp_path = make_temp_config(conf_path, port)
                self.root.after(0, self.append_log,
                                f"  Testing {f}\u2026\n")

                ctx = run_with_temp_tunnel(
                    tmp_path, port, self._cancel_speed, tunnel_timeout=15)
                with ctx as ok:
                    if self._cancel_speed.is_set():
                        return f, None
                    if not ok:
                        reason = getattr(ctx, 'error', '') or 'unknown'
                        self.root.after(
                            0, self.append_log,
                            f"    {f}: tunnel not ready"
                            f" ({reason})\n", "error")
                        return f, None
                    speed, err = speed_test_via_proxy(
                        port, dl_bytes, max_time=speed_timeout)
                    if speed is not None:
                        self.root.after(
                            0, self.append_log,
                            f"    {f}: {speed:.2f} Mbps\n")
                        return f, speed
                    self.root.after(
                        0, self.append_log,
                        f"    {f}: download failed ({err})\n", "error")
                    return f, None

            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = [
                    pool.submit(_speed_one, i, f)
                    for i, f in enumerate(configs)
                ]
                for fut in as_completed(futures):
                    if self._cancel_speed.is_set():
                        break
                    f, speed = fut.result()
                    results[f] = speed
                    label = (f'{speed:.2f} Mbps'
                             if speed is not None else 'failed')
                    self.root.after(
                        0, self._update_table_column,
                        'speed', {f: label})

            if self._cancel_speed.is_set():
                self.root.after(
                    0, self.append_log,
                    "[Speed test cancelled by user]\n", "warning")
            self.root.after(0, lambda: _finish(results))

        def _finish(results):
            self.speed_results = results
            self.speed_testing = False
            self._cancel_speed.clear()
            cleanup_temp_configs(exclude=self._proxy_temp_path)

            valid = {k: v for k, v in results.items()
                     if v is not None}
            if not valid:
                self.append_log(
                    "[No servers completed speed test]\n", "error")
                return

            best = max(valid, key=valid.get)
            self._select_config_in_table(best)
            self.append_log(
                f"[Fastest server: {best}"
                f" ({valid[best]:.2f} Mbps)]\n", "success")

        threading.Thread(target=_do, daemon=True).start()

    def select_best_server(self, _event=None):
        if not self.ping_results:
            self.test_latency()
            self.root.after(200, self._wait_and_select_best)
            return
        self._do_select_best()

    def _wait_and_select_best(self):
        if self.ping_running:
            self.root.after(500, self._wait_and_select_best)
            return
        self._do_select_best()

    def _do_select_best(self):
        valid = {k: v for k, v in self.ping_results.items()
                 if v is not None}
        if not valid:
            self.append_log("[No reachable servers found]\n", "error")
            return
        best = min(valid, key=valid.get)
        self._select_config_in_table(best)
        self.append_log(
            f"[Best server: {best} ({valid[best]}ms)]\n", "success")

    # ═══════════════════════════════════════
    #  Tray
    # ═══════════════════════════════════════

    def _update_tray(self):
        running = (self.proxy_process is not None
                   and self.proxy_process.poll() is None)
        update_tray_icon(self.tray_icon, running)

    def show_window(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def _hide_to_tray(self):
        if HAS_TRAY and self.settings.get("minimize_to_tray", True):
            self.root.withdraw()
        else:
            self.quit_app()

    def quit_app(self):
        if (self.proxy_process is not None
                and self.proxy_process.poll() is None):
            self.proxy_process.terminate()
        cleanup_temp_configs()
        if HAS_TRAY and self.tray_icon:
            self.tray_icon.stop()
        self.root.destroy()

    # ═══════════════════════════════════════
    #  Window close
    # ═══════════════════════════════════════

    def _on_closing(self):
        if HAS_TRAY and self.settings.get("minimize_to_tray", True):
            self._hide_to_tray()
        else:
            self.quit_app()
