# -*- coding: utf-8 -*-
"""端到端鼠标测试：真实启动桌宠进程，用系统级鼠标事件验证
点击（摸头）→ 双击（干饭）→ 按住拖动（拎起/落地）→ 右键菜单。
截图保存到 tools/_shots_e2e/。
"""
import ctypes
import os
import subprocess
import sys
import time

from PIL import ImageGrab
from PyQt5.QtWidgets import QApplication

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "tools", "_shots_e2e")
os.makedirs(OUT, exist_ok=True)
for f in os.listdir(OUT):
    if f.endswith(".png"):
        os.remove(os.path.join(OUT, f))

user32 = ctypes.windll.user32
LEFTDOWN, LEFTUP, RIGHTDOWN, RIGHTUP = 0x0002, 0x0004, 0x0008, 0x0010
VK_ESCAPE = 0x1B

app = QApplication([])
geo = app.primaryScreen().availableGeometry()
print("available geometry:", geo.x(), geo.y(), geo.width(), geo.height())

gx = geo.center().x() + geo.width() * 0.22
gy = geo.bottom() - 8
body = (int(gx), int(gy - 96))  # 角色躯干附近（不透明区域）

old = ctypes.wintypes.POINT() if hasattr(ctypes, "wintypes") else None
import ctypes.wintypes as wt
cur = wt.POINT()
user32.GetCursorPos(ctypes.byref(cur))


def move(x, y):
    user32.SetCursorPos(int(x), int(y))


def down(flag=LEFTDOWN):
    user32.mouse_event(flag, 0, 0, 0, 0)


def shot(name):
    box = (max(0, int(gx - 400)), max(0, int(gy - 470)), min(geo.right(), int(gx + 380)), min(geo.bottom() + 40, int(gy + 120)))
    im = ImageGrab.grab(bbox=box, all_screens=True)
    im.save(os.path.join(OUT, name + ".png"))
    print("  shot", name, flush=True)


env = dict(os.environ)
env["APPDATA"] = os.path.join(ROOT, "tools", "_e2e_appdata")
os.makedirs(env["APPDATA"], exist_ok=True)
proc = subprocess.Popen([sys.executable, os.path.join(ROOT, "main.py")], cwd=ROOT, env=env)
try:
    time.sleep(2.2)
    shot("01_startup_idle")

    # ---- 1) 悬停到角色身上，验证鼠标穿透被解除（无报错即可，再点一下）
    print("hover body", body)
    move(*body)
    time.sleep(0.25)

    # ---- 2) 单击 = 摸头（click timer 250ms 后进入 pat）
    down(); time.sleep(0.05); down(LEFTUP)
    time.sleep(0.55)
    shot("02_single_click_pat")
    time.sleep(2.2)

    # ---- 3) 双击 = 干饭
    down(); time.sleep(0.04); down(LEFTUP)
    time.sleep(0.09)
    down(); time.sleep(0.04); down(LEFTUP)
    time.sleep(0.8)
    shot("03_double_click_eat")
    time.sleep(4.6)

    # ---- 4) 按住拖动：先移动再按下，缓慢向右上方拖
    move(*body); time.sleep(0.25)
    down(); time.sleep(0.06)
    for i in range(1, 31):
        move(body[0] + i * 6, body[1] - i * 3)
        time.sleep(0.016)
    time.sleep(0.15)
    shot("04_dragging")
    down(LEFTUP)
    time.sleep(0.16)
    shot("05_released_falling")
    time.sleep(0.75)
    shot("06_landed")

    # ---- 5) 右键菜单
    body2 = (int(body[0] + 30 * 6), int(gy - 96))
    move(*body2); time.sleep(0.25)
    down(RIGHTDOWN); time.sleep(0.05); down(RIGHTUP)
    time.sleep(0.5)
    shot("07_context_menu")
    user32.keybd_event(VK_ESCAPE, 0, 0, 0); time.sleep(0.05); user32.keybd_event(VK_ESCAPE, 0, 2, 0)
    time.sleep(0.3)
    shot("08_after_menu")
finally:
    for f in (LEFTUP, RIGHTUP):
        try:
            down(f)
        except Exception:
            pass
    move(cur.x, cur.y)
    proc.terminate()
    try:
        proc.wait(timeout=3)
    except Exception:
        proc.kill()
print("e2e done")