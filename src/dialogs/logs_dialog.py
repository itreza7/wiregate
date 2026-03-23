import tkinter as tk
from tkinter import ttk

from ..constants import (
    BG_PRIMARY, BG_SECONDARY, LOG_BG, LOG_FG,
    TEXT_PRIMARY, ACCENT, RED, GREEN, YELLOW,
)


class LogsDialog:
    """Logs viewer that can be opened/closed repeatedly.

    Maintains a persistent hidden Text widget so append_log()
    works at any time. When the dialog opens, its content is
    copied into a visible Text inside the Toplevel.
    """

    def __init__(self, root):
        self._root = root
        self._dlg = None
        self._visible_box = None

        # Persistent hidden buffer — always exists, never displayed
        self._log_box = tk.Text(
            root, state=tk.DISABLED,
            bg=LOG_BG, fg=LOG_FG, insertbackground=LOG_FG,
            font=("Cascadia Mono", 9), wrap=tk.WORD,
            relief=tk.FLAT, borderwidth=8,
            selectbackground=ACCENT, selectforeground="white")
        self._log_box.tag_configure("error", foreground=RED)
        self._log_box.tag_configure("success", foreground=GREEN)
        self._log_box.tag_configure("warning", foreground=YELLOW)

    @property
    def log_box(self):
        return self._log_box

    def _sync_to_visible(self):
        """Copy buffer content into the visible dialog text widget."""
        if not self._visible_box:
            return
        self._visible_box.config(state=tk.NORMAL)
        self._visible_box.delete('1.0', tk.END)

        # Copy content with tags
        buf = self._log_box
        idx = '1.0'
        while True:
            tags = buf.tag_names(idx)
            next_idx = buf.index(f"{idx}+1c")
            if buf.compare(next_idx, '>=', tk.END):
                break
            ch = buf.get(idx, next_idx)
            tag = None
            for t in ('error', 'success', 'warning'):
                if t in tags:
                    tag = t
                    break
            if tag:
                self._visible_box.insert(tk.END, ch, tag)
            else:
                self._visible_box.insert(tk.END, ch)
            idx = next_idx

        self._visible_box.config(state=tk.DISABLED)
        self._visible_box.see(tk.END)

    def append_sync(self, message, tag=None):
        """If dialog is open, mirror the message to visible box too."""
        if self._visible_box and self._dlg and self._dlg.winfo_exists():
            self._visible_box.config(state=tk.NORMAL)
            if tag:
                self._visible_box.insert(tk.END, message, tag)
            else:
                self._visible_box.insert(tk.END, message)
            self._visible_box.see(tk.END)
            self._visible_box.config(state=tk.DISABLED)

    def open(self):
        """Show the logs window. If already open, just focus it."""
        if self._dlg and self._dlg.winfo_exists():
            self._dlg.lift()
            self._dlg.focus_force()
            return

        dlg = tk.Toplevel(self._root)
        dlg.title("Logs")
        dlg.geometry("700x420")
        dlg.configure(bg=BG_PRIMARY)
        dlg.transient(self._root)
        dlg.update_idletasks()
        x = self._root.winfo_x() + (self._root.winfo_width() - 700) // 2
        y = self._root.winfo_y() + (self._root.winfo_height() - 420) // 2
        dlg.geometry(f"+{x}+{y}")
        dlg.minsize(400, 250)

        self._dlg = dlg

        # Header bar
        header = tk.Frame(dlg, bg=BG_SECONDARY)
        header.pack(fill=tk.X, padx=10, pady=(10, 0))

        tk.Label(header, text="Logs", font=("Segoe UI", 11, "bold"),
                 fg=TEXT_PRIMARY, bg=BG_SECONDARY).pack(
                     side=tk.LEFT, padx=(8, 0), pady=6)

        ttk.Button(header, text="Clear", style="Small.TButton",
                   command=self._clear, cursor="hand2").pack(
                       side=tk.RIGHT, padx=(0, 8), pady=4)
        ttk.Button(header, text="Copy", style="Small.TButton",
                   command=self._copy, cursor="hand2").pack(
                       side=tk.RIGHT, padx=(0, 4), pady=4)

        # Log content area
        log_frame = tk.Frame(dlg, bg=BG_PRIMARY)
        log_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(6, 10))

        scroll = ttk.Scrollbar(log_frame, orient=tk.VERTICAL)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self._visible_box = tk.Text(
            log_frame, state=tk.DISABLED,
            bg=LOG_BG, fg=LOG_FG, insertbackground=LOG_FG,
            font=("Cascadia Mono", 9), wrap=tk.WORD,
            relief=tk.FLAT, borderwidth=8,
            selectbackground=ACCENT, selectforeground="white",
            yscrollcommand=scroll.set)
        self._visible_box.tag_configure("error", foreground=RED)
        self._visible_box.tag_configure("success", foreground=GREEN)
        self._visible_box.tag_configure("warning", foreground=YELLOW)
        self._visible_box.pack(fill=tk.BOTH, expand=True)
        scroll.config(command=self._visible_box.yview)

        # Copy existing buffer content into visible box
        self._sync_to_visible()

        dlg.protocol("WM_DELETE_WINDOW", self._on_close)

    def _on_close(self):
        self._visible_box = None
        if self._dlg:
            self._dlg.destroy()
            self._dlg = None

    def _copy(self):
        content = self._log_box.get('1.0', tk.END).strip()
        if content:
            self._root.clipboard_clear()
            self._root.clipboard_append(content)

    def _clear(self):
        self._log_box.config(state=tk.NORMAL)
        self._log_box.delete('1.0', tk.END)
        self._log_box.config(state=tk.DISABLED)
        if self._visible_box:
            self._visible_box.config(state=tk.NORMAL)
            self._visible_box.delete('1.0', tk.END)
            self._visible_box.config(state=tk.DISABLED)
