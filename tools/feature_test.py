# -*- coding: utf-8 -*-
import os, sys, tempfile, time as _time
sys.path.insert(0, r'C:\Users\MrZhang\Doubao\chats\2026-12-21\new-chat')
from PyQt5.QtCore import QTimer, Qt, QPoint
from PyQt5.QtGui import QCursor
from PyQt5.QtWidgets import QApplication
from PIL import ImageGrab
import main as petmain

ROOT = r'C:\Users\MrZhang\Doubao\chats\2026-12-21\new-chat'
OUT = os.path.join(ROOT, 'tools', '_feat_shots')
os.makedirs(OUT, exist_ok=True)
for f in os.listdir(OUT): os.remove(os.path.join(OUT, f))
LOG = os.path.join(ROOT, 'tools', '_feat.log')
open(LOG, 'w', encoding='utf-8').write('')
def log(s):
    with open(LOG, 'a', encoding='utf-8') as f: f.write(str(s) + '\n')

class TestPet(petmain.PetWindow):
    def mousePressEvent(self, e): pass
    def mouseMoveEvent(self, e): pass
    def mouseReleaseEvent(self, e): pass
    def mouseDoubleClickEvent(self, e): pass
    def _update_click_through(self): self._set_click_through(True)

app = QApplication(sys.argv)
app.setQuitOnLastWindowClosed(False)
cfg = os.path.join(tempfile.gettempdir(), 'pet_feat_cfg.json')
if os.path.exists(cfg): os.remove(cfg)
win = TestPet(config_file=cfg)
win.show(); app.processEvents(); win._update_click_through()
win.next_walk_at = 1e9; win.next_chat_at = 1e9; win.next_emote_at = 1e9; win.next_walk_at = 1e9
win.last_interaction = win.time

def shot(name):
    r = win.frameGeometry()
    geo = QApplication.primaryScreen().availableGeometry()
    if win.state == 'game' or name.startswith('game'):
        bbox = (geo.left() + int(geo.width()*0.15), geo.top(), geo.right() - int(geo.width()*0.15), min(geo.bottom(), r.bottom() + 40))
    elif win.state == 'hang' or name.startswith('hang'):
        bbox = (max(0, r.x()-20), max(0, geo.top()), r.x()+r.width()+20, r.y()+r.height()+10)
    else:
        bbox = (max(0, r.x()-20), max(0, r.y()-10), r.x()+r.width()+20, r.y()+r.height()+20)
    try:
        ImageGrab.grab(bbox=bbox, all_screens=True).save(os.path.join(OUT, name + '.png'))
        log('shot ' + name)
    except Exception as ex:
        log('shot fail ' + name + ' ' + str(ex))

steps = []
def step(fn): steps.append(fn)

def run_next():
    if not steps:
        log('ALL DONE'); os._exit(0)
    fn = steps.pop(0)
    fn()

def delay(ms, fn):
    QTimer.singleShot(ms, fn)

# ---------- 1. 部位点击 ----------
def t_parts():
    win.skin = 'maid'; win._enter_idle(); win.click_times.clear()
    h = win.disp_h
    pts = {'head': (win.ax, win.ay - 0.86*h), 'face': (win.ax, win.ay - 0.57*h),
           'tail': (win.ax + 0.22*h, win.ay - 0.25*h), 'body': (win.ax, win.ay - 0.25*h)}
    for name, (x, y) in pts.items():
        win._enter_idle(); win.click_times.clear()
        win.flip = 1; win._pv('idle', flip=1)
        win._press_local = QPoint(int(x), int(y))
        part = win._part_at(x, y)
        win._on_single_click()
        log(f'part {name}: detected={part} state={win.state} emote={win._emote} bubble={win.bubble["text"] if win.bubble else None}')
    next_step()
step(t_parts)

def t_parts_shot():
    win._enter_idle(); win._enter_emote('shy', 4.0, petmain.LINES_FACE_SHY[0])
    delay(450, lambda: (shot('part_shy'), delay(50, next_step)))
