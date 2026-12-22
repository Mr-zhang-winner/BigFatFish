# -*- coding: utf-8 -*-
"""离线自测：依次触发两套形象的各状态并截屏，用于检查动画关键帧。
用法: python tools/autotest.py
"""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PIL import ImageGrab
from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QApplication

import main as petmain

OUT = os.path.join(ROOT, "tools", "_shots")
os.makedirs(OUT, exist_ok=True)
for f in os.listdir(OUT):
    if f.endswith(".png"):
        os.remove(os.path.join(OUT, f))


class TestPet(petmain.PetWindow):
    """自测期间屏蔽真实鼠标输入，避免测试被真人操作打断。"""

    def mousePressEvent(self, e):
        pass

    def mouseMoveEvent(self, e):
        pass

    def mouseReleaseEvent(self, e):
        pass

    def mouseDoubleClickEvent(self, e):
        pass

    def _update_click_through(self):
        self._set_click_through(True)


cfg = os.path.join(tempfile.gettempdir(), "pet_autotest_cfg.json")
try:
    os.remove(cfg)
except OSError:
    pass
app = QApplication(sys.argv)
app.setQuitOnLastWindowClosed(False)
win = TestPet(config_file=cfg)
win.show()
app.processEvents()
win._update_click_through()

win.next_walk_at = 1e9
win.next_chat_at = 1e9
win.next_emote_at = 1e9


def shot(name):
    r = win.frameGeometry()
    bbox = (max(0, r.x() - 30), max(0, r.y() - 10), r.x() + r.width() + 30, r.y() + r.height() + 10)
    im = ImageGrab.grab(bbox=bbox, all_screens=True)
    im.save(os.path.join(OUT, name + ".png"))
    print("shot %-18s skin=%-4s state=%-6s t=%.2f" % (name, win.skin, win.state, win.state_t))


drag_timer = QTimer(win)


def drag_move():
    if win.state == "drag":
        win.gx += 6
        win.gy -= 3
        win._apply_pos()


drag_timer.timeout.connect(drag_move)

steps = []


def add(delay, fn, *args):
    steps.append((delay, fn, args))


# ---------------- 形象一：浅蓝·大肥鱼
add(1.2, shot, "sky_01_idle")
add(0.05, lambda: win._menu_pat())
add(0.50, shot, "sky_02_pat")
add(2.2, lambda: win._menu_eat())
add(1.1, shot, "sky_03_eat")
add(4.6, lambda: win._menu_hop())
add(0.55, shot, "sky_04_hop")
add(1.2, lambda: win._enter_sleep())
add(2.6, shot, "sky_05_sleep")
add(0.05, lambda: win._enter_wake())
add(0.35, shot, "sky_06_wake")
add(1.6, lambda: win._enter_angry())
add(0.45, shot, "sky_07_angry")
add(2.4, lambda: win._enter_drag())
add(0.05, lambda: (win._apply_pos(force=True), drag_timer.start(16)))
add(0.45, shot, "sky_08_drag")
add(0.05, lambda: (drag_timer.stop(), win._release_drag()))
add(0.18, shot, "sky_09_fall")
add(0.85, shot, "sky_10_landed")

# ---------------- 形象二：女仆装·白饭鱼
add(0.3, lambda: win.set_skin("maid"))
add(0.45, shot, "maid_01_switch_happy")
add(1.8, shot, "maid_02_idle")
add(0.05, lambda: setattr(win, "idle_emote", ("shy", win.time + 3.0)))
add(0.25, shot, "maid_03_shy")
add(0.05, lambda: setattr(win, "idle_emote", ("confused", win.time + 3.0)))
add(0.25, shot, "maid_04_confused")
add(0.05, lambda: setattr(win, "idle_emote", ("sad", win.time + 3.0)))
add(0.25, shot, "maid_05_sad")
add(0.05, lambda: setattr(win, "idle_emote", None))
add(0.05, lambda: win._enter_pat(2.4))
add(0.50, shot, "maid_06_pat")
add(2.2, lambda: win._enter_angry())
add(0.45, shot, "maid_07_angry")
add(2.4, lambda: win._enter_eat())
add(1.0, shot, "maid_08_eat")
add(4.0, lambda: win._enter_hop())
add(0.55, shot, "maid_09_hop")
add(1.0, lambda: win._enter_sleep())
add(2.4, shot, "maid_10_sleep")
add(0.05, lambda: win._enter_wake())
add(0.35, shot, "maid_11_wake")
add(1.5, lambda: win._enter_drag())
add(0.05, lambda: (win._apply_pos(force=True), drag_timer.start(16)))
add(0.45, shot, "maid_12_drag")
add(0.05, lambda: (drag_timer.stop(), win._release_drag()))
add(0.18, shot, "maid_13_fall")
add(0.85, shot, "maid_14_landed")
add(0.1, lambda: win.set_size_factor(1.28))
add(0.35, shot, "maid_15_big")
add(0.1, lambda: win.set_size_factor(1.0))


def run(idx=0):
    if idx >= len(steps):
        QTimer.singleShot(250, app.quit)
        return
    delay, fn, args = steps[idx]

    def go():
        fn(*args)
        run(idx + 1)

    QTimer.singleShot(int(delay * 1000), go)


run()
app.exec_()
print("autotest done")