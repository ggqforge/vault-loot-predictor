"""Capture a screenshot of the demo GUI using physical screen coordinates."""
import ctypes
import os
import subprocess
import time

from PIL import ImageGrab

ROOT = r"C:\Users\ggq\Downloads\vault-loot-predictor"
PY = r"C:\Users\ggq\AppData\Local\Programs\Python\Python39\python.exe"
TITLE = "试炼密室宝库掉落预测器  v1.0.0"

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

user32 = ctypes.windll.user32


class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


proc = subprocess.Popen([PY, os.path.join(ROOT, "tools", "gui_demo.py")])
hwnd = 0
for _ in range(100):
    hwnd = user32.FindWindowW(None, TITLE)
    if hwnd:
        break
    time.sleep(0.1)
if not hwnd:
    proc.terminate()
    raise SystemExit("window not found")
print("hwnd", hwnd)
user32.ShowWindow(hwnd, 9)          # SW_RESTORE
user32.SetForegroundWindow(hwnd)
user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002)  # topmost, no move/resize
time.sleep(4.0)
rect = RECT()
user32.GetWindowRect(hwnd, ctypes.byref(rect))
print("rect", rect.left, rect.top, rect.right, rect.bottom)
img = ImageGrab.grab(bbox=(rect.left, rect.top, rect.right, rect.bottom))
img.save(os.path.join(ROOT, "assets", "screenshot.png"))
print("saved", img.size)
user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE
time.sleep(1.0)
proc.terminate()
