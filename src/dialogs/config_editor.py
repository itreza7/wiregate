import os
import tkinter as tk
from tkinter import ttk, messagebox

from ..constants import BG_PRIMARY, LOG_BG, LOG_FG, CONFIGS_DIR


def open_config_editor(root, selected_filename):
    if not selected_filename:
        messagebox.showinfo("Info", "No config file selected.")
        return

    conf_path = os.path.join(CONFIGS_DIR, selected_filename)
    try:
        with open(conf_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except Exception as e:
        messagebox.showerror("Error", f"Cannot read file:\n{e}")
        return

    dlg = tk.Toplevel(root)
    dlg.title(f"Edit: {selected_filename}")
    dlg.geometry("500x450")
    dlg.configure(bg=BG_PRIMARY)
    dlg.transient(root)
    dlg.grab_set()
    dlg.update_idletasks()
    x = root.winfo_x() + (root.winfo_width() - 500) // 2
    y = root.winfo_y() + (root.winfo_height() - 450) // 2
    dlg.geometry(f"+{x}+{y}")

    editor = tk.Text(dlg, bg=LOG_BG, fg=LOG_FG, insertbackground=LOG_FG,
                     font=("Cascadia Mono", 10), wrap=tk.WORD,
                     relief=tk.FLAT, borderwidth=8)
    editor.pack(fill=tk.BOTH, expand=True, padx=10, pady=(10, 0))
    editor.insert(1.0, content)

    def _save():
        new = editor.get(1.0, tk.END).rstrip() + '\n'
        try:
            with open(conf_path, 'w', encoding='utf-8') as f:
                f.write(new)
            dlg.destroy()
        except Exception as e:
            messagebox.showerror("Error", f"Cannot save:\n{e}", parent=dlg)

    bf = ttk.Frame(dlg, style="TFrame")
    bf.pack(fill=tk.X, padx=10, pady=10)
    ttk.Button(bf, text="Save", style="Accent.TButton",
               command=_save).pack(side=tk.RIGHT)
    ttk.Button(bf, text="Cancel", style="Secondary.TButton",
               command=dlg.destroy).pack(side=tk.RIGHT, padx=(0, 8))
