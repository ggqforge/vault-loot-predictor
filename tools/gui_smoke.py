#!/usr/bin/env python3
"""Programmatic GUI smoke test (requires a desktop/Tk display)."""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import tkinter as tk  # noqa: E402

from vaultloot.gui import VaultLootGui  # noqa: E402


def main():
    root = tk.Tk()
    app = VaultLootGui(root)
    app.version_var.set("26.1.2")
    app.vault_var.set("normal")
    app.seed_var.set("1234567890123456789")
    app.count_var.set("5")
    app.find_var.set("heavy_core")
    root.update()
    app._on_generate()
    deadline = time.time() + 30
    while app.busy and time.time() < deadline:
        root.update()
        time.sleep(0.02)
    root.update()
    if app.result is None:
        print("FAIL: no result")
        root.destroy()
        return 1
    print("entries", len(app.result["entries"]))
    print("rows", len(app.tree.get_children("")))
    print("meta", app.meta_var.get())
    print("status", app.status_var.get())
    print("first", app.result["entries"][0])
    # also verify switching to 1.21.1 omniscient generation
    app.version_var.set("1.21.1")
    app.vault_var.set("ominous")
    app.count_var.set("3")
    app.find_var.set("")
    app._on_generate()
    deadline = time.time() + 30
    while app.busy and time.time() < deadline:
        root.update()
        time.sleep(0.02)
    root.update()
    print("switch result", app.result["version"], app.result["vault"],
          len(app.result["entries"]), app.meta_var.get())
    root.destroy()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
