import tkinter as tk
from collections import deque

from ..constants import (
    BG_SECONDARY, BG_SURFACE, BORDER,
    GREEN, ACCENT, TEXT_SECONDARY, TEXT_PRIMARY,
)

# Chart keeps this many data points (2s interval = ~2 min window)
MAX_POINTS = 60

# Upload colour matches the accent blue
UP_COLOR = ACCENT
# Download colour matches the green theme
DOWN_COLOR = GREEN

# Number of gradient bands for the area fill
_GRADIENT_BANDS = 8


def _format_rate(bps):
    """Format bytes/s into a compact human string."""
    if bps < 1024:
        return f"{int(bps)} B/s"
    if bps < 1024 ** 2:
        return f"{bps / 1024:.1f} KB/s"
    if bps < 1024 ** 3:
        return f"{bps / (1024 ** 2):.1f} MB/s"
    return f"{bps / (1024 ** 3):.2f} GB/s"


def _format_total(n):
    """Format a byte count into a compact human string."""
    if n < 1024:
        return f"{n} B"
    if n < 1024 ** 2:
        return f"{n / 1024:.1f} KB"
    if n < 1024 ** 3:
        return f"{n / (1024 ** 2):.1f} MB"
    return f"{n / (1024 ** 3):.2f} GB"


def _hex_to_rgb(h):
    h = h.lstrip('#')
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _rgb_to_hex(r, g, b):
    return f'#{int(r):02x}{int(g):02x}{int(b):02x}'


def _blend(color_hex, bg_hex, alpha):
    """Blend color toward bg at the given alpha (0=bg, 1=color)."""
    cr, cg, cb = _hex_to_rgb(color_hex)
    br, bg_, bb = _hex_to_rgb(bg_hex)
    return _rgb_to_hex(
        br + (cr - br) * alpha,
        bg_ + (cg - bg_) * alpha,
        bb + (cb - bb) * alpha,
    )


