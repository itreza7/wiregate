import ctypes
import sys

from src.constants import LOCK_NAME, APP_NAME

# ── Single-instance check via Windows named mutex ──
_kernel32 = ctypes.windll.kernel32
_mutex = _kernel32.CreateMutexW(None, True, LOCK_NAME)
_last_error = ctypes.windll.kernel32.GetLastError()

if _last_error == 183:  # ERROR_ALREADY_EXISTS
    # Another instance is running — try to bring its window to the front
    _user32 = ctypes.windll.user32
    hwnd = _user32.FindWindowW(None, APP_NAME)
    if hwnd:
        SW_RESTORE = 9
        _user32.ShowWindow(hwnd, SW_RESTORE)
        _user32.SetForegroundWindow(hwnd)
    _kernel32.CloseHandle(_mutex)
    sys.exit(0)

from src.app import App

app = App()
app.run()