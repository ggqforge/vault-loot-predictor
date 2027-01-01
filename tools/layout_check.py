import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import tkinter as tk  # noqa: E402

from vaultloot.gui import VaultLootGui  # noqa: E402


def walk(w, depth=0):
    yield w, depth
    for c in w.winfo_children():
        yield from walk(c, depth + 1)


def check(W, H):
    root = tk.Tk()
    app = VaultLootGui(root)
    root.geometry("%dx%d+20+20" % (W, H))
    root.update_idletasks()
    root.update()
    rx, ry = root.winfo_rootx(), root.winfo_rooty()
    print("=== window", W, H, "actual", root.winfo_width(), root.winfo_height(),
          "screen", root.winfo_screenwidth(), root.winfo_screenheight())
    bad = []
    for w, depth in walk(root):
        if w is root:
            continue
        # only consider widgets that are managed (not internal)
        if not w.winfo_ismapped():
            continue
        x = w.winfo_rootx() - rx
        y = w.winfo_rooty() - ry
        ww = w.winfo_width()
        hh = w.winfo_height()
        cls = w.winfo_class()
        if cls in ("TLabel", "TButton", "TEntry", "TCombobox", "TSpinbox", "TRadiobutton",
                   "Treeview", "TLabelframe", "TFrame", "TProgressbar", "TScrollbar"):
            if x < 0 or y < 0 or x + ww > root.winfo_width() + 1 or y + hh > root.winfo_height() + 1:
                bad.append((cls, x, y, ww, hh, str(w)))
    print("out-of-window widgets:", len(bad))
    for b in bad[:20]:
        print("  ", b)
    # key widget boxes
    print("settings box:", app.generate_btn.master.master.winfo_rooty() - ry,
          app.generate_btn.master.master.winfo_height())
    print("tree:", app.tree.winfo_rooty() - ry, app.tree.winfo_height(),
          "bottom status y:", app.status_label.winfo_rooty() - ry)
    root.destroy()


if __name__ == "__main__":
    for W, H in ((1180, 900), (920, 660)):
        check(W, H)