step(t_parts_shot)

def t_drag_dizzy():
    win._enter_idle(); win._enter_drag()
    for i in range(10):
        win._drag_prev_gx = win.gx - 0.02 * 2200.0
        win.gx += 44
        win._tick_drag(0.02)
    log(f'dizzy: val={win._dizzy:.2f} said={win._dizzy_said} bubble={win.bubble["text"] if win.bubble else None} state={win.state}')
    shot('drag_dizzy')
    # 甩飞
    win.gx = 700; win.gy = win._ground_y() - win.disp_h * 1.5
    win.drag_vx = 2100.0
    win._release_drag()
    log(f'throw: state={win.state} vx={win.vx:.0f} vy={win.vy:.0f} rot={win.fall_rot:.1f} dizzy={win._dizzy:.2f}')
    delay(180, t_throw_mid)
def t_throw_mid():
    shot('drag_throw_mid'); log(f'throw mid: gx={win.gx:.0f} vx={win.vx:.0f} rot={win.fall_rot:.0f} state={win.state}')
    delay(1600, t_after_fall)
def t_after_fall():
    log(f'after fall: state={win.state} bubble={win.bubble["text"] if win.bubble else None} gx={win.gx:.0f}')
    next_step()
step(t_drag_dizzy)

# ---------- 2. 挂在顶边荡秋千 ----------
def t_hang():
    win._enter_idle(); win._enter_drag()
    geo = QApplication.primaryScreen().availableGeometry()
    win.gx = geo.center().x(); win.gy = geo.top() + win.disp_h * 0.90
    win._tick_drag(0.016)
    log(f'hang: state={win.state} gy={win.gy:.0f} top={geo.top()} bubble={win.bubble["text"] if win.bubble else None}')
    delay(500, t_hang_shot)
def t_hang_shot():
    shot('hang_swing')
    win._press_local = QPoint(int(win.ax), int(win.ay - win.disp_h*0.6))
    win._on_single_click()
    log(f'hang click: state={win.state} bubble={win.bubble["text"] if win.bubble else None}')
    delay(1500, lambda: (log(f'hang fallen: state={win.state}'), next_step()))
step(t_hang)

# ---------- 3. 生闷气 ----------
def t_sulk():
    win._enter_idle(); win.gx = QApplication.primaryScreen().availableGeometry().left() + 330
    win._enter_sulk(); win.state_t = 0.0
    log(f'sulk target={win.sulk_target:.0f} gx={win.gx:.0f}')
    delay(900, t_sulk_shot)
def t_sulk_shot():
    log(f'sulk moving: state={win.state} gx={win.gx:.0f} target={win.sulk_target:.0f} t={win.state_t:.2f}')
    delay(3000, t_sulk_done)
def t_sulk_done():
    log(f'sulk done: gx={win.gx:.0f} pose={win._pose["pose"]} bubble={win.bubble["text"] if win.bubble else None}')
    shot('sulk_corner')
    win._press_local = QPoint(int(win.ax), int(win.ay - win.disp_h*0.6))
    win._on_single_click()
    log(f'sulk click: state={win.state} bubble={win.bubble["text"] if win.bubble else None}')
    delay(120, next_step)
step(t_sulk)

# ---------- 4. 喂食四种 + 吃撑 ----------
def t_foods(i=0):
    foods = ['rice', 'fish', 'cake', 'tea']
    if i >= len(foods):
        # 吃撑测试
        win._enter_idle(); win._eat_times = [win.time]*3
        win._enter_eat('cake')
        log(f'full: state={win.state} emote={win._emote} bubble={win.bubble["text"] if win.bubble else None}')
        delay(150, lambda: (shot('feed_full'), delay(50, next_step)))
        return
    f = foods[i]
    win._enter_idle(); win._eat_times = []; win.state_t = 0
    win._enter_eat(f)
    log(f'food {f}: state={win.state} T={petmain.FOODS[f]["T"]} bubble={win.bubble["text"] if win.bubble else None}')
    delay(650, lambda: (shot('food_' + f), log(f'food {f} fx particles={len(win.particles)} kinds={set(p.kind for p in win.particles)}'), delay(80, lambda: t_foods(i+1))))
