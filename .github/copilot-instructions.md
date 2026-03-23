# Project Guidelines — WireGate

## Overview

Windows GUI application (Python 3 / Tkinter) that manages WireGuard proxy connections via the `wireproxy.exe` binary. Users select `.conf` endpoint configs, test latency/speed, and connect through SOCKS5/HTTP proxies with auto-reconnect.

## Architecture

```
wiregate.pyw           → Entry point: single-instance mutex check, then App.run()
src/
  app.py               → Main App class: lifecycle, UI callbacks, subprocess management (~700 lines)
  constants.py         → Paths, colors, DEFAULT_SETTINGS, app identifiers
  settings.py          → JSON load/save with defaults merge
  tray.py              → Optional pystray system tray (graceful degradation if missing)
  utils.py             → Config parsing, ping/curl, port management, Windows registry
  dialogs/             → Tkinter Toplevel dialogs (config editor, settings form)
  ui/
    main_window.py     → Stateless widget builder for main layout
    styles.py          → ttk dark theme definitions
configs/               → WireGuard .conf files (modified in-place before proxy start)
bin/wireproxy.exe      → External WireGuard-to-proxy adapter
settings.json          → User preferences (ports, timeouts, auto-connect flags)
```

**Key boundary**: `App` owns all state and logic. UI modules (`main_window`, `styles`, dialogs) are stateless builders that receive references to `App`.

## Code Style

- **Naming**: `snake_case` functions, `UPPER_SNAKE_CASE` constants, `CamelCase` classes
- **Private methods**: leading underscore (`_monitor_logs`, `_reset_ui`)
- **No type hints** — do not add them to existing code
- **Visual section separators**: `# ═══ Section Name ═══`
- **Imports**: grouped standard lib → third-party → local (relative `from .module import …`)
- **String quotes**: prefer single quotes for code, double for user-visible strings
- **4-space indentation**, lines generally < 120 chars

## Threading Model

All blocking I/O (network calls, subprocess) runs in **daemon threads**. Post results back to the GUI with `self.root.after(0, callback)`. Never call Tkinter widgets from a background thread.

```python
# Pattern: background work → GUI callback
def some_operation(self):
    def _do():
        result = blocking_network_call()
        self.root.after(0, lambda: self._handle_result(result))
    threading.Thread(target=_do, daemon=True).start()
```

## Platform

**Windows-only**: uses `ctypes.windll`, `winreg`, `netstat`, `tasklist`, `taskkill`, `ping.exe`, `curl.exe`. Do not introduce cross-platform abstractions unless explicitly requested.

## Settings System

- `settings.json` stores user preferences as flat JSON
- `load_settings()` merges saved values over `DEFAULT_SETTINGS` — new keys auto-populate
- `save_settings()` writes with `indent=2`
- Adding a new setting: add its default to `DEFAULT_SETTINGS` in `constants.py`, then use it via the settings dict

## Config Files

- `.conf` files in `configs/` follow WireGuard INI format with `[Interface]`, `[Peer]` sections
- `utils.update_config_proxy_sections()` rewrites `[Socks5]` and `[http]` sections in-place before starting the proxy
- Never modify `[Interface]` or `[Peer]` sections programmatically (user-managed)

## Running

```powershell
# Start the app
python wiregate.pyw

# Optional dependencies (for system tray)
pip install pystray pillow
```

No build step. No requirements.txt — dependencies are optional (`pystray`, `Pillow`).

## Pitfalls

- **Single-instance**: `wiregate.pyw` uses a Windows named mutex. A second launch focuses the existing window instead of starting a new instance.
- **Port conflicts**: The app detects and optionally kills processes on configured SOCKS/HTTP ports before starting the proxy.
- **Subprocess lifecycle**: `wireproxy.exe` stdout is monitored in a background thread. Always terminate cleanly (`process.terminate()` → `wait(5)` → `kill()`).
- **Tray is optional**: All tray code is wrapped in `HAS_TRAY` checks. The app works without `pystray`.
