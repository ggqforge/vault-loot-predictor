#!/usr/bin/env python3
"""Build the Windows single-file GUI executable with PyInstaller.

Requirements: Python 3.9+ with tkinter, and `pip install pyinstaller`.
Run:  python build_exe.py
"""
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))


def main():
    os.chdir(ROOT)
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onefile", "--windowed",
        "--name", "VaultLootPredictor",
        "--icon", os.path.join("assets", "vaultloot.ico"),
        "--add-data", "data;data",
        "--add-data", "assets;assets",
        "--paths", ".",
        "vault_loot.py",
    ]
    print(" ".join(cmd))
    subprocess.check_call(cmd)
    dist = os.path.join(ROOT, "dist", "VaultLootPredictor.exe")
    if not os.path.exists(dist):
        raise SystemExit("build finished but exe is missing: " + dist)
    print("built:", dist, "size:", os.path.getsize(dist))


if __name__ == "__main__":
    main()
