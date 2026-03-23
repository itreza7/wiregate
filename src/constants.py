import os
import sys

# Paths - computed relative to the project root (parent of src/)
# When frozen by PyInstaller the exe sits in the project root alongside
# configs/, so we use its directory.  In development __file__
# lives in src/, so we go one level up.
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
    # wireproxy.exe is bundled inside the frozen binary
    _BUNDLE_DIR = sys._MEIPASS
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _BUNDLE_DIR = BASE_DIR
CONFIGS_DIR = os.path.join(BASE_DIR, "configs")
TEMP_DIR = os.path.join(BASE_DIR, "temp")
BIN_DIR = os.path.join(_BUNDLE_DIR, "bin")
EXE_PATH = os.path.join(BIN_DIR, "wireproxy.exe")
SETTINGS_FILE = os.path.join(BASE_DIR, "settings.json")

APP_NAME = "WireGate"
LOCK_NAME = "WireGate_SingleInstance_Lock"
STARTUP_REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

DEFAULT_SETTINGS = {
    "last_config": "",
    "socks_port": 20080,
    "http_enabled": False,
    "http_port": 20081,
    "auto_connect": False,
    "auto_reconnect": True,
    "reconnect_max_retries": 5,
    "reconnect_delay": 3,
    "start_with_windows": False,
    "minimize_to_tray": True,
    "speed_test_bytes": 1048576,
    "ping_timeout": 3,
    "ip_check_timeout": 10,
    "auto_free_ports": False,
    "parallel_workers": 10,
    "temp_port_base": 30080,
    "speed_test_timeout": 60,
    "info_port": 19280,
}

# Color Palette (Dark Theme)
BG_PRIMARY = "#0d1117"
BG_SECONDARY = "#161b22"
BG_SURFACE = "#21262d"
ACCENT = "#58a6ff"
ACCENT_HOVER = "#79c0ff"
GREEN = "#3fb950"
RED = "#f85149"
YELLOW = "#d29922"
TEXT_PRIMARY = "#e6edf3"
TEXT_SECONDARY = "#8b949e"
LOG_BG = "#010409"
LOG_FG = "#c9d1d9"
BORDER = "#30363d"
