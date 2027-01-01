import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import tkinter as tk  # noqa: E402

from vaultloot.gui import VaultLootGui  # noqa: E402


def main():
    root = tk.Tk()
    try:
        icon = os.path.join(ROOT, "assets", "vaultloot.ico")
        if os.path.exists(icon):
            root.iconbitmap(icon)
    except Exception:
        pass
    app = VaultLootGui(root)
    # For reproducible README screenshots: fixed client size at the top-left.
    root.geometry("1180x900+0+0")
    app.version_var.set("26.1.2")
    app.vault_var.set("ominous")
    app.seed_var.set("1234567890123456789")
    app.count_var.set("8")
    app.find_var.set("emerald")
    root.update()
    app._on_generate()
    root.mainloop()


if __name__ == "__main__":
    main()