step(t_foods)

# ---------- 5. 夜晚早困 ----------
def t_night():
    win._enter_idle(); win.last_interaction = win.time - 30.0
    orig = petmain.PetWindow._is_night
    petmain.PetWindow._is_night = staticmethod(lambda: True)
    delay(150, lambda: t_night2(orig))
def t_night2(orig):
    log(f'night: state={win.state} night_asleep={win._night_asleep} bubble={win.bubble["text"] if win.bubble else None}')
    petmain.PetWindow._is_night = staticmethod(orig)
    delay(100, next_step)
step(t_night)

# ---------- 6. 鼠标跟随 ----------
def t_look():
    win._enter_idle(); win.last_interaction = win.time
    win.next_walk_at = win.time + 999; win.next_chat_at = win.time + 999
    QCursor.setPos(int(win.gx + 260), int(win.gy - 200))
    delay(700, t_look2)
def t_look2():
    log(f'look: look_x={win._look_x:.2f} look_y={win._look_y:.2f} dx={win._pose["dx"]:.1f} rot={win._pose["rot"]:.1f} flip={win._pose["flip"]}')
    shot('look_follow')
    next_step()
step(t_look)

# ---------- 7. 接白米饭小游戏 ----------
game_state = {'on': False, 'n': 0}
def t_game_start():
    win._enter_idle()
    win._start_game()
    log(f'game start: state={win.state} overlay={win._game_overlay is not None}')
    game_state['on'] = True
    QCursor.setPos(int(win.gx), int(win.gy - win.disp_h * 0.5))
    delay(300, t_game_drive)
def t_game_drive():
    g = win._game
    if g is None:
        log('game unexpectedly ended'); return
    # 模拟按住鼠标：把光标移到最低的米粒正下方
    if g['grains']:
        gr = max(g['grains'], key=lambda z: z['y'])
        x = gr.get('draw_x', gr['x'])
        if win._game_hold:
            QCursor.setPos(int(x), int(win.gy - win.disp_h * 0.5))
    if not win._game_hold:
        win._game_hold = True
        win._pressing = True
    game_state['n'] += 1
    if game_state['n'] == 45:
        shot('game_mid')
        log(f'game mid: score={g["score"]} caught={g["caught"]} missed={g["missed"]} combo={g["combo"]} grains={len(g["grains"])} t={g["t"]:.1f}')
    if game_state['n'] < 200 and g['t'] > 1.0:
        delay(25, t_game_drive)
    else:
        log(f'game before end: score={g["score"]} t={g["t"]:.2f}')
        g['t'] = 0.02
        delay(200, t_game_end)
def t_game_end():
    log(f'game end: state={win.state} score_best={win.best_game} bubble={win.bubble["text"] if win.bubble else None} emote={win._emote}')
    shot('game_end_reaction')
    win._game_hold = False; win._pressing = False
    delay(120, t_game_tier)
def t_game_tier():
    # 强制各档位反应检查
    for sc in (3, 15, 30, 45):
        win._start_game(); win._game['score'] = sc; win._game['t'] = 0.01
        win._tick_game(0.016)
        tier = next(n for th, n in petmain.GAME_TIERS if sc >= th)
        log(f'tier score={sc}: tier={tier} state={win.state} emote={win._emote} bubble={win.bubble["text"] if win.bubble else None}')
        win._enter_idle()
    delay(100, next_step)
step(t_game_start)

def finish():
    log('ALL DONE')
    os._exit(0)

win._enter_idle()
delay(400, run_next)
# 用 timer 驱动 next_step：每个 step 自行安排下一次调用
def _dummy(): pass
# 简化：把 steps 串成 pipeline
def next_step():
    QTimer.singleShot(20, run_next)
app.exec_()