class BandwidthChart(tk.Frame):
    """Live line chart showing upload / download speed over time."""

    def __init__(self, parent, **kw):
        super().__init__(parent, bg=BG_SECONDARY, **kw)
        self._down_points = deque(maxlen=MAX_POINTS)
        self._up_points = deque(maxlen=MAX_POINTS)

        # Pre-compute gradient palettes (top=vivid → bottom=faded into bg)
        self._down_gradient = [
            _blend(DOWN_COLOR, BG_SURFACE, 0.35 * (1 - i / _GRADIENT_BANDS))
            for i in range(_GRADIENT_BANDS)
        ]
        self._up_gradient = [
            _blend(UP_COLOR, BG_SURFACE, 0.30 * (1 - i / _GRADIENT_BANDS))
            for i in range(_GRADIENT_BANDS)
        ]

        # ── Header row ──
        header = tk.Frame(self, bg=BG_SECONDARY)
        header.pack(fill=tk.X, padx=12, pady=(10, 4))

        # Left side: title + cumulative totals
        left = tk.Frame(header, bg=BG_SECONDARY)
        left.pack(side=tk.LEFT)

        tk.Label(left, text="Bandwidth", font=("Segoe UI", 11, "bold"),
                 fg=TEXT_PRIMARY, bg=BG_SECONDARY).pack(side=tk.LEFT)
        self._total_down_label = tk.Label(
            left, text="", font=("Cascadia Mono", 9),
            fg=DOWN_COLOR, bg=BG_SECONDARY)
        self._total_down_label.pack(side=tk.LEFT, padx=(14, 0))
        self._total_up_label = tk.Label(
            left, text="", font=("Cascadia Mono", 9),
            fg=UP_COLOR, bg=BG_SECONDARY)
        self._total_up_label.pack(side=tk.LEFT, padx=(10, 0))

        # Right side: live speed readout
        right = tk.Frame(header, bg=BG_SECONDARY)
        right.pack(side=tk.RIGHT)

        # Upload speed
        up_swatch = tk.Canvas(right, width=10, height=10, bg=BG_SECONDARY,
                              highlightthickness=0)
        up_swatch.pack(side=tk.RIGHT, padx=(4, 0))
        up_swatch.create_rectangle(0, 0, 10, 10, fill=UP_COLOR, outline='')
        self._up_label = tk.Label(
            right, text="0 B/s", font=("Cascadia Mono", 9, "bold"),
            fg=UP_COLOR, bg=BG_SECONDARY)
        self._up_label.pack(side=tk.RIGHT, padx=(4, 0))
        tk.Label(right, text="\u25B2", font=("Segoe UI", 9),
                 fg=UP_COLOR, bg=BG_SECONDARY).pack(side=tk.RIGHT)

        # Separator between up/down
        tk.Label(right, text="  ", bg=BG_SECONDARY).pack(side=tk.RIGHT)

        # Download speed
        dn_swatch = tk.Canvas(right, width=10, height=10, bg=BG_SECONDARY,
                              highlightthickness=0)
        dn_swatch.pack(side=tk.RIGHT, padx=(4, 0))
        dn_swatch.create_rectangle(0, 0, 10, 10, fill=DOWN_COLOR, outline='')
        self._down_label = tk.Label(
            right, text="0 B/s", font=("Cascadia Mono", 9, "bold"),
            fg=DOWN_COLOR, bg=BG_SECONDARY)
        self._down_label.pack(side=tk.RIGHT, padx=(4, 0))
        tk.Label(right, text="\u25BC", font=("Segoe UI", 9),
                 fg=DOWN_COLOR, bg=BG_SECONDARY).pack(side=tk.RIGHT)

        # ── Canvas ──
        self._canvas = tk.Canvas(
            self, bg=BG_SURFACE, highlightthickness=0, height=150)
        self._canvas.pack(fill=tk.BOTH, expand=True, padx=12, pady=(2, 10))
        self._canvas.bind('<Configure>', lambda e: self._draw())

    # ═══ Public API ═══

    def add_point(self, down_bps, up_bps):
        """Append a data point and redraw."""
        self._down_points.append(down_bps)
        self._up_points.append(up_bps)
        self._down_label.config(text=_format_rate(down_bps))
        self._up_label.config(text=_format_rate(up_bps))
        self._draw()

    def set_totals(self, rx_bytes, tx_bytes):
        """Update the cumulative total labels."""
        self._total_down_label.config(
            text=f"\u25BC {_format_total(rx_bytes)}")
        self._total_up_label.config(
            text=f"\u25B2 {_format_total(tx_bytes)}")

    def clear(self):
        """Reset all data."""
        self._down_points.clear()
        self._up_points.clear()
        self._down_label.config(text="0 B/s")
        self._up_label.config(text="0 B/s")
        self._total_down_label.config(text="")
        self._total_up_label.config(text="")
        self._canvas.delete('all')

    # ═══ Drawing ═══

    def _draw(self):
        c = self._canvas
        c.delete('all')

        w = c.winfo_width()
        h = c.winfo_height()
        if w < 40 or h < 40:
            return

        pad_left = 72
        pad_right = 12
        pad_top = 10
        pad_bottom = 22
        plot_w = w - pad_left - pad_right
        plot_h = h - pad_top - pad_bottom

        if plot_w < 20 or plot_h < 20:
            return

        # Determine Y scale from max value across both series
        all_vals = list(self._down_points) + list(self._up_points)
        if not all_vals:
            self._draw_empty(c, w, h)
            return
        peak = max(all_vals) if all_vals else 0
        if peak < 1024:
            peak = 1024  # minimum 1 KB/s scale

        # Nice round ceiling
        y_max = self._nice_ceil(peak)

        # ── Grid lines (4 divisions) ──
        for i in range(5):
            frac = i / 4
            y = pad_top + plot_h - frac * plot_h
            # Subtle dotted grid line
            c.create_line(pad_left, y, w - pad_right, y,
                          fill=BORDER, width=1, dash=(1, 3))
            # Axis label
            label = _format_rate(y_max * frac)
            c.create_text(pad_left - 6, y, text=label, anchor='e',
                          fill=TEXT_PRIMARY,
                          font=("Cascadia Mono", 8))

        # ── Time axis labels ──
        n = len(self._down_points)
        total_sec = (MAX_POINTS - 1) * 2
        for frac, label in [(0.0, f"-{total_sec}s"), (0.5, f"-{total_sec // 2}s"),
                            (1.0, "now")]:
            x = pad_left + frac * plot_w
            y = pad_top + plot_h + 14
            c.create_text(x, y, text=label, anchor='center',
                          fill=TEXT_SECONDARY,
                          font=("Cascadia Mono", 7))

        if n < 2:
            return

        # X positions (right-aligned so newest point is at right edge)
        x_step = plot_w / (MAX_POINTS - 1)
        x_offset = (MAX_POINTS - n) * x_step

        def _make_coords(points):
            coords = []
            for i, val in enumerate(points):
                x = pad_left + x_offset + i * x_step
                y = pad_top + plot_h - (val / y_max) * plot_h
                coords.append((x, y))
            return coords

        baseline = pad_top + plot_h
        down_coords = _make_coords(self._down_points)
        up_coords = _make_coords(self._up_points)

        # ── Gradient fill under curves ──
        self._draw_gradient_fill(c, down_coords, baseline,
                                 self._down_gradient)
        self._draw_gradient_fill(c, up_coords, baseline,
                                 self._up_gradient)

        # ── Lines ──
        if len(down_coords) >= 2:
            flat = [v for pt in down_coords for v in pt]
            c.create_line(*flat, fill=DOWN_COLOR, width=2, smooth=True,
                          capstyle='round', joinstyle='round')
        if len(up_coords) >= 2:
            flat = [v for pt in up_coords for v in pt]
            c.create_line(*flat, fill=UP_COLOR, width=2, smooth=True,
                          capstyle='round', joinstyle='round')

        # ── Current value dots on the rightmost point ──
        if down_coords:
            lx, ly = down_coords[-1]
            c.create_oval(lx - 3, ly - 3, lx + 3, ly + 3,
                          fill=DOWN_COLOR, outline=BG_SURFACE, width=1)
        if up_coords:
            lx, ly = up_coords[-1]
            c.create_oval(lx - 3, ly - 3, lx + 3, ly + 3,
                          fill=UP_COLOR, outline=BG_SURFACE, width=1)

        # ── Plot border (left + bottom axes) ──
        c.create_line(pad_left, pad_top, pad_left, baseline,
                      fill=BORDER, width=1)
        c.create_line(pad_left, baseline, w - pad_right, baseline,
                      fill=BORDER, width=1)

    @staticmethod
    def _draw_empty(canvas, w, h):
        """Draw placeholder text when no data is available yet."""
        canvas.create_text(
            w // 2, h // 2, text="Waiting for data\u2026",
            fill=TEXT_SECONDARY, font=("Segoe UI", 10), anchor='center')

    @staticmethod
    def _draw_gradient_fill(canvas, coords, baseline_y, palette):
        """Draw banded gradient fill from the line down to the baseline."""
        if len(coords) < 2:
            return
        bands = len(palette)
        for band_idx in range(bands):
            t_top = band_idx / bands
            t_bot = (band_idx + 1) / bands
            poly = []
            for x, y in coords:
                span = baseline_y - y
                band_y = y + span * t_top
                poly.append((x, band_y))
            for x, y in reversed(coords):
                span = baseline_y - y
                band_y = y + span * t_bot
                poly.append((x, band_y))
            flat = [v for pt in poly for v in pt]
            canvas.create_polygon(*flat, fill=palette[band_idx], outline='')

    @staticmethod
    def _nice_ceil(value):
        """Round up to a nice human-readable boundary."""
        if value <= 0:
            return 1024
        thresholds = [
            1024, 5 * 1024, 10 * 1024, 50 * 1024, 100 * 1024,
            256 * 1024, 512 * 1024,
            1024 ** 2, 2 * 1024 ** 2, 5 * 1024 ** 2, 10 * 1024 ** 2,
            50 * 1024 ** 2, 100 * 1024 ** 2, 500 * 1024 ** 2,
            1024 ** 3, 2 * 1024 ** 3, 5 * 1024 ** 3, 10 * 1024 ** 3,
        ]
        for t in thresholds:
            if value <= t:
                return t
        return value


