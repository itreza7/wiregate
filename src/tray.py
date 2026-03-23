import threading

from .constants import APP_NAME, BG_PRIMARY, ACCENT, GREEN, RED

try:
    import pystray
    from PIL import Image, ImageDraw
    HAS_TRAY = True
except ImportError:
    HAS_TRAY = False


def create_tray_image(running):
    img = Image.new('RGB', (64, 64), BG_PRIMARY)
    draw = ImageDraw.Draw(img)
    draw.ellipse([8, 8, 56, 56], fill=ACCENT)
    draw.ellipse([18, 18, 46, 46], fill=BG_PRIMARY)
    draw.ellipse([24, 24, 40, 40], fill=GREEN if running else RED)
    return img


def setup_tray(app):
    """Create and start the system tray icon. Returns the icon or None."""
    if not HAS_TRAY:
        return None

    def on_show(_icon, _item):
        app.root.after(0, app.show_window)

    def on_start(_icon, _item):
        app.root.after(0, app.start_proxy)

    def on_stop(_icon, _item):
        app.root.after(0, app.stop_proxy)

    def on_quit(_icon, _item):
        app.root.after(0, app.quit_app)

    menu = pystray.Menu(
        pystray.MenuItem("Show", on_show, default=True),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Start Proxy", on_start),
        pystray.MenuItem("Stop Proxy", on_stop),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Quit", on_quit),
    )
    running = app.proxy_process is not None and app.proxy_process.poll() is None
    icon = pystray.Icon(APP_NAME, create_tray_image(running), APP_NAME, menu)
    threading.Thread(target=icon.run, daemon=True).start()
    return icon


def update_tray_icon(icon, running):
    """Refresh the tray icon to reflect current running state."""
    if HAS_TRAY and icon:
        try:
            icon.icon = create_tray_image(running)
        except Exception:
            pass
