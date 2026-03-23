from tkinter import ttk

from ..constants import (
    BG_PRIMARY, BG_SECONDARY, BG_SURFACE, ACCENT, ACCENT_HOVER,
    TEXT_PRIMARY, TEXT_SECONDARY, LOG_BG, BORDER,
)


def setup_styles(root):
    """Configure all custom ttk styles for the application."""
    style = ttk.Style()
    style.theme_use("clam")

    style.configure("TFrame", background=BG_PRIMARY)
    style.configure("Card.TFrame", background=BG_SECONDARY)
    style.configure("TLabel", background=BG_PRIMARY, foreground=TEXT_PRIMARY,
                    font=("Segoe UI", 10))
    style.configure("Card.TLabel", background=BG_SECONDARY,
                    foreground=TEXT_PRIMARY, font=("Segoe UI", 10))
    style.configure("Header.TLabel", background=BG_PRIMARY,
                    foreground=TEXT_PRIMARY, font=("Segoe UI", 16, "bold"))
    style.configure("Sub.TLabel", background=BG_SECONDARY,
                    foreground=TEXT_SECONDARY, font=("Segoe UI", 9))

    style.configure("TCombobox",
                    fieldbackground=BG_SURFACE,
                    background=BG_SURFACE,
                    foreground=TEXT_PRIMARY,
                    arrowcolor=TEXT_PRIMARY,
                    selectbackground=ACCENT,
                    selectforeground="white",
                    font=("Segoe UI", 10))
    style.map("TCombobox",
              fieldbackground=[("readonly", BG_SURFACE), ("disabled", BORDER)],
              foreground=[("readonly", TEXT_PRIMARY),
                          ("disabled", TEXT_SECONDARY)])

    style.configure("Accent.TButton",
                    background=ACCENT,
                    foreground="white",
                    font=("Segoe UI", 10, "bold"),
                    padding=(16, 8),
                    borderwidth=0)
    style.map("Accent.TButton",
              background=[("active", ACCENT_HOVER), ("disabled", BORDER)],
              foreground=[("disabled", TEXT_SECONDARY)])

    style.configure("Secondary.TButton",
                    background=BG_SURFACE,
                    foreground=TEXT_PRIMARY,
                    font=("Segoe UI", 10),
                    padding=(16, 8),
                    borderwidth=0)
    style.map("Secondary.TButton",
              background=[("active", BORDER)])

    style.configure("Small.TButton",
                    background=BG_SURFACE,
                    foreground=TEXT_SECONDARY,
                    font=("Segoe UI", 9),
                    padding=(10, 4),
                    borderwidth=0)
    style.map("Small.TButton",
              background=[("active", BORDER)],
              foreground=[("active", TEXT_PRIMARY)])

    # ── Treeview (Server Table) ──
    style.configure("Server.Treeview",
                    background=BG_SECONDARY,
                    foreground=TEXT_PRIMARY,
                    fieldbackground=BG_SECONDARY,
                    font=("Segoe UI", 9),
                    rowheight=26,
                    borderwidth=0)
    style.configure("Server.Treeview.Heading",
                    background=BG_SURFACE,
                    foreground=TEXT_PRIMARY,
                    font=("Segoe UI", 9, "bold"),
                    borderwidth=0,
                    relief="flat")
    style.map("Server.Treeview.Heading",
              background=[("active", BORDER)])
    style.map("Server.Treeview",
              background=[("selected", ACCENT)],
              foreground=[("selected", "white")])

    style.configure("Log.Vertical.TScrollbar",
                    background=BG_SECONDARY,
                    troughcolor=LOG_BG,
                    arrowcolor=TEXT_SECONDARY,
                    borderwidth=0)
    style.map("Log.Vertical.TScrollbar",
              background=[("active", ACCENT)])

    style.configure("Table.Vertical.TScrollbar",
                    background=BG_SECONDARY,
                    troughcolor=BG_SECONDARY,
                    arrowcolor=TEXT_SECONDARY,
                    borderwidth=0)
    style.map("Table.Vertical.TScrollbar",
              background=[("active", ACCENT)])

    root.option_add("*TCombobox*Listbox.background", BG_SURFACE)
    root.option_add("*TCombobox*Listbox.foreground", TEXT_PRIMARY)
    root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
    root.option_add("*TCombobox*Listbox.selectForeground", "white")
    root.option_add("*TCombobox*Listbox.font", ("Segoe UI", 10))