class UsageBarChart(tk.Frame):
    """Horizontal bar chart showing usage totals (daily or hourly)."""

    def __init__(self, parent, title="Usage", **kw):
        super().__init__(parent, bg=BG_SECONDARY, **kw)
        self._title = title
        self._data = []  # list of (label, rx, tx)

        # Pre-compute gradient colors
        self._down_gradient = _blend(DOWN_COLOR, BG_SURFACE, 0.7)
        self._up_gradient = _blend(UP_COLOR, BG_SURFACE, 0.7)

        # ── Header row ──
        header = tk.Frame(self, bg=BG_SECONDARY)
        header.pack(fill=tk.X, padx=8, pady=(6, 2))

        tk.Label(header, text=title, font=("Segoe UI", 10, "bold"),
                 fg=TEXT_PRIMARY, bg=BG_SECONDARY).pack(side=tk.LEFT)

        # Legend
        legend = tk.Frame(header, bg=BG_SECONDARY)
        legend.pack(side=tk.RIGHT)

        dn_swatch = tk.Canvas(legend, width=8, height=8, bg=BG_SECONDARY,
                              highlightthickness=0)
        dn_swatch.pack(side=tk.LEFT, padx=(0, 2))
        dn_swatch.create_rectangle(0, 0, 8, 8, fill=DOWN_COLOR, outline='')
        tk.Label(legend, text="Download", font=("Segoe UI", 8),
                 fg=TEXT_SECONDARY, bg=BG_SECONDARY).pack(side=tk.LEFT)

        tk.Label(legend, text="  ", bg=BG_SECONDARY).pack(side=tk.LEFT)

        up_swatch = tk.Canvas(legend, width=8, height=8, bg=BG_SECONDARY,
                              highlightthickness=0)
        up_swatch.pack(side=tk.LEFT, padx=(0, 2))
        up_swatch.create_rectangle(0, 0, 8, 8, fill=UP_COLOR, outline='')
        tk.Label(legend, text="Upload", font=("Segoe UI", 8),
                 fg=TEXT_SECONDARY, bg=BG_SECONDARY).pack(side=tk.LEFT)

        # ── Canvas ──
        self._canvas = tk.Canvas(
            self, bg=BG_SURFACE, highlightthickness=0, height=120)
        self._canvas.pack(fill=tk.BOTH, expand=True, padx=8, pady=(2, 6))
        self._canvas.bind('<Configure>', lambda e: self._draw())

    def set_data(self, data):
        """Set chart data: list of (label, rx_bytes, tx_bytes)."""
        self._data = data
        self._draw()

    def _draw(self):
        c = self._canvas
        c.delete('all')

        w = c.winfo_width()
        h = c.winfo_height()
        if w < 60 or h < 40:
            return

        pad_left = 50
        pad_right = 60
        pad_top = 8
        pad_bottom = 8
        plot_w = w - pad_left - pad_right
        plot_h = h - pad_top - pad_bottom

        if not self._data or plot_w < 20 or plot_h < 20:
            c.create_text(w // 2, h // 2, text="No data",
                          fill=TEXT_SECONDARY, font=("Segoe UI", 9))
            return

        # Find max value for scale
        max_val = max(max(rx, tx) for _, rx, tx in self._data)
        if max_val < 1024:
            max_val = 1024

        # Bar dimensions
        n = len(self._data)
        bar_height = min(16, max(8, (plot_h - (n - 1) * 4) // n // 2))
        pair_height = bar_height * 2 + 2
        total_height = n * pair_height + (n - 1) * 4
        start_y = pad_top + (plot_h - total_height) // 2

        for i, (label, rx, tx) in enumerate(self._data):
            y = start_y + i * (pair_height + 4)

            # Label
            c.create_text(pad_left - 4, y + pair_height // 2, text=label,
                          anchor='e', fill=TEXT_PRIMARY,
                          font=("Cascadia Mono", 8))

            # Download bar (top)
            if rx > 0:
                bar_w = max(2, (rx / max_val) * plot_w)
                c.create_rectangle(pad_left, y,
                                   pad_left + bar_w, y + bar_height,
                                   fill=self._down_gradient, outline='')
                c.create_rectangle(pad_left, y,
                                   pad_left + bar_w, y + bar_height,
                                   fill='', outline=DOWN_COLOR, width=1)

            # Upload bar (bottom)
            if tx > 0:
                bar_w = max(2, (tx / max_val) * plot_w)
                c.create_rectangle(pad_left, y + bar_height + 2,
                                   pad_left + bar_w, y + pair_height,
                                   fill=self._up_gradient, outline='')
                c.create_rectangle(pad_left, y + bar_height + 2,
                                   pad_left + bar_w, y + pair_height,
                                   fill='', outline=UP_COLOR, width=1)

            # Value labels on the right
            c.create_text(w - pad_right + 4, y + bar_height // 2,
                          text=_format_total(rx), anchor='w',
                          fill=DOWN_COLOR, font=("Cascadia Mono", 7))
            c.create_text(w - pad_right + 4, y + bar_height + 2 + bar_height // 2,
                          text=_format_total(tx), anchor='w',
                          fill=UP_COLOR, font=("Cascadia Mono", 7))

        # Axis line
        c.create_line(pad_left, pad_top, pad_left, h - pad_bottom,
                      fill=BORDER, width=1)
