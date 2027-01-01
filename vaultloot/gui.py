"""Tkinter GUI for the offline trial-chamber vault loot predictor."""
from __future__ import annotations

import json
import os
import queue
import sys
import threading
import traceback
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, ttk

from . import __version__
from .api import Predictor, VAULT_LABELS
from .cli import format_result_text
from .data import normalize_id, resource_root
from .seeds import SeedError, parse_seed

# Make Tk use physical pixels on scaled Windows desktops.  It must run before
# the first Tk root is created.
if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

VERSIONS = ("1.21.1", "26.1.2")
VAULT_CHOICES = (("ominous", "不祥宝库"), ("normal", "普通宝库"))
ROMAN = {1: "I", 2: "II", 3: "III", 4: "IV", 5: "V"}


def _display_components(components: dict, lang) -> str:
    return lang.format_components(components)


class VaultLootGui:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.predictor = Predictor()
        self.result = None
        self.busy = False
        self._queue = queue.Queue()
        self._seed_is_text = False
        self._seed_source_text = ""
        self._item_rows = []

        self.root.title("试炼密室宝库掉落预测器  v%s" % __version__)
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        w = min(1180, max(920, sw - 80))
        h = min(1000, max(660, sh - 140))
        x = max(0, (sw - w) // 2)
        y = max(0, (sh - h) // 2)
        self.root.geometry("%dx%d+%d+%d" % (w, h, x, y))
        self.root.minsize(920, 660)
        try:
            self.root.option_add("*Font", ("Microsoft YaHei UI", 10))
        except Exception:
            pass
        self.root.report_callback_exception = self._tk_exception

        self.version_var = tk.StringVar(value=VERSIONS[0])
        self.vault_var = tk.StringVar(value="ominous")
        self.seed_var = tk.StringVar(value="")
        self.count_var = tk.StringVar(value="20")
        self.find_var = tk.StringVar(value="")
        self.meta_var = tk.StringVar(value="就绪。结果从普通/不祥宝库各自序列的第 1 条开始。")
        self.status_var = tk.StringVar(value="")

        self._build_ui()

        self.root.bind("<Return>", lambda event: self._on_generate())
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---------- UI ----------
    def _build_ui(self):
        style = ttk.Style()
        try:
            style.configure("Title.TLabel", font=("Microsoft YaHei UI", 15, "bold"))
            style.configure("Hint.TLabel", foreground="#777777", font=("Microsoft YaHei UI", 9))
        except Exception:
            pass

        outer = ttk.Frame(self.root, padding=14)
        outer.grid(row=0, column=0, sticky="nsew")
        self.root.rowconfigure(0, weight=1)
        self.root.columnconfigure(0, weight=1)
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(3, weight=1)

        ttk.Label(outer, text="试炼密室宝库掉落预测器", style="Title.TLabel").grid(
            row=0, column=0, sticky="w")
        ttk.Label(outer,
                  text="Minecraft Java 1.21.1 / 26.1.2 ｜ 普通与不祥宝库序列独立 ｜ 离线预测 ｜ 从第 1 条开始",
                  style="Hint.TLabel").grid(row=1, column=0, sticky="w", pady=(2, 10))

        box = ttk.LabelFrame(outer, text="预测设置", padding=8)
        box.grid(row=2, column=0, sticky="ew")
        box.columnconfigure(1, weight=1)
        box.columnconfigure(3, weight=1)

        ttk.Label(box, text="目标版本").grid(row=0, column=0, sticky="w", padx=(0, 6), pady=3)
        self.version_combo = ttk.Combobox(box, textvariable=self.version_var,
                                          values=VERSIONS, state="readonly", width=12)
        self.version_combo.grid(row=0, column=1, sticky="w", pady=3)

        ttk.Label(box, text="宝库类型").grid(row=0, column=2, sticky="w", padx=(18, 6), pady=3)
        vf = ttk.Frame(box)
        vf.grid(row=0, column=3, sticky="w", pady=3)
        for value, label in VAULT_CHOICES:
            ttk.Radiobutton(vf, text=label, value=value, variable=self.vault_var).pack(
                side="left", padx=(0, 14))

        ttk.Label(box, text="世界种子").grid(row=1, column=0, sticky="w", padx=(0, 6), pady=3)
        self.seed_entry = ttk.Entry(box, textvariable=self.seed_var)
        self.seed_entry.grid(row=1, column=1, columnspan=3, sticky="ew", pady=3)
        ttk.Label(box, text="64 位整数（游戏内 /seed）；也可输入文本，按 Java String.hashCode 处理",
                  style="Hint.TLabel").grid(row=2, column=1, columnspan=3, sticky="w", pady=(0, 3))

        ttk.Label(box, text="生成条数").grid(row=3, column=0, sticky="w", padx=(0, 6), pady=3)
        self.count_spin = ttk.Spinbox(box, from_=1, to=1000, increment=1, width=8,
                                      textvariable=self.count_var)
        self.count_spin.grid(row=3, column=1, sticky="w", pady=3)
        ttk.Label(box, text="查找物品").grid(row=3, column=2, sticky="w", padx=(18, 6), pady=3)
        self.find_entry = ttk.Entry(box, textvariable=self.find_var)
        self.find_entry.grid(row=3, column=3, sticky="ew", pady=3)
        ttk.Label(box, text="可选；例如 heavy_core，在已生成条目中查找首次出现",
                  style="Hint.TLabel").grid(row=4, column=1, columnspan=3, sticky="w", pady=(0, 3))

        btns = ttk.Frame(box)
        btns.grid(row=5, column=0, columnspan=4, sticky="w", pady=(6, 0))
        self.generate_btn = ttk.Button(btns, text="生成", command=self._on_generate)
        self.generate_btn.pack(side="left")
        self.copy_btn = ttk.Button(btns, text="复制文本", command=self._copy_text, state="disabled")
        self.copy_btn.pack(side="left", padx=(8, 0))
        self.export_btn = ttk.Button(btns, text="导出 JSON", command=self._export_json, state="disabled")
        self.export_btn.pack(side="left", padx=(8, 0))

        meta = ttk.Frame(outer)
        meta.grid(row=3, column=0, sticky="nsew", pady=(10, 0))
        meta.columnconfigure(0, weight=1)
        meta.rowconfigure(1, weight=1)
        ttk.Label(meta, textvariable=self.meta_var).grid(row=0, column=0, sticky="w", pady=(0, 6))

        try:
            tree_font = tkfont.Font(family="Microsoft YaHei UI", size=10)
            style.configure("Treeview", font=tree_font,
                            rowheight=tree_font.metrics("linespace") + 6)
            style.configure("Treeview.Heading", font=("Microsoft YaHei UI", 10, "bold"))
        except Exception:
            pass
        tree_frame = ttk.Frame(meta)
        tree_frame.grid(row=1, column=0, sticky="nsew")
        tree_frame.columnconfigure(0, weight=1)
        tree_frame.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(tree_frame, columns=("item", "count", "components"),
                                 show="tree headings", height=14)
        self.tree.heading("#0", text="宝库")
        self.tree.heading("item", text="物品")
        self.tree.heading("count", text="数量")
        self.tree.heading("components", text="附魔 / 组件")
        self.tree.column("#0", width=300, minwidth=150, stretch=False)
        self.tree.column("item", width=280, minwidth=200, stretch=False)
        self.tree.column("count", width=60, minwidth=50, stretch=False, anchor="center")
        self.tree.column("components", width=430, minwidth=200, stretch=True)
        yscroll = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        xscroll = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        yscroll.grid(row=0, column=1, sticky="ns")
        xscroll.grid(row=1, column=0, sticky="ew")
        try:
            self.tree.tag_configure("vault", font=("Microsoft YaHei UI", 10, "bold"))
        except Exception:
            pass

        bottom = ttk.Frame(outer)
        bottom.grid(row=4, column=0, sticky="ew", pady=(8, 0))
        bottom.columnconfigure(0, weight=1)
        ttk.Label(bottom, textvariable=self.status_var, style="Hint.TLabel").grid(
            row=0, column=0, sticky="w")
        self.status_label = bottom.winfo_children()[-1]
        self.progress = ttk.Progressbar(bottom, mode="indeterminate", length=160)
        self.progress.grid(row=0, column=1, sticky="e")
        self.progress.grid_remove()
        ttk.Label(outer,
                  text="提示：本工具不读取存档；新世界或尚未开启过该类宝库时，从该序列第 1 条开始预测。",
                  style="Hint.TLabel").grid(row=5, column=0, sticky="w", pady=(4, 0))

    # ---------- actions ----------
    def _on_generate(self):
        if self.busy:
            return
        try:
            seed, is_text = parse_seed(self.seed_var.get())
        except SeedError as e:
            messagebox.showwarning("种子无效", str(e), parent=self.root)
            self.seed_entry.focus_set()
            return
        try:
            count = int(str(self.count_var.get()).strip())
        except ValueError:
            messagebox.showwarning("条数无效", "生成条数必须是 1~1000 的整数。", parent=self.root)
            return
        if count < 1 or count > 1000:
            messagebox.showwarning("条数无效", "生成条数必须在 1~1000 之间。", parent=self.root)
            return
        find_query = self.find_var.get().strip() or None
        version = self.version_var.get()
        vault = self.vault_var.get()

        self._seed_is_text = is_text
        self._seed_source_text = self.seed_var.get().strip()
        self.busy = True
        self.generate_btn.configure(state="disabled")
        self.copy_btn.configure(state="disabled")
        self.export_btn.configure(state="disabled")
        self.result = None
        self._item_rows = []
        for iid in self.tree.get_children(""):
            self.tree.delete(iid)
        self.meta_var.set("版本 %s ｜ %s ｜ 种子 %s ｜ 正在生成 %d 条..." % (
            version, VAULT_LABELS[vault], seed, count))
        self.status_var.set("正在计算...")
        self.progress.grid()
        self.progress.start(12)

        def worker():
            try:
                result = self.predictor.predict(version, vault, seed, count, find_query)
                self._queue.put(("ok", result))
            except Exception as exc:  # noqa: BLE001
                self._queue.put(("error", str(exc), traceback.format_exc()))

        threading.Thread(target=worker, daemon=True).start()
        self.root.after(50, self._poll)

    def _poll(self):
        if not self.busy:
            return
        try:
            item = self._queue.get_nowait()
        except queue.Empty:
            self.root.after(50, self._poll)
            return
        self.busy = False
        self.generate_btn.configure(state="normal")
        self.progress.stop()
        self.progress.grid_remove()
        if item[0] == "error":
            self.status_var.set("生成失败")
            self.meta_var.set("生成失败，请检查输入或数据文件。")
            messagebox.showerror("生成失败", item[1], parent=self.root)
            try:
                log_path = os.path.join(os.path.expanduser("~"), "vaultloot-error.log")
                with open(log_path, "w", encoding="utf-8") as f:
                    f.write(item[2])
            except Exception:
                pass
            return
        result = item[1]
        self.result = result
        self._show_result(result)
        self.copy_btn.configure(state="normal")
        self.export_btn.configure(state="normal")

    def _show_result(self, result):
        seed_note = str(result["seed"])
        if self._seed_is_text:
            seed_note = "%s（文本种子 %r 的 Java 哈希）" % (seed_note, self._seed_source_text)
        self.meta_var.set("版本 %s ｜ %s ｜ 种子 %s ｜ 共 %d 条" % (
            result["version"], result["vault_label"], seed_note, len(result["entries"])))

        for iid in self.tree.get_children(""):
            self.tree.delete(iid)
        self._item_rows = []
        label = result["vault_label"]
        lang = self.predictor.language(result["version"])
        for entry in result["entries"]:
            parent = self.tree.insert(
                "", "end", text="#%d  %s（%d 件）" % (
                    entry["index"], label, len(entry["items"])),
                open=True, tags=("vault",))
            for item in entry["items"]:
                iid = self.tree.insert(
                    parent, "end", text="",
                    values=(lang.item_name(item["id"], item.get("components")),
                            item["count"],
                            _display_components(item.get("components") or {}, lang)))
                self._item_rows.append((entry["index"], item["id"], iid))

        find = result.get("find")
        if find:
            found_label = lang.item_label(find["item"])
            if find["found"]:
                self.status_var.set("查找 %s：首次出现在第 %d 条，共 %d 件" % (
                    found_label, find["first_index"], find["total_count"]))
                for entry_index, item_id, iid in self._item_rows:
                    if entry_index == find["first_index"] and item_id == find["item"]:
                        parent = self.tree.parent(iid)
                        if parent:
                            self.tree.see(parent)
                        self.tree.selection_set(iid)
                        self.tree.focus(iid)
                        break
            else:
                self.status_var.set("查找 %s：前 %d 条内未出现" % (
                    found_label, len(result["entries"])))
        else:
            self.status_var.set("完成：%d 条宝库掉落。" % len(result["entries"]))

    def _copy_text(self):
        if not self.result:
            return
        lang = self.predictor.language(self.result["version"])
        text = format_result_text(self.result, lang)
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update()
        self.status_var.set("已复制结果文本到剪贴板。")

    def _export_json(self):
        if not self.result:
            return
        initial = "vault-loot_%s_%s_%s.json" % (
            self.result["version"], self.result["vault"], self.result["seed"])
        path = filedialog.asksaveasfilename(
            parent=self.root, title="导出 JSON", initialfile=initial,
            defaultextension=".json",
            filetypes=[("JSON 文件", "*.json"), ("所有文件", "*.*")])
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.result, f, ensure_ascii=False, indent=2)
        except Exception as e:
            messagebox.showerror("导出失败", str(e), parent=self.root)
            return
        self.status_var.set("已导出：%s" % path)

    def _tk_exception(self, exc, val, tb):
        messagebox.showerror("界面错误", "".join(traceback.format_exception(exc, val, tb)),
                             parent=self.root)

    def _on_close(self):
        self.root.destroy()


def main():
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    root = tk.Tk()
    try:
        icon = os.path.join(resource_root(), "assets", "vaultloot.ico")
        if os.path.exists(icon):
            root.iconbitmap(icon)
    except Exception:
        pass
    VaultLootGui(root)
    root.mainloop()


if __name__ == "__main__":
    main()
