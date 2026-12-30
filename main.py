# -*- coding: utf-8 -*-
"""
大肥鱼（哦鲸鲸）桌面宠物

交互：
  左键单击   摸不同部位不同反应：头顶=摸头开心 / 脸=害羞 / 尾巴=生气 / 身体=摸摸
  左键双击   喂大白饭（干饭咀嚼）
  按住拖动   拎起来（悬空摇晃），快速甩动会晕头转向、松手按速度飞出去
  拖到屏幕顶边  抓住屏幕边缘荡秋千，点一下才松手掉下来
  右键       菜单（摸头 / 喂食四种 / 跳一个 / 睡觉 / 叫醒 / 接白米饭小游戏 / 回家 / 大小 / 形象 / 帮助 / 退出）
  托盘图标   显示-隐藏 / 菜单
  自动行为   呼吸并跟随鼠标转头倾身；白天自己走路散步，深夜 23:00-6:00 会早早犯困打瞌睡；
             长时间没人理她会走到屏幕角落生闷气，摸一下才哄好；偶尔自言自语
  小游戏     接白米饭：从屏幕上方掉落白米饭，按住肥鱼左右拖动接住，按得分给出不同反应
"""
import ctypes
import datetime
import json
import math
import os
import queue
import random
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import webbrowser
import zipfile
from collections import deque

from PyQt5.QtCore import QElapsedTimer, QEvent, QPoint, QPointF, QRectF, QSize, Qt, QTime, QTimer
from PyQt5.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QIcon,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QLinearGradient,
    QRadialGradient,
    qAlpha,
)
from PyQt5.QtWidgets import (
    QAction,
    QActionGroup,
    QApplication,
    QCheckBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QSystemTrayIcon,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)


def _log_pet_error(text):
    """把未捕获异常写到 %APPDATA%/OhJingJingPet/error.log，方便排查静默退出。"""
    try:
        import traceback
        log_dir = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "OhJingJingPet")
        os.makedirs(log_dir, exist_ok=True)
        with open(os.path.join(log_dir, "error.log"), "a", encoding="utf-8") as f:
            f.write("[%s]\n%s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), text))
    except Exception:
        pass


def _pet_excepthook(tp, val, tb):
    import traceback
    _log_pet_error("".join(traceback.format_exception(tp, val, tb)))


sys.excepthook = _pet_excepthook

if getattr(sys, "frozen", False):
    # PyInstaller 打包后：资源既可能在 onefile 的临时解包目录，也可能在 exe 同级目录
    BASE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(sys.executable)))
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSET_DIR = os.path.join(BASE_DIR, "assets")

# ---------------------------------------------------------------- 版本与更新
APP_VERSION = "1.3.0"
GITHUB_REPO = "Mr-zhang-winner/BigFatFish"
RELEASES_API_URL = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
RELEASES_PAGE_URL = f"https://github.com/{GITHUB_REPO}/releases"
UPDATE_USER_AGENT = f"OhJingJingPet-Updater/{APP_VERSION}"

# 精灵图以 512px 身高制作，屏幕上按 BASE_H * size_factor 显示
SPRITE_BASE_H = 512
BASE_H = 230

SIZE_PRESETS = [("小", 0.78), ("中", 1.0), ("大", 1.28)]

# 各姿势相对脚底锚点的微调（占显示身高的比例，x, y）
POSE_OFFSET = {
    "idle": (0.0, 0.0),
    "drag": (0.0, 0.0),
    "pat": (0.0, 0.0),
    "eat": (0.0, 0.0),
    "sleep": (0.0, 0.0),
    "angry": (0.0, 0.0),
    "jump": (0.0, 0.0),
}

# 圣诞装扮（圣诞帽 + 红围巾）：锚点为立绘图片内的比例坐标 (fx, fy, 配件宽度/立绘高度, 旋转角)
XMAS_HAT_POS = {
    "maid": {
        "_default": (0.478, 0.215, 0.56, 0),
        "drag": (0.31, 0.36, 0.50, 0),
        "eat": (0.44, 0.205, 0.535, 0),
        "eat_fish": (0.44, 0.205, 0.535, 0),
        "eat_cake": (0.44, 0.205, 0.535, 0),
        "eat_tea": (0.44, 0.205, 0.535, 0),
        "jump": (0.47, 0.195, 0.56, 0),
        "sleep": (0.30, 0.20, 0.535, -34),
        "hang": (0.47, 0.40, 0.42, 0),
        "walk_a": (0.315, 0.19, 0.515, 0),
        "walk_b": (0.360, 0.185, 0.515, 0),
        "walk_c": (0.300, 0.19, 0.515, 0),
        "walk_d": (0.320, 0.19, 0.515, 0),
        "walk_e": (0.335, 0.19, 0.515, 0),
        "kb": (0.43, 0.285, 0.69, 0),
        "kb_sleep": (0.45, 0.345, 0.69, -10),
    },
    "sky": {
        "_default": (0.491, 0.21, 0.54, 0),
        "drag": (0.30, 0.325, 0.485, 0),
        "eat": (0.48, 0.20, 0.515, 0),
        "eat_fish": (0.48, 0.20, 0.515, 0),
        "eat_cake": (0.48, 0.20, 0.515, 0),
        "eat_tea": (0.48, 0.20, 0.515, 0),
        "jump": (0.52, 0.19, 0.53, 0),
        "sleep": (0.40, 0.19, 0.525, -26),
        "hang": (0.47, 0.40, 0.42, 0),
        "walk_a": (0.305, 0.19, 0.495, 0),
        "walk_b": (0.345, 0.185, 0.495, 0),
        "walk_c": (0.335, 0.19, 0.495, 0),
        "walk_d": (0.315, 0.19, 0.495, 0),
        "walk_e": (0.350, 0.19, 0.495, 0),
        "kb": (0.43, 0.285, 0.65, 0),
        "kb_sleep": (0.45, 0.34, 0.65, -10),
    },
}
XMAS_SCARF_POS = {
    "maid": {
        "_default": (0.478, 0.495, 0.31, 0),
        "eat": None, "eat_fish": None, "eat_cake": None, "eat_tea": None,
        "drag": None, "hang": None, "sleep": None,
        "walk_a": (0.315, 0.49, 0.315, 0),
        "walk_b": (0.360, 0.48, 0.315, 0),
        "walk_c": (0.300, 0.49, 0.315, 0),
        "walk_d": (0.320, 0.49, 0.315, 0),
        "walk_e": (0.335, 0.49, 0.315, 0),
        "kb": None,
        "kb_sleep": None,
    },
    "sky": {
        "_default": (0.491, 0.492, 0.295, 0),
        "eat": None, "eat_fish": None, "eat_cake": None, "eat_tea": None,
        "drag": None, "hang": None, "sleep": None,
        "walk_a": (0.305, 0.49, 0.30, 0),
        "walk_b": (0.345, 0.48, 0.30, 0),
        "walk_c": (0.335, 0.49, 0.30, 0),
        "walk_d": (0.315, 0.49, 0.30, 0),
        "walk_e": (0.350, 0.49, 0.30, 0),
        "kb": None,
        "kb_sleep": None,
    },
}
XMAS_HAT_AX, XMAS_HAT_AY = 0.45, 0.945
XMAS_SCARF_AX, XMAS_SCARF_AY = 0.47, 0.2719
# 醒狮帽（醒狮头套）：锚点为帽底正中 (0.5, 0.96)
LION_HAT_POS = {
    "maid": {
        "_default": (0.48, 0.345, 0.61, 0),
        "drag": (0.31, 0.48, 0.56, 0),
        "eat": (0.44, 0.315, 0.59, 0),
        "eat_fish": (0.44, 0.315, 0.59, 0),
        "eat_cake": (0.44, 0.315, 0.59, 0),
        "eat_tea": (0.44, 0.315, 0.59, 0),
        "jump": (0.47, 0.305, 0.61, 0),
        "sleep": (0.30, 0.31, 0.59, -34),
        "hang": (0.47, 0.465, 0.47, 0),
        "walk_a": (0.315, 0.30, 0.56, 0),
        "walk_b": (0.360, 0.295, 0.56, 0),
        "walk_c": (0.300, 0.30, 0.56, 0),
        "walk_d": (0.320, 0.30, 0.56, 0),
        "walk_e": (0.335, 0.30, 0.56, 0),
        "kb": (0.43, 0.405, 0.74, 0),
        "kb_sleep": (0.45, 0.465, 0.72, -10),
    },
    "sky": {
        "_default": (0.48, 0.34, 0.60, 0),
        "drag": (0.30, 0.435, 0.54, 0),
        "eat": (0.48, 0.31, 0.57, 0),
        "eat_fish": (0.48, 0.31, 0.57, 0),
        "eat_cake": (0.48, 0.31, 0.57, 0),
        "eat_tea": (0.48, 0.31, 0.57, 0),
        "jump": (0.52, 0.30, 0.58, 0),
        "sleep": (0.40, 0.30, 0.58, -26),
        "hang": (0.47, 0.465, 0.47, 0),
        "walk_a": (0.305, 0.30, 0.54, 0),
        "walk_b": (0.345, 0.295, 0.54, 0),
        "walk_c": (0.335, 0.30, 0.54, 0),
        "walk_d": (0.315, 0.30, 0.54, 0),
        "walk_e": (0.350, 0.30, 0.54, 0),
        "kb": (0.43, 0.405, 0.70, 0),
        "kb_sleep": (0.45, 0.46, 0.68, -10),
    },
}
LION_HAT_AX, LION_HAT_AY = 0.5, 0.96
# 侧身走路专用的醒狮帽侧面版位置（朝向与走路立绘一致，运行时随 flip 一起翻转）
LION_HAT_SIDE_POS = {
    "maid": {
        "walk_a": (0.330, 0.245, 0.47, 0),
        "walk_b": (0.375, 0.240, 0.47, 0),
        "walk_c": (0.315, 0.245, 0.47, 0),
        "walk_d": (0.335, 0.245, 0.47, 0),
        "walk_e": (0.350, 0.245, 0.47, 0),
    },
    "sky": {
        "walk_a": (0.320, 0.245, 0.46, 0),
        "walk_b": (0.360, 0.240, 0.46, 0),
        "walk_c": (0.350, 0.245, 0.46, 0),
        "walk_d": (0.330, 0.245, 0.46, 0),
        "walk_e": (0.365, 0.245, 0.46, 0),
    },
}

# ---------------------------------------------------------------- 台词
LINES_PAT = [
    "哦鲸鲸～被摸头了…",
    "嘿嘿…再摸一下嘛",
    "哼，才不是喜欢被摸呢…",
    "唔…手法还不错哦鲸鲸～",
    "摸头可以，别弄乱我发型啦！",
    "今天也要元气满满！",
]
LINES_ANGRY = [
    "别戳啦！要生气了！",
    "哼！再戳我就不理你了！",
    "哦鲸鲸！！过分！",
    "你、你干嘛一直戳我！",
]
LINES_DRAG = [
    "哇——放我下来！",
    "哦鲸鲸…别拎着我啦！",
    "尾巴、尾巴要翘起来了！",
    "呜…头好晕…",
]
LINES_LAND = [
    "呼…安全落地！",
    "哦鲸鲸…下次轻点放！",
    "哼，我自己也能站好！",
]
LINES_EAT = [
    "干饭啦！大白饭最香了～",
    "啊呜一大口！",
    "白米饭…嘿嘿…真香…",
]
LINES_EAT_END = [
    "嗝…吃饱啦！",
    "满足…哦鲸鲸～",
    "下顿还想吃大白饭…",
]
LINES_SLEEP = [
    "呼…那我睡一会儿…",
    "唔…有点困了…哦鲸鲸…",
]
LINES_WAKE = [
    "唔…干嘛吵醒我…",
    "哦鲸鲸…我还想睡…",
    "嗯…我醒了我醒了…",
]
LINES_TEASER_START = [
    "哦鲸鲸！逗猫棒？下面吊的是……饭团！！",
    "饭团在动！我来啦——",
    "哼，用饭团钓我？我追！",
]
LINES_TEASER_ANGRY = [
    "太高了啦！够不到！",
    "哼！举那么高，故意馋我！",
    "讨厌！手放低一点嘛！",
    "哦鲸鲸！！我生气了！",
]
LINES_TEASER_REACH = [
    "够到啦！啊呜！",
    "再低一点点嘛～",
    "嘿嘿，差点就咬到了！",
]
LINES_TEASER_CATCH = [
    "抓住饭团啦！啊呜啊呜…真香！",
    "哈哈，饭团到手！开吃！",
    "啊呜！饭团真好吃～",
]
LINES_TEASER_LOW = [
    "饭团！别跑！",
    "哦鲸鲸～追上了！",
    "嘿嘿，开饭啦！",
]
LINES_TEASER_END = [
    "不玩逗猫棒啦～",
    "呼…追得我好累…",
    "下次饭团放低一点哦！",
]
LINES_HOP = ["嘿咻！", "蹦一个～", "哦鲸鲸！开心！"]
LINES_HOME = ["回家咯～", "哦鲸鲸，回去站好！"]
LINES_CHAT = [
    "哦鲸鲸…",
    "好想吃大白饭…",
    "摸鱼时间到了吧…",
    "今天也要认真干活哦…",
    "（盯着你发呆）",
    "哦鲸鲸？在忙什么呢…",
]
LINES_SKIN = [
    "换好衣服啦～哦鲸鲸！",
    "这套女仆装怎么样？",
    "哦鲸鲸～新形象登场！",
]
LINES_XMAS_ON = [
    "圣诞快乐！哦鲸鲸～戴上圣诞帽啦！",
    "圣诞装扮穿好啦，给你比个心！",
    "哦鲸鲸！今天是会下雪的圣诞肥鱼～",
]
LINES_XMAS_OFF = [
    "圣诞装扮先收起来啦～",
    "好啦，换回平时的样子～",
]
LINES_LION_ON = [
    "咚咚锵！醒狮帽戴上，哦鲸鲸～",
    "醒狮肥鱼登场！新年好运都归你！",
    "咚咚锵～小狮子来给你拜年啦！",
]
LINES_LION_OFF = [
    "醒狮帽先摘下来啦～",
    "小狮子收起，换回平时的样子～",
]
# ---- 新增互动台词
LINES_FACE_SHY = [
    "诶、诶？！别、别戳人家的脸啦…",
    "呜…脸好烫…被戳得脸红啦…",
    "哦鲸鲸…脸不可以乱捏的…",
]
LINES_BODY = [
    "嘿嘿…戳肚肚干嘛啦～",
    "哦鲸鲸？我就站在这儿呀…",
    "软乎乎的对不对～",
]
LINES_TAIL = [
    "尾、尾巴不能碰！！",
    "呀——别摸尾巴！那是敏感部位！",
    "哦鲸鲸！再碰尾巴就咬你哦！",
]
LINES_DIZZY = [
    "呜哇…转…转圈了…",
    "哦鲸鲸…世界在转…",
    "别、别甩啦…头晕…",
]
LINES_HANG = [
    "抓稳啦～在上面荡秋千！",
    "哦鲸鲸～上面风景不错嘛！",
    "嘿！像不像挂着的鲸鱼干？",
]
LINES_HANG_DROP = [
    "哦鲸鲸！手滑了——",
    "哇哇放我下来——",
]
LINES_HANG_SWING = [
    "嘿咻——荡起来咯！",
    "哦鲸鲸～飞得好高！",
    "再荡高一点～再高一点！",
    "呼呼～荡秋千最好玩啦！",
]
# 秋千立绘几何：顶部两根绳子分别挂到屏幕上沿两侧，不交汇于一点。
# PIV_X：挂点（两绳中点）相对立绘原画中线的水平比例偏移；
# HIDDEN：立绘顶端藏到屏幕上沿之外的比例（保证左右大摆时绳头都在屏幕外，不会露出断口）。
HANG_PIV_X = {"maid": 0.0220, "sky": 0.0686}
HANG_HIDDEN = {"maid": 0.0712, "sky": 0.0644}
# 键盘模式办公桌立绘整体显示比例（相对普通立绘，避免桌子/人物显得过大）
KB_SCALE = 0.84
LINES_FORGIVE = [
    "好啦好啦…原谅你一次！",
    "哼…那、那你下次早点来陪我嘛…",
    "哦鲸鲸…其实我早就没那么生气啦～",
]
LINES_SULK = [
    "哼…都不理我…我去角落生闷气！",
    "哦鲸鲸…被冷落了…我自己待会儿…",
]
LINES_SLEEP_NIGHT = [
    "哈啊…好晚了…我先睡了哦…",
    "唔…夜深了…哦鲸鲸…晚安…",
]
LINES_NIGHT_CHAT = [
    "这么晚还不睡呀…",
    "熬夜会变成熊猫眼的哦…",
    "夜深了，哦鲸鲸…早点休息…",
    "（打了个小小的哈欠）",
    "呼…有点困了…",
]
LINES_FULL = [
    "吃不下了吃不下了…肚子圆滚滚了…",
    "呜…再吃就要变成大肥鱼了…",
    "嗝…真的装不下啦…",
]
LINES_GAME_START = [
    "接白米饭大赛开始啦！按住我左右拖动，接住掉下来的一碗碗白米饭～",
    "小游戏开始！按着我往左往右跑，接住掉下来的白米饭～",
]
LINES_GAME_MILESTONE = [
    "哦鲸鲸！越来越顺手了！",
    "接得好爽！继续继续～",
    "哇哇哇！白米饭都往我嘴里掉！",
]
LINES_GAME_AMAZING = [
    "哦鲸鲸！！一碗接一碗，接了 {n} 碗白米饭！我是白米饭之王！",
    "大丰收！{n} 碗白米饭，今晚不用饿肚子啦！",
]
LINES_GAME_GREAT = [
    "接了 {n} 碗白米饭！满满一肚子，好开心～",
    "{n} 碗！不错不错，哦鲸鲸～",
]
LINES_GAME_NORMAL = [
    "嗯…{n} 碗，还行吧～",
    "{n} 碗…下次手再快点就好了！",
]
LINES_GAME_POOR = [
    "呜…才接到 {n} 碗…好饿…",
    "{n} 碗…白米饭都飞走了…",
]
# 喂食种类：不同食物有不同的吃法节奏、台词和飘散特效
FOODS = {
    "rice": {
        "label": "大白饭", "T": 4.4, "chew": 4.6, "sym": "✦",
        "start": LINES_EAT, "end": LINES_EAT_END,
    },
    "fish": {
        "label": "小鱼干", "T": 3.2, "chew": 6.6, "sym": "✦",
        "start": ["小鱼干！咸香咸香的～", "啊呜！脆脆的小鱼干！"],
        "end": ["嚼嚼嚼…有点咸但好香！", "哦鲸鲸～吃完想喝水…"],
    },
    "cake": {
        "label": "草莓蛋糕", "T": 4.2, "chew": 4.0, "sym": "♥",
        "start": ["哇！是草莓蛋糕！", "甜甜的～哦鲸鲸！"],
        "end": ["奶油…太幸福了…", "甜到心里啦～"],
    },
    "tea": {
        "label": "珍珠奶茶", "T": 3.8, "chew": 3.4, "sym": "♪",
        "start": ["咕噜咕噜…珍珠奶茶！", "先吸一口珍珠～"],
        "end": ["嗝…喝饱了…甜甜的", "珍珠好Q弹呀～"],
    },
}
LINES_KB_TYPING = [
    "噼里啪啦…我也在认真敲代码！",
    "你敲一下，我敲一下～",
    "哒哒哒…这行代码写得真顺！",
    "哦鲸鲸！键盘手感不错嘛～",
    "别停别停，我跟着你一起敲！",
]
LINES_KB_MOUSE = [
    "鼠标往那边移啦～我跟着看！",
    "点这里点这里…哦鲸鲸！",
    "你在找哪个按钮呀？",
    "鼠标晃来晃去，我眼睛都跟着转了～",
]
LINES_KB_REST = [
    "……你忙完啦？我在这儿陪你哦～",
    "歇一会儿吧，喝口水再继续～",
    "（趴在桌上等你回来）",
]
LINES_KB_ON = [
    "键盘模式启动！你敲键盘、动鼠标，我也坐在电脑前一起忙～",
    "一起办公吧！你敲键盘我就跟着敲，你动鼠标我就握鼠标～",
]
LINES_KB_OFF = [
    "好～我从电脑桌前站起来啦！",
    "下班咯～键盘不敲啦！",
]
LINES_KB_WAKE = [
    "唔…！我没睡！我一直在陪你！",
    "啊——醒啦醒啦，继续继续～",
    "我就眯了一小会儿……你回来啦！",
]
# 键盘模式里键盘和鼠标都安静超过这么久，就趴在桌上睡着
KB_SLEEP_AFTER = 30.0
# 各皮肤在“办公桌立绘”里键盘、鼠标的大致位置（占图片宽高比例；鼠标在键盘左侧，她用右手握鼠标）
KB_KEY_POS = {"maid": (0.47, 0.79), "sky": (0.49, 0.80)}
KB_MOUSE_POS = {"maid": (0.29, 0.83), "sky": (0.35, 0.83)}
KB_SLEEP_ZZZ = {"maid": (0.56, 0.18), "sky": (0.58, 0.16)}

GAME_DURATION = 30.0
GAME_TIERS = ((38, "amazing"), (22, "great"), (10, "normal"), (0, "poor"))
# 额外表情（仅在有对应立绘的皮肤上触发）：害羞 / 疑惑 / 难过 / 惊讶
EMOTE_LINES = {
    "shy": ["诶嘿…被、被看到了…", "哦鲸鲸…有点不好意思…"],
    "confused": ["哦鲸鲸？怎么了…", "嗯…？我脸上有东西吗…"],
    "sad": ["呜…想吃白饭了…", "哦鲸鲸…好饿…"],
    "wake": ["诶？！吓我一跳！", "哦鲸鲸！怎么了怎么了！"],
}
HELP_TEXT = ("左键点我：点头顶摸头 / 点脸害羞 / 点尾巴会生气\n"
             "双击：喂大白饭\n按住拖动：拎起来；拖到屏幕顶边会荡秋千；甩太快会头晕\n"
             "右键：喂小鱼干/蛋糕/奶茶、接白米饭/弹弓/羽毛球/魔法棒打靶/弹球打砖块/打地鼠小游戏、让肥鱼去放烟花、肥鱼抛硬币（正反决定）、逗猫棒（吊饭团）、圣诞装扮、醒狮帽、键盘模式、今日陪伴报告、健康提醒设置、检查更新\n"
             "健康提醒：久坐/喝水/护眼会弹出小卡片提醒，可设开关、间隔和提醒时段（默认周一到周六 8:30–11:30、14:00–17:30，法定节假日也提醒，其他时间不提醒）\n"
             "键盘模式：我坐在小电脑桌前，你敲键盘我就敲键盘，你动鼠标我就握鼠标；太久没动静我会趴在桌上打瞌睡，一敲键盘或动鼠标就醒\n"
             "右键最下面可以重启大肥鱼或退出\n"
             "太久不理我，我会去角落生闷气哦")

MENU_QSS = """
QMenu {
    background-color: #ffffff;
    border: 1px solid #b9d0ef;
    padding: 5px 4px;
    font-family: "Microsoft YaHei";
    font-size: 10pt;
}
QMenu::item {
    padding: 6px 26px 6px 16px;
    border-radius: 5px;
    color: #2b3a55;
    background: transparent;
}
QMenu::item:selected { background-color: #dbeafe; color: #1d4ed8; }
QMenu::item:disabled { color: #a9b6c9; }
QMenu::separator { height: 1px; background: #e3edf9; margin: 4px 8px; }
QMenu::indicator { width: 14px; height: 14px; }
"""


# ---------------------------------------------------------------- 小工具
def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def lerp(a, b, k):
    return a + (b - a) * k


def config_path():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "OhJingJingPet", "config.json")


# ---------------------------------------------------------------- 陪伴统计 & 健康提醒
STATS_SCHEMA_VERSION = 1
DEFAULT_REMINDERS = {
    "stand": {"on": True, "min": 60},
    "water": {"on": True, "min": 60},
    "eye": {"on": True, "min": 20},
}
REMINDER_LIMITS = {"stand": (15, 180), "water": (15, 180), "eye": (10, 120)}
GAME_LABELS = {
    "rice": "接白米饭", "bomb": "弹弹堂", "sling": "弹弓弹肥鱼",
    "badminton": "打羽毛球", "magic": "魔法棒打靶", "breakout": "弹球打砖块",
    "whack": "打地鼠",
}
REMINDER_SPECS = {
    "stand": {
        "title": "起来走走吧", "sub": "大肥鱼 · 久坐提醒",
        "msg": "已经连续专注很久啦！站起来伸个懒腰、走两步，让身体放松一下。",
        "primary": "起来走走了", "secondary": "10 分钟后再提醒",
        "say": "坐太久啦，起来走两步吧～",
        "done": "起来活动过啦，身体轻松多了吧～",
    },
    "water": {
        "title": "该喝水啦", "sub": "大肥鱼 · 喝水提醒",
        "msg": "忙起来容易忘记喝水～去接一杯温水，顺便活动一下肩膀吧。",
        "primary": "喝过了，记一杯", "secondary": "10 分钟后再提醒",
        "say": "忙了这么久，该喝口水啦～",
        "done": "咕咚咕咚～记下一杯水啦，今天第 {n} 杯！",
    },
    "eye": {
        "title": "让眼睛歇 20 秒", "sub": "大肥鱼 · 护眼提醒",
        "msg": "看向 6 米外（或窗外），放松眼睛 20 秒，大肥鱼陪你一起数～",
        "primary": "开始远眺 20 秒", "secondary": "10 分钟后再提醒",
        "say": "看屏幕好久啦，让眼睛歇 20 秒吧～",
        "done": "眼睛休息好啦～看东西是不是更清楚啦？",
    },
}


DEFAULT_REMINDER_SCHEDULE = {
    "on": True,
    # 周一 ~ 周日（默认周一到周六提醒，周日不提醒）
    "days": [True, True, True, True, True, True, False],
    # 允许提醒的时间段（开始含、结束不含）
    "periods": [{"start": "08:30", "end": "11:30"}, {"start": "14:00", "end": "17:30"}],
    "holidays": True,          # 法定节假日也按同样时段提醒
    "extra_dates": [],         # 额外提醒日期（YYYY-MM-DD），用于补充未内置的放假日期
}


def _date_span(start, end):
    a = datetime.date.fromisoformat(start)
    b = datetime.date.fromisoformat(end)
    out = []
    while a <= b:
        out.append(a.strftime("%Y-%m-%d"))
        a += datetime.timedelta(days=1)
    return out


# 国务院办公厅公布的法定节假日放假日期（含调休连休的周末）
REMINDER_HOLIDAYS = set()
for _hs, _he in (
    # 2026 年
    ("2026-01-01", "2026-01-03"),
    ("2026-02-15", "2026-02-23"),
    ("2026-04-04", "2026-04-06"),
    ("2026-05-01", "2026-05-05"),
    ("2026-06-19", "2026-06-21"),
    ("2026-09-25", "2026-09-27"),
    ("2026-10-01", "2026-10-07"),
    # 2027 年
    ("2027-01-01", "2027-01-03"),
    ("2027-02-05", "2027-02-13"),
    ("2027-04-03", "2027-04-05"),
    ("2027-05-01", "2027-05-05"),
    ("2027-06-09", "2027-06-09"),
    ("2027-09-15", "2027-09-15"),
    ("2027-10-01", "2027-10-07"),
):
    REMINDER_HOLIDAYS.update(_date_span(_hs, _he))


def _hhmm_to_min(text, default_min):
    try:
        parts = str(text).strip().split(":")
        h, m = int(parts[0]), int(parts[1])
        if 0 <= h < 24 and 0 <= m < 60:
            return h * 60 + m
    except Exception:
        pass
    return default_min


def _min_to_hhmm(mins):
    mins = int(clamp(mins, 0, 23 * 60 + 59))
    return f"{mins // 60:02d}:{mins % 60:02d}"


def normalize_schedule(raw):
    """整理提醒时段设置；缺项按默认规则（周一到周六 08:30–11:30、14:00–17:30，法定节假日也提醒）。"""
    raw = raw if isinstance(raw, dict) else {}
    d = DEFAULT_REMINDER_SCHEDULE
    out = {"on": bool(raw.get("on", d["on"])), "holidays": bool(raw.get("holidays", d["holidays"]))}
    days_src = raw.get("days")
    if isinstance(days_src, list) and len(days_src) == 7:
        out["days"] = [bool(x) for x in days_src]
    else:
        out["days"] = list(d["days"])
    periods = []
    rawp = raw.get("periods")
    if isinstance(rawp, list):
        for item in rawp:
            if not isinstance(item, dict):
                continue
            s = _hhmm_to_min(item.get("start"), 8 * 60 + 30)
            e = _hhmm_to_min(item.get("end"), 11 * 60 + 30)
            if s < e:
                periods.append({"start": _min_to_hhmm(s), "end": _min_to_hhmm(e)})
    if not periods:
        periods = [dict(p) for p in d["periods"]]
    out["periods"] = periods
    extras = []
    rawd = raw.get("extra_dates")
    if isinstance(rawd, (list, tuple, set)):
        for x in rawd:
            try:
                dt = datetime.datetime.strptime(str(x).strip(), "%Y-%m-%d").date()
                extras.append(dt.strftime("%Y-%m-%d"))
            except Exception:
                pass
    out["extra_dates"] = sorted(set(extras))
    return out


def parse_extra_dates(text):
    """把逗号/空格分隔的日期字符串转成 YYYY-MM-DD 列表；有非法日期时抛 ValueError。"""
    if isinstance(text, (list, tuple)):
        tokens = [str(x) for x in text]
    else:
        tokens = str(text or "").replace("，", ",").replace("、", ",").replace("\n", ",").split(",")
    out = []
    bad = []
    for tok in tokens:
        tok = tok.strip()
        if not tok:
            continue
        try:
            dt = datetime.datetime.strptime(tok, "%Y-%m-%d").date()
            out.append(dt.strftime("%Y-%m-%d"))
        except Exception:
            bad.append(tok)
    if bad:
        raise ValueError("、".join(bad))
    return sorted(set(out))


def normalize_reminders(raw):
    """把配置里的提醒设置整理成固定结构，缺项补默认值并限幅。"""
    out = {}
    raw = raw if isinstance(raw, dict) else {}
    for k, d in DEFAULT_REMINDERS.items():
        src = raw.get(k)
        src = src if isinstance(src, dict) else {}
        lo, hi = REMINDER_LIMITS[k]
        try:
            m = int(src.get("min", d["min"]))
        except Exception:
            m = d["min"]
        out[k] = {"on": bool(src.get("on", d["on"])), "min": int(clamp(m, lo, hi))}
    return out


def new_day_stats():
    return {
        "companion": 0.0, "active": 0.0, "longest_focus": 0.0, "rests": 0,
        "hourly": [0.0] * 24, "feeds": 0, "games": 0,
        "game_rounds": {}, "game_best": {},
        "coin_flips": 0, "coin_heads": 0, "coin_tails": 0,
        "water": 0, "stand": 0, "eye": 0,
    }


def merge_day_stats(d):
    base = new_day_stats()
    if not isinstance(d, dict):
        return base
    for k, v in base.items():
        if k not in d:
            d[k] = v
        elif isinstance(v, dict) and not isinstance(d.get(k), dict):
            d[k] = v
        elif k == "hourly":
            h = d.get(k)
            if not isinstance(h, list) or len(h) != 24:
                d[k] = [0.0] * 24
    return d


def load_stats_file(path):
    data = {"version": STATS_SCHEMA_VERSION, "days": {}}
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        if isinstance(raw, dict) and isinstance(raw.get("days"), dict):
            data = raw
    except Exception:
        pass
    days = data.get("days")
    if not isinstance(days, dict):
        days = {}
    # 只保留形如 YYYY-MM-DD 的日期键，并补齐缺省字段
    clean = {}
    for k, v in days.items():
        if isinstance(k, str) and len(k) == 10 and isinstance(v, dict):
            clean[k] = merge_day_stats(v)
    data["days"] = clean
    data["version"] = STATS_SCHEMA_VERSION
    return data


def save_stats_file(path, data):
    try:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
        return True
    except Exception:
        return False


def today_key(offset_days=0):
    return (datetime.date.today() + datetime.timedelta(days=offset_days)).strftime("%Y-%m-%d")


def get_idle_seconds():
    """Windows 下读取系统自上次键盘/鼠标输入以来的秒数；失败时按 0 处理。"""
    if os.name != "nt":
        return 0.0
    try:
        class _LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]

        lii = _LASTINPUTINFO()
        lii.cbSize = ctypes.sizeof(_LASTINPUTINFO)
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        if not user32.GetLastInputInfo(ctypes.byref(lii)):
            return 0.0
        tick = kernel32.GetTickCount() & 0xFFFFFFFF
        diff = (tick - lii.dwTime) & 0xFFFFFFFF
        return max(0.0, diff / 1000.0)
    except Exception:
        return 0.0


def fmt_minutes(sec):
    """把秒数格式化成好读的时长文本。"""
    m = int(round(float(sec or 0.0) / 60.0))
    if m < 1:
        return "不足 1 分钟" if float(sec or 0.0) > 0 else "0 分钟"
    if m < 60:
        return f"{m} 分钟"
    h, mm = divmod(m, 60)
    return f"{h} 小时" if mm == 0 else f"{h} 小时 {mm:02d} 分"


class Particle:
    __slots__ = ("x", "y", "vx", "vy", "grav", "ttl", "age", "text", "color", "size", "grow", "kind")

    def __init__(self, x, y, vx, vy, ttl, text="", color=(127, 184, 240), size=14,
                 grav=0.0, grow=0.0, kind="text"):
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.grav = grav
        self.ttl, self.age = ttl, 0.0
        self.text, self.color, self.size = text, color, size
        self.grow = grow
        self.kind = kind


# 修饰键不冒键帽（Shift/Ctrl/Alt/Win/Caps 等）
_VK_MODIFIERS = {0x10, 0x11, 0x12, 0x14, 0x5B, 0x5C, 0x90, 0x91,
                 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5}
_VK_SPECIAL = {
    0x20: "空", 0x0D: "↵", 0x08: "⌫", 0x09: "⇥",
    0x25: "←", 0x26: "↑", 0x27: "→", 0x28: "↓",
    0x2E: "删", 0x2D: "插", 0x24: "Home", 0x23: "End",
}


def _vk_label(vk):
    """虚拟键码 → 键帽上的短文字；修饰键返回 None（忽略）。"""
    if vk in _VK_MODIFIERS:
        return None
    if 0x41 <= vk <= 0x5A:
        return chr(vk)
    if 0x30 <= vk <= 0x39:
        return chr(vk)
    if 0x60 <= vk <= 0x69:
        return str(vk - 0x60)          # 小键盘数字
    if vk in _VK_SPECIAL:
        return _VK_SPECIAL[vk]
    if 0x70 <= vk <= 0x7B:
        return "F%d" % (vk - 0x6F)
    return None


class WinKeyboardHook:
    """Windows 全局低级键盘钩子（WH_KEYBOARD_LL）：只旁听按键，不拦截不干扰正常输入。

    在独立线程里跑 GetMessage 循环，回调只把虚拟键码丢进队列，主线程定时取走。
    """

    WH_KEYBOARD_LL = 13
    WM_KEYDOWN = 0x0100
    WM_SYSKEYDOWN = 0x0104
    WM_QUIT = 0x0012
    LLKHF_INJECTED = 0x10

    def __init__(self, queue):
        self.queue = queue
        self._thread = None
        self._tid = None
        self._hook = None
        self._proc_ref = None
        self._ready = threading.Event()
        self.ok = False

    def start(self):
        if sys.platform != "win32":
            return False
        if self._thread is not None:
            return self.ok
        self._thread = threading.Thread(target=self._run, name="OhJingJingKbHook", daemon=True)
        self._thread.start()
        self._ready.wait(1.5)
        return self.ok

    def stop(self):
        if self._hook:
            try:
                ctypes.windll.user32.UnhookWindowsHookEx(ctypes.c_void_p(self._hook))
            except Exception:
                pass
            self._hook = None
        tid = self._tid
        if tid:
            try:
                ctypes.windll.user32.PostThreadMessageW(tid, self.WM_QUIT, 0, 0)
            except Exception:
                pass
        th = self._thread
        if th is not None and th.is_alive():
            th.join(0.4)
        self._thread = None
        self.ok = False

    def _run(self):
        from ctypes import wintypes

        class KBDLLHOOKSTRUCT(ctypes.Structure):
            _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD),
                        ("flags", wintypes.DWORD), ("time", wintypes.DWORD),
                        ("dwExtraInfo", ctypes.c_void_p)]

        class MSG(ctypes.Structure):
            _fields_ = [("hwnd", wintypes.HWND), ("message", wintypes.UINT),
                        ("wParam", wintypes.WPARAM), ("lParam", wintypes.LPARAM),
                        ("time", wintypes.DWORD), ("pt", wintypes.POINT)]

        try:
            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
            LRESULT = ctypes.c_ssize_t
            HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
            user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
            user32.SetWindowsHookExW.restype = ctypes.c_void_p
            user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
            user32.CallNextHookEx.restype = LRESULT
            user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
            user32.UnhookWindowsHookEx.restype = wintypes.BOOL
            user32.GetMessageW.argtypes = [ctypes.POINTER(MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
            user32.GetMessageW.restype = wintypes.BOOL
            kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
            kernel32.GetModuleHandleW.restype = wintypes.HMODULE
            kernel32.GetCurrentThreadId.restype = wintypes.DWORD

            self._tid = kernel32.GetCurrentThreadId()
            q = self.queue

            def _proc(nCode, wParam, lParam):
                try:
                    if nCode == 0 and wParam in (0x0100, 0x0104):
                        kb = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                        if not (kb.flags & 0x10):        # 过滤模拟/注入按键
                            q.append(int(kb.vkCode))
                except Exception:
                    pass
                return user32.CallNextHookEx(None, nCode, wParam, lParam)

            self._proc_ref = HOOKPROC(_proc)
            hmod = kernel32.GetModuleHandleW(None)
            self._hook = user32.SetWindowsHookExW(self.WH_KEYBOARD_LL, self._proc_ref, hmod, 0)
            self.ok = bool(self._hook)
            self._ready.set()
            if not self._hook:
                return
            msg = MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
            if self._hook:
                user32.UnhookWindowsHookEx(ctypes.c_void_p(self._hook))
                self._hook = None
        except Exception:
            self._ready.set()
            self.ok = False


# ---------------------------------------------------------------- 主窗口
class PetWindow(QWidget):
    def __init__(self, config_file=None):
        super().__init__()
        self.cfg_file = config_file or config_path()

        # ---- 资源（多套形象，每套含若干动作立绘）
        with open(os.path.join(ASSET_DIR, "sprites.json"), "r", encoding="utf-8") as f:
            self.meta = json.load(f)
        self.skins = {}
        for sid, sinfo in self.meta["skins"].items():
            raw = {}
            for pose, info in sinfo["sprites"].items():
                pm = QPixmap(os.path.join(ASSET_DIR, info["file"].replace("/", os.sep)))
                if pm.isNull():
                    raise RuntimeError("无法加载精灵图: " + info["file"])
                raw[pose] = pm
            self.skins[sid] = {"label": sinfo["label"], "raw": raw, "pm": {}, "size": {}, "anchor": {}}
        self.skin_order = list(self.skins.keys())
        self.skin = self.skin_order[0]
        # 圣诞装扮配件（透明 PNG）
        self._xmas_hat = QPixmap(os.path.join(ASSET_DIR, "game", "xmas_hat.png"))
        self._xmas_scarf = QPixmap(os.path.join(ASSET_DIR, "game", "xmas_scarf.png"))
        self._xmas_scarf_side = QPixmap(os.path.join(ASSET_DIR, "game", "xmas_scarf_side.png"))
        self._lion_hat = QPixmap(os.path.join(ASSET_DIR, "game", "lion_hat.png"))
        self._lion_hat_side = QPixmap(os.path.join(ASSET_DIR, "game", "lion_hat_side.png"))
        # 正面醒狮帽拆成前后两层：前层（狮脸+白毛边）盖在头上，后层（帽口内衬/底部绒毛/铃铛）压在头发后面
        self._lion_hat_front = QPixmap(os.path.join(ASSET_DIR, "game", "lion_hat_front.png"))
        self._lion_hat_back = QPixmap(os.path.join(ASSET_DIR, "game", "lion_hat_back.png"))
        # 键盘模式立绘较宽（坐在电脑桌前），预计算所需最大宽高比用于加宽窗口
        self.kb_aspect = 1.16
        for sid, sinfo in self.meta["skins"].items():
            for pose, info in sinfo["sprites"].items():
                if pose.startswith("kb_") and info.get("h"):
                    self.kb_aspect = max(self.kb_aspect, float(info["w"]) / float(info["h"]) + 0.03)

        # ---- 配置
        self.size_factor = 1.0
        self.best_game = 0
        self.best_bomb = 0
        self.best_sling = 0
        self.best_badminton = 0
        self.best_magic = 0
        self.best_breakout = 0
        self.best_whack = 0
        self.kb_mode = False
        self.xmas = True
        self.lion_hat = False
        self._xmas_snow_acc = 0.0
        saved_x = None
        self.reminders = normalize_reminders(None)
        self.reminder_schedule = normalize_schedule(None)
        try:
            with open(self.cfg_file, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            self.size_factor = clamp(float(cfg.get("size", 1.0)), 0.6, 1.6)
            self.best_game = int(cfg.get("best_game", 0) or 0)
            self.best_bomb = int(cfg.get("best_bomb", 0) or 0)
            self.best_sling = int(cfg.get("best_sling", 0) or 0)
            self.best_badminton = int(cfg.get("best_badminton", 0) or 0)
            self.best_magic = int(cfg.get("best_magic", 0) or 0)
            self.best_breakout = int(cfg.get("best_breakout", 0) or 0)
            self.best_whack = int(cfg.get("best_whack", 0) or 0)
            self.kb_mode = bool(cfg.get("kb_mode", False))
            self.xmas = bool(cfg.get("xmas", True))
            self.lion_hat = bool(cfg.get("lion_hat", False))
            if self.lion_hat:
                self.xmas = False
            self.reminders = normalize_reminders(cfg.get("reminders"))
            self.reminder_schedule = normalize_schedule(cfg.get("reminder_schedule"))
            saved_x = cfg.get("x")
            saved_skin = cfg.get("skin")
            if saved_skin in self.skins:
                self.skin = saved_skin
        except Exception:
            pass

        # ---- 状态
        self.state = "idle"
        self.state_t = 0.0
        self.time = 0.0

        # ---- 陪伴统计 & 健康提醒状态
        self.stats_file = os.path.join(os.path.dirname(os.path.abspath(self.cfg_file)), "stats.json")
        self.stats = load_stats_file(self.stats_file)
        self._stats_day = today_key()
        self._stats_tick_acc = 0.0
        self._stats_save_acc = 0.0
        self._stats_dirty = False
        self._stats_streak = 0.0
        self._report_dialog = None
        self._reminder_card = None
        self._rem_next = {}
        self._rem_init_due()
        self.flip = 1
        self.bubble = None
        self.particles = []
        self.last_interaction = 0.0
        self.next_walk_at = 12.0
        self.next_chat_at = 9.0
        self.click_times = []
        self.drag_vx = 0.0
        self._drag_rot = 0.0
        self._drag_prev_gx = 0.0
        self.vy = 0.0
        self.fall_rot = 0.0
        self.squash = 0.0
        self.walk_dir = 1
        self.walk_dur = 3.0
        self.pat_dur = 2.4
        self._pat_acc = 0.0
        self._eat_end_said = False
        self._z_acc = 0.0
        self._frame = None
        self._click_through = None
        self._hwnd = None
        self._pressing = False
        self._maybe_drag = False
        self._ignore_mouse_until_release = False
        self._mouse_grabbed = False
        self._press_global = QPoint()
        self._grab_dx = 0.0
        self._grab_dy = 0.0
        self._menu_open = False
        self._last_pos = None
        self._head_y = 100.0
        self._cursor = QCursor.pos()
        self._font_cache = {}
        self.idle_emote = None
        self.next_emote_at = 14.0

        # ---- 新增互动状态
        self.vx = 0.0                      # 松手甩飞时的水平速度
        self._dizzy = 0.0                  # 拖拽甩晕程度 0~1
        self._dizzy_said = False
        self._dizzy_acc = 0.0
        self._look_x = 0.0                 # 平滑后的“看向鼠标”偏移
        self._look_y = 0.0
        self._near_said_at = -99.0
        self._press_local = QPoint(-1, -1)
        self.food = "rice"
        self._eat_times = []               # 近期喂食时间，用于“吃撑了”
        self._emote = None                 # ("pose", 时长, 是否抖动)
        self.sulk_target = None            # 生闷气时的角落位置
        self._sulk_said = False
        self._hang_x = 0.0
        self._game = None                  # 小游戏状态字典
        self._game_overlay = None
        self._coin_overlay = None
        self._bomb_overlay = None
        self._badminton_overlay = None
        self._game_hold = False
        self._game_x = 0.0                 # 游戏里走路循环的连续相位
        self._game_vx = 0.0
        self._game_dir = 1
        self._night_asleep = False

        # ---- 键盘模式状态
        self._kb_events = deque()          # 键盘钩子线程塞进来的虚拟键码
        self._kb_hook = None
        self._kb_last_pos = self._cursor
        self._kb_type_t = -99.0            # 最近一次敲键盘的时间
        self._kb_mouse_t = -99.0           # 最近一次动鼠标的时间
        self._kb_key_pulse = 0.0           # 敲键盘的按压弹动强度 1→0
        self._kb_mouse_dx = 0.0            # 平滑后的鼠标横向速度
        self._kb_chat_t = -99.0
        self._kb_active = False
        self._kb_rest_said = False
        self._kb_typing = False
        self._kb_phase = 0
        self._kb_phase_t = 0.0
        self._kb_mouse_dir = 0
        self._kb_enter_t = -99.0
        self._kb_asleep = False
        self._kb_zzz_t = 0.0

        # ---- 逗猫棒（吊饭团）状态
        self._teaser_overlay = None
        self._teaser_zone = "low"
        self._teaser_walk_phase = 0.0
        self._teaser_jump_active = False
        self._teaser_jump_t = 0.0
        self._teaser_jump_hit = False
        self._teaser_angry_said = False
        self._teaser_next_angry_say = 0.0
        self._teaser_next_low_say = 0.0
        self._teaser_sweet_said = -99.0

        # ---- 自动更新状态
        self._update_checking = False
        self._update_dialog = None
        self._update_dismissed = None
        self._update_poll_timer = None
        self._update_repeat_timer = None
        self._update_result = None

        # ---- 窗口属性
        self.setWindowTitle("大肥鱼桌宠")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setCursor(Qt.PointingHandCursor)

        # ---- 尺寸 & 位置
        self._apply_size()
        geo = self._geo()
        ground = self._ground_y()
        if saved_x is not None:
            try:
                gx = float(saved_x)
            except Exception:
                gx = geo.center().x() + geo.width() * 0.22
        else:
            gx = geo.center().x() + geo.width() * 0.22
        self.gx = clamp(gx, geo.left() + 40, geo.right() - 40)
        self.gy = ground
        self._apply_pos(force=True)

        # ---- 菜单
        self.menu = self._build_menu()
        self._tray = None
        self._build_tray()

        # ---- 定时器
        self._click_timer = QTimer(self)
        self._click_timer.setSingleShot(True)
        self._click_timer.setInterval(250)
        self._click_timer.timeout.connect(self._on_single_click)

        self._clock = QElapsedTimer()
        self._clock.start()
        self._last_t = time.perf_counter()
        self._prewarm_text()
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.PreciseTimer)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)
        if self.kb_mode:
            self._enter_kb(announce=False)

    def _prewarm_text(self):
        """提前加载字体和符号字形，避免第一次弹气泡/飘爱心时卡顿一下。"""
        try:
            img = QImage(16, 16, QImage.Format_ARGB32_Premultiplied)
            p = QPainter(img)
            p.setFont(self._font(14))
            p.drawText(0, 12, "哦鲸鲸♥♡♪✦Z…")
            p.end()
        except Exception:
            pass

    # ------------------------------------------------------------ 屏幕 / 几何
    def _geo(self):
        scr = QApplication.screenAt(QPoint(int(self.gx), int(self.gy))) if hasattr(self, "gx") else None
        if scr is None:
            scr = QApplication.primaryScreen()
        return scr.availableGeometry()

    def _ground_y(self):
        geo = QApplication.primaryScreen().availableGeometry()
        return geo.bottom() - 8

    def _apply_size(self):
        self.disp_h = int(BASE_H * self.size_factor)
        self.sf = self.disp_h / float(SPRITE_BASE_H)
        self.W = max(236, int(self.disp_h * 1.16))
        if getattr(self, "kb_mode", False):
            # 办公桌立绘很宽：窗口加宽到能完整放下整张桌子（按实际显示比例换算）
            self.W = max(self.W, int(math.ceil(self.disp_h * KB_SCALE * getattr(self, "kb_aspect", 1.42))) + 10)
        if getattr(self, "state", "") == "hang":
            # 荡秋千时挥得开：临时加宽窗口，避免大摆时裙摆/头发被裁切
            self.W = max(self.W, int(self.disp_h * 1.9))
        self.bubble_h = max(84, int(84 * self.ui_scale()))
        self.pet_area_h = int(self.disp_h * 1.08)
        self.H = self.bubble_h + self.pet_area_h + 26
        self.ax = self.W / 2.0
        self.ay = self.bubble_h + self.pet_area_h
        self.setFixedSize(self.W, self.H)
        for sid, skin in self.skins.items():
            sinfo = self.meta["skins"][sid]["sprites"]
            skin["pm"] = {}
            skin["size"] = {}
            skin["anchor"] = {}
            for pose, pm in skin["raw"].items():
                w = max(1, round(pm.width() * self.sf))
                h = max(1, round(pm.height() * self.sf))
                skin["pm"][pose] = pm.scaled(w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
                skin["size"][pose] = (w, h)
                # 精灵图底部锚点的水平偏移（缺省为图片水平中线；走路帧用原画布中线居中）
                skin["anchor"][pose] = float(sinfo.get(pose, {}).get("ax", pm.width() / 2.0)) * self.sf

    @staticmethod
    def ui_scale():
        """界面字号相对缩放（跟随系统 DPI 逻辑像素即可，这里固定 1）。"""
        return 1.0

    def _apply_pos(self, force=False):
        x = int(round(self.gx - self.ax))
        y = int(round(self.gy - self.ay))
        if force or self._last_pos != (x, y):
            self._last_pos = (x, y)
            self.move(x, y)

    @staticmethod
    def _now():
        return time.perf_counter()

    # ------------------------------------------------------------ 托盘与菜单
    def _build_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        icon = QIcon(self._skin_pix("pat"))
        tray = QSystemTrayIcon(icon, self)
        tray.setToolTip("大肥鱼桌宠（哦鲸鲸）\n双击托盘图标显示/隐藏")
        tray.setContextMenu(self.menu)
        tray.activated.connect(self._on_tray_activated)
        tray.show()
        self._tray = tray

    def _on_tray_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.setVisible(not self.isVisible())
            if self.isVisible():
                self.raise_()

    def _build_menu(self):
        m = QMenu(self)
        m.setStyleSheet(MENU_QSS)
        m.addAction("摸摸头", self._menu_pat)
        fsub = m.addMenu("喂食")
        fsub.setStyleSheet(MENU_QSS)
        for key in ("rice", "fish", "cake", "tea"):
            fsub.addAction(FOODS[key]["label"], lambda checked=False, k=key: self._menu_eat(k))
        m.addAction("跳一个", self._menu_hop)
        m.addAction("玩游戏：接白米饭", self._menu_game)
        m.addAction("玩游戏：愤怒的小鸟·弹弓弹肥鱼", lambda checked=False: self._menu_bomb_game("sling"))
        m.addAction("玩游戏：弹弹堂·扔 token 炸弹", lambda checked=False: self._menu_bomb_game("bomb"))
        m.addAction("玩游戏：打羽毛球", lambda checked=False: self._menu_badminton())
        m.addAction("玩游戏：魔法棒打靶（手眼协调）", lambda checked=False: self._menu_magic_game())
        m.addAction("玩游戏：桌面弹球打砖块", lambda checked=False: self._menu_breakout())
        m.addAction("玩游戏：打地鼠（肥鱼版）", lambda checked=False: self._menu_whack_game())
        m.addAction("让肥鱼去放烟花", lambda checked=False: self._menu_fireworks())
        m.addAction("肥鱼抛硬币（正反帮你做决定）", lambda checked=False: self._menu_coin())
        self._teaser_action = QAction("逗猫棒（吊一个饭团）", self, checkable=True)
        self._teaser_action.setChecked(False)
        self._teaser_action.triggered.connect(self._set_teaser)
        m.addAction(self._teaser_action)
        self._xmas_action = QAction("圣诞装扮（圣诞帽+红围巾）", self, checkable=True)
        self._xmas_action.setChecked(self.xmas)
        self._xmas_action.triggered.connect(self._toggle_xmas)
        m.addAction(self._xmas_action)
        self._lion_action = QAction("醒狮帽（醒狮头套）", self, checkable=True)
        self._lion_action.setChecked(self.lion_hat)
        self._lion_action.triggered.connect(self._toggle_lion_hat)
        m.addAction(self._lion_action)
        self._kb_action = QAction("键盘模式（坐在电脑前一起办公）", self, checkable=True)
        self._kb_action.setChecked(self.kb_mode)
        self._kb_action.triggered.connect(self._set_kb_mode)
        m.addAction(self._kb_action)
        m.addSeparator()
        m.addAction("今日陪伴报告", self._menu_daily_report)
        m.addAction("健康提醒设置…", self._menu_reminder_settings)
        m.addSeparator()
        m.addAction("哄她睡觉", self._menu_sleep)
        m.addAction("叫醒她", self._menu_wake)
        m.addAction("回家（站到屏幕底边）", self._menu_home)
        m.addSeparator()
        sub = m.addMenu("大小")
        sub.setStyleSheet(MENU_QSS)
        self._size_group = QActionGroup(self)
        self._size_group.setExclusive(True)
        self._size_actions = []
        for label, factor in SIZE_PRESETS:
            act = QAction(label, self, checkable=True)
            act.setChecked(abs(factor - self.size_factor) < 1e-6)
            act.triggered.connect(lambda checked=False, f=factor: self.set_size_factor(f))
            self._size_group.addAction(act)
            sub.addAction(act)
            self._size_actions.append((factor, act))
        ssub = m.addMenu("形象")
        ssub.setStyleSheet(MENU_QSS)
        self._skin_group = QActionGroup(self)
        self._skin_group.setExclusive(True)
        self._skin_actions = []
        for sid in self.skin_order:
            act = QAction(self.skins[sid]["label"], self, checkable=True)
            act.setChecked(sid == self.skin)
            act.triggered.connect(lambda checked=False, s=sid: self.set_skin(s))
            self._skin_group.addAction(act)
            ssub.addAction(act)
            self._skin_actions.append((sid, act))
        m.addAction("使用帮助", self._menu_help)
        m.addAction(f"检查更新（当前 v{APP_VERSION}）", self._menu_check_update)
        m.addSeparator()
        m.addAction("重启大肥鱼", self._restart_now)
        m.addAction("退出", self._quit)
        m.aboutToShow.connect(self._on_menu_show)
        m.aboutToHide.connect(self._on_menu_hide)
        return m

    def _on_menu_show(self):
        self._menu_open = True
        if self.state == "teaser":
            # 打开菜单时先收起逗猫棒，避免竿尖追着菜单乱跑
            self._stop_teaser(announce=False)
        for factor, act in self._size_actions:
            act.setChecked(abs(factor - self.size_factor) < 1e-6)
        for sid, act in self._skin_actions:
            act.setChecked(sid == self.skin)
        if getattr(self, "_kb_action", None) is not None:
            self._kb_action.setChecked(self.kb_mode)
        if getattr(self, "_teaser_action", None) is not None:
            self._teaser_action.setChecked(self.state == "teaser")
        if getattr(self, "_xmas_action", None) is not None:
            self._xmas_action.setChecked(self.xmas)
        if getattr(self, "_lion_action", None) is not None:
            self._lion_action.setChecked(self.lion_hat)

    def _on_menu_hide(self):
        self._menu_open = False

    def _show_menu(self, global_pos):
        self._menu_open = True
        self.menu.popup(global_pos)

    # ------------------------------------------------------------ 菜单动作
    def _cancel_game(self):
        """中止进行中的小游戏（切换菜单动作时调用）。"""
        if self.state == "teaser":
            self._stop_teaser(announce=False)
        if self.state == "bombgame":
            self._close_bomb_overlay()
            return
        if self.state == "badminton":
            self._close_badminton_overlay()
            return
        if self.state == "magicgame":
            self._close_magic_overlay()
            return
        if self.state == "breakout":
            self._close_breakout_overlay()
            return
        if self.state == "whackgame":
            self._close_whack_overlay()
            return
        if self.state == "fireworks":
            self._close_fireworks_overlay()
            return
        if self.state == "coin":
            self._close_coin_overlay()
            return
        if self._game is not None:
            self._close_overlay()
            self._game = None
            self._end_game_input()
            if self.state == "game":
                self._enter_idle()

    def _stop_teaser(self, announce=False, say_line=None, restore_kb=True):
        """收起逗猫棒：关掉透明覆盖层，桌宠回到普通待机（之前在键盘模式就回到电脑桌前）。"""
        ov = getattr(self, "_teaser_overlay", None)
        self._teaser_overlay = None
        if ov is not None:
            try:
                ov.hide()
                ov.close()
                ov.deleteLater()
            except Exception:
                pass
        if getattr(self, "_teaser_action", None) is not None:
            self._teaser_action.setChecked(False)
        restore = bool(getattr(self, "_teaser_restore_kb", False)) and restore_kb
        self._teaser_restore_kb = False
        if self.state == "teaser":
            self._enter_idle()
        if restore and not self.kb_mode:
            self._set_kb_mode(True, announce=False)
        if announce:
            self.say(say_line or random.choice(LINES_TEASER_END), 2.0)

    def _set_teaser(self, on=False, announce=True):
        """右键菜单开关：逗猫棒（竿尖跟鼠标，下面吊一个海苔饭团）。"""
        on = bool(on)
        if not on:
            if self.state == "teaser" or self._teaser_overlay is not None:
                self._stop_teaser(announce=announce)
            elif getattr(self, "_teaser_action", None) is not None:
                self._teaser_action.setChecked(False)
            return
        if self.state == "teaser":
            if getattr(self, "_teaser_action", None) is not None:
                self._teaser_action.setChecked(True)
            return
        if self.state in ("drag", "fall", "hang"):
            if getattr(self, "_teaser_action", None) is not None:
                self._teaser_action.setChecked(False)
            return
        # 关掉其它进行中的玩法，避免两套动画打架；记住键盘模式，收起逗猫棒后恢复
        self._teaser_restore_kb = bool(self.kb_mode or self.state == "kb")
        if self.state == "kb" or self.kb_mode:
            self._set_kb_mode(False, announce=False)
        self._cancel_game()
        if self.state == "sleep":
            self._enter_idle()
        # 回到站立姿态与标准窗口尺寸
        self.squash = 0.0
        self._apply_size()
        geo = QApplication.primaryScreen().availableGeometry()
        self.gy = self._ground_y()
        self.gx = clamp(self.gx, geo.left() + 0.5 * self.W, geo.right() - 0.5 * self.W)
        self._apply_pos(force=True)
        self._teaser_zone = "low"
        self._teaser_walk_phase = 0.0
        self._teaser_jump_active = False
        self._teaser_jump_t = 0.0
        self._teaser_jump_hit = False
        self._teaser_angry_said = False
        self._teaser_next_angry_say = 0.0
        self._teaser_next_low_say = 0.0
        self._teaser_sweet_said = -99.0
        self._set_state("teaser")
        ov = CatTeaserOverlay(self)
        ov.set_geo(geo)
        ov.show()
        ov.raise_()
        self._teaser_overlay = ov
        self.idle_emote = None
        self.last_interaction = self.time
        if getattr(self, "_teaser_action", None) is not None:
            self._teaser_action.setChecked(True)
        if announce:
            self.say(random.choice(LINES_TEASER_START), 2.4)

    def _close_bomb_overlay(self):
        ov = self._game_overlay
        self._game_overlay = None
        if ov is not None:
            try:
                ov._closing = True
                ov._timer.stop()
                ov.close()
                ov.deleteLater()
            except Exception:
                pass
        if not self.isVisible():
            self.show()
            self.raise_()
        if self.state == "bombgame":
            self._set_state("idle")
            self.last_interaction = self.time

    def _close_badminton_overlay(self):
        ov = getattr(self, "_badminton_overlay", None) or self._game_overlay
        self._badminton_overlay = None
        self._game_overlay = None
        if ov is not None:
            try:
                ov._closing = True
                ov._timer.stop()
                ov.unsetCursor()
                ov.close()
                ov.deleteLater()
            except Exception:
                pass
        if not self.isVisible():
            self.show()
            self.raise_()
        if self.state == "badminton":
            self._set_state("idle")
            self.last_interaction = self.time

    def _menu_badminton(self):
        if self.state in ("drag", "fall", "hang"):
            return
        self._start_badminton()

    def _start_badminton(self):
        if self.state in ("drag", "fall", "hang"):
            return
        if self.state == "game":
            self._cancel_game()
        if self.state == "teaser":
            self._stop_teaser(announce=False)
        if self.state == "bombgame":
            self._close_bomb_overlay()
        if self.state == "badminton":
            self._close_badminton_overlay()
        if self.state == "magicgame":
            self._close_magic_overlay()
        if self.state == "breakout":
            self._close_breakout_overlay()
        if self.state == "whackgame":
            self._close_whack_overlay()
        if self.state == "fireworks":
            self._close_fireworks_overlay()
        if self.state == "coin":
            self._close_coin_overlay()
        if self.state == "sleep":
            self._enter_wake()
        self._stop_kb_hook()
        geo = QApplication.primaryScreen().availableGeometry()
        self._set_state("badminton")
        self._game = None
        self._badminton_overlay = BadmintonOverlay(self)
        self._game_overlay = self._badminton_overlay
        self._badminton_overlay.setGeometry(geo)
        self.hide()
        self._badminton_overlay.show()
        self._badminton_overlay.raise_()
        self._badminton_overlay.activateWindow()
        self._badminton_overlay.setFocus()
        self.last_interaction = self.time

    def _on_badminton_closed(self, info):
        ov = self._game_overlay
        self._game_overlay = None
        self._badminton_overlay = None
        if ov is not None:
            try:
                ov.deleteLater()
            except Exception:
                pass
        if info:
            best_val = max(int(info.get("best", 0) or 0), int(info.get("score", 0) or 0))
            self.best_badminton = max(int(getattr(self, "best_badminton", 0) or 0), best_val)
            self._record_game("badminton", info.get("score", 0), info.get("aborted"))
        self._save_config()
        self.show()
        self.raise_()
        self._set_state("idle")
        self.last_interaction = self.time
        self._last_t = time.perf_counter()
        if info and info.get("aborted"):
            self.say("不玩啦～回来陪你！", 1.8)
        elif info:
            if info.get("win"):
                lines = ["羽毛球赢啦！哦鲸鲸～", "接得漂亮！再来一局嘛～", "哼，肥鱼的发球也不过如此！"]
                self.say(random.choice(lines), 2.6)
                self._spawn_hearts(16)
                self._enter_pat(2.2, speak=False)
            else:
                self.say("差一点点…再来一局嘛！", 2.6)
                self._enter_emote("sad" if "sad" in self.skins[self.skin]["pm"] else "angry", 2.6, None)
        else:
            self.say("不玩啦～回来陪你！", 1.8)

    def _close_magic_overlay(self):
        ov = getattr(self, "_magic_overlay", None) or self._game_overlay
        self._magic_overlay = None
        self._game_overlay = None
        if ov is not None:
            try:
                ov._closing = True
                ov._timer.stop()
                ov.unsetCursor()
                ov.close()
                ov.deleteLater()
            except Exception:
                pass
        if not self.isVisible():
            self.show()
            self.raise_()
        if self.state == "magicgame":
            self._set_state("idle")
            self.last_interaction = self.time

    def _menu_magic_game(self):
        if self.state in ("drag", "fall", "hang"):
            return
        self._start_magic_game()

    def _start_magic_game(self):
        if self.state in ("drag", "fall", "hang"):
            return
        if self.state == "game":
            self._cancel_game()
        if self.state == "teaser":
            self._stop_teaser(announce=False)
        if self.state == "bombgame":
            self._close_bomb_overlay()
        if self.state == "badminton":
            self._close_badminton_overlay()
        if self.state == "magicgame":
            self._close_magic_overlay()
        if self.state == "breakout":
            self._close_breakout_overlay()
        if self.state == "whackgame":
            self._close_whack_overlay()
        if self.state == "fireworks":
            self._close_fireworks_overlay()
        if self.state == "coin":
            self._close_coin_overlay()
        if self.state == "sleep":
            self._enter_wake()
        self._stop_kb_hook()
        geo = QApplication.primaryScreen().availableGeometry()
        self._set_state("magicgame")
        self._game = None
        self._magic_overlay = MagicGameOverlay(self)
        self._game_overlay = self._magic_overlay
        self._magic_overlay.setGeometry(geo)
        self.hide()
        self._magic_overlay.show()
        self._magic_overlay.raise_()
        self._magic_overlay.activateWindow()
        self._magic_overlay.setFocus()
        self.last_interaction = self.time

    def _on_magic_closed(self, info):
        ov = self._game_overlay
        self._game_overlay = None
        self._magic_overlay = None
        if ov is not None:
            try:
                ov.deleteLater()
            except Exception:
                pass
        if info:
            best_val = max(int(info.get("score", 0) or 0), int(info.get("best", 0) or 0))
            self.best_magic = max(int(getattr(self, "best_magic", 0) or 0), best_val)
            self._record_game("magic", info.get("score", 0), info.get("aborted"))
        self._save_config()
        self.show()
        self.raise_()
        self._set_state("idle")
        self.last_interaction = self.time
        self._last_t = time.perf_counter()
        if info and info.get("aborted"):
            self.say("不玩啦～回来陪你！", 1.8)
        elif info:
            score = int(info.get("score", 0) or 0)
            if score >= 35:
                lines = ["魔法棒挥得真准！哦鲸鲸～", "全中！手眼协调满分！", "嘿嘿，靶子都被我打跑啦～"]
                self.say(random.choice(lines), 2.6)
                self._spawn_hearts(16)
                self._enter_pat(2.2, speak=False)
            elif score >= 15:
                self.say("打得不错嘛～再来一局？", 2.4)
                self._enter_pat(1.8, speak=False)
            else:
                self.say("诶嘿…多练几次就准啦～", 2.4)
                self._enter_emote("shy" if "shy" in self.skins[self.skin]["pm"] else "pat", 2.2, None)
        else:
            self.say("不玩啦～回来陪你！", 1.8)

    def _tick_magicgame(self, dt):
        pass

    # ------------------------------------------------------------ 桌面弹球打砖块
    def _close_breakout_overlay(self):
        ov = getattr(self, "_breakout_overlay", None) or self._game_overlay
        self._breakout_overlay = None
        self._game_overlay = None
        if ov is not None:
            try:
                self.best_breakout = max(int(getattr(self, "best_breakout", 0) or 0),
                                         int(getattr(ov, "best", 0) or 0),
                                         int(getattr(ov, "score", 0) or 0))
            except Exception:
                pass
            try:
                ov._closing = True
                ov._timer.stop()
                ov.unsetCursor()
                ov.close()
                ov.deleteLater()
            except Exception:
                pass
        self._save_config()
        if not self.isVisible():
            self.show()
            self.raise_()
        if self.state == "breakout":
            self._set_state("idle")
            self.last_interaction = self.time

    def _menu_breakout(self):
        if self.state in ("drag", "fall", "hang"):
            return
        self._start_breakout()

    def _start_breakout(self):
        if self.state in ("drag", "fall", "hang"):
            return
        if self.state == "game":
            self._cancel_game()
        if self.state == "teaser":
            self._stop_teaser(announce=False)
        if self.state == "bombgame":
            self._close_bomb_overlay()
        if self.state == "badminton":
            self._close_badminton_overlay()
        if self.state == "magicgame":
            self._close_magic_overlay()
        if self.state == "breakout":
            self._close_breakout_overlay()
        if self.state == "whackgame":
            self._close_whack_overlay()
        if self.state == "fireworks":
            self._close_fireworks_overlay()
        if self.state == "coin":
            self._close_coin_overlay()
        if self.state == "sleep":
            self._enter_wake()
        self._stop_kb_hook()
        geo = QApplication.primaryScreen().availableGeometry()
        self._set_state("breakout")
        self._game = None
        self._breakout_overlay = BreakoutOverlay(self)
        self._game_overlay = self._breakout_overlay
        self._breakout_overlay.setGeometry(geo)
        self.hide()
        self._breakout_overlay.show()
        self._breakout_overlay.raise_()
        self._breakout_overlay.activateWindow()
        self._breakout_overlay.setFocus()
        self.last_interaction = self.time

    def _on_breakout_closed(self, info):
        ov = self._game_overlay
        self._game_overlay = None
        self._breakout_overlay = None
        if ov is not None:
            try:
                ov.deleteLater()
            except Exception:
                pass
        if info:
            best_val = max(int(info.get("best", 0) or 0), int(info.get("score", 0) or 0))
            self.best_breakout = max(int(getattr(self, "best_breakout", 0) or 0), best_val)
            self._record_game("breakout", info.get("score", 0), info.get("aborted"))
        self._save_config()
        self.show()
        self.raise_()
        self._set_state("idle")
        self.last_interaction = self.time
        self._last_t = time.perf_counter()
        if info and info.get("aborted"):
            self.say("不玩啦～回来陪你！", 1.8)
        elif info:
            score = int(info.get("score", 0) or 0)
            if info.get("win"):
                self.say(random.choice(["全清啦！尾巴甩得真准～", "哇！一块砖都不剩啦～", "尾巴一顶一个准！"]), 2.6)
                self._spawn_hearts(16)
                self._enter_pat(2.2, speak=False)
            elif score >= 250:
                self.say("打得不错～尾巴都甩酸啦！", 2.4)
                self._enter_pat(1.8, speak=False)
            elif score >= 100:
                self.say("手感越来越好了～再来一局？", 2.4)
                self._enter_pat(1.6, speak=False)
            else:
                self.say("诶嘿…下次把球接稳点～", 2.4)
                self._enter_emote("shy" if "shy" in self.skins[self.skin]["pm"] else "pat", 2.2, None)
        else:
            self.say("不玩啦～回来陪你！", 1.8)

    def _tick_breakout(self, dt):
        pass

    # ------------------------------------------------------------ 打地鼠（肥鱼版）
    def _close_whack_overlay(self):
        ov = getattr(self, "_whack_overlay", None) or self._game_overlay
        self._whack_overlay = None
        self._game_overlay = None
        if ov is not None:
            try:
                self.best_whack = max(int(getattr(self, "best_whack", 0) or 0),
                                      int(getattr(ov, "best", 0) or 0),
                                      int(getattr(ov, "score", 0) or 0))
            except Exception:
                pass
            try:
                ov._closing = True
                ov._timer.stop()
                ov.unsetCursor()
                ov.close()
                ov.deleteLater()
            except Exception:
                pass
        self._save_config()
        if not self.isVisible():
            self.show()
            self.raise_()
        if self.state == "whackgame":
            self._set_state("idle")
            self.last_interaction = self.time

    def _menu_whack_game(self):
        if self.state in ("drag", "fall", "hang"):
            return
        self._start_whack_game()

    def _start_whack_game(self):
        if self.state in ("drag", "fall", "hang"):
            return
        if self.state == "game":
            self._cancel_game()
        if self.state == "teaser":
            self._stop_teaser(announce=False)
        if self.state == "bombgame":
            self._close_bomb_overlay()
        if self.state == "badminton":
            self._close_badminton_overlay()
        if self.state == "magicgame":
            self._close_magic_overlay()
        if self.state == "breakout":
            self._close_breakout_overlay()
        if self.state == "whackgame":
            self._close_whack_overlay()
        if self.state == "fireworks":
            self._close_fireworks_overlay()
        if self.state == "coin":
            self._close_coin_overlay()
        if self.state == "sleep":
            self._enter_wake()
        self._stop_kb_hook()
        geo = QApplication.primaryScreen().availableGeometry()
        self._set_state("whackgame")
        self._game = None
        self._whack_overlay = WhackGameOverlay(self)
        self._game_overlay = self._whack_overlay
        self._whack_overlay.setGeometry(geo)
        self.hide()
        self._whack_overlay.show()
        self._whack_overlay.raise_()
        self._whack_overlay.activateWindow()
        self._whack_overlay.setFocus()
        self.last_interaction = self.time

    def _on_whack_closed(self, info):
        ov = self._game_overlay
        self._game_overlay = None
        self._whack_overlay = None
        if ov is not None:
            try:
                ov.deleteLater()
            except Exception:
                pass
        if info:
            best_val = max(int(info.get("best", 0) or 0), int(info.get("score", 0) or 0))
            self.best_whack = max(int(getattr(self, "best_whack", 0) or 0), best_val)
            self._record_game("whack", info.get("score", 0), info.get("aborted"))
        self._save_config()
        self.show()
        self.raise_()
        self._set_state("idle")
        self.last_interaction = self.time
        self._last_t = time.perf_counter()
        if info and info.get("aborted"):
            self.say("不玩啦～回来陪你！", 1.8)
        elif info:
            score = int(info.get("score", 0) or 0)
            if score >= 32:
                self.say(random.choice(["地鼠克星！哦鲸鲸都被你敲晕啦～", "反应好快！一下都没落空！", "咚咚咚～全中！"]), 2.6)
                self._spawn_hearts(16)
                self._enter_pat(2.2, speak=False)
            elif score >= 16:
                self.say("反应真快！敲得准准的～", 2.4)
                self._enter_pat(1.8, speak=False)
            else:
                self.say("诶嘿…我躲得可快了～再来一局？", 2.4)
                self._enter_emote("shy" if "shy" in self.skins[self.skin]["pm"] else "pat", 2.2, None)
        else:
            self.say("不玩啦～回来陪你！", 1.8)

    def _tick_whackgame(self, dt):
        pass

    # ------------------------------------------------------------ 放烟花
    def _close_fireworks_overlay(self):
        ov = getattr(self, "_fireworks_overlay", None) or self._game_overlay
        self._fireworks_overlay = None
        self._game_overlay = None
        if ov is not None:
            try:
                ov._closing = True
                ov._timer.stop()
                ov.unsetCursor()
                ov.close()
                ov.deleteLater()
            except Exception:
                pass
        if not self.isVisible():
            self.show()
            self.raise_()
        if self.state == "fireworks":
            self._set_state("idle")
            self.last_interaction = self.time

    def _menu_fireworks(self):
        if self.state in ("drag", "fall", "hang"):
            return
        self._start_fireworks()

    def _start_fireworks(self):
        if self.state in ("drag", "fall", "hang"):
            return
        if self.state == "game":
            self._cancel_game()
        if self.state == "teaser":
            self._stop_teaser(announce=False)
        if self.state == "bombgame":
            self._close_bomb_overlay()
        if self.state == "badminton":
            self._close_badminton_overlay()
        if self.state == "magicgame":
            self._close_magic_overlay()
        if self.state == "breakout":
            self._close_breakout_overlay()
        if self.state == "whackgame":
            self._close_whack_overlay()
        if self.state == "fireworks":
            self._close_fireworks_overlay()
        if self.state == "coin":
            self._close_coin_overlay()
        if self.state == "sleep":
            self._enter_wake()
        self._stop_kb_hook()
        geo = QApplication.primaryScreen().availableGeometry()
        self._set_state("fireworks")
        self._game = None
        self._fireworks_overlay = FireworksOverlay(self)
        self._game_overlay = self._fireworks_overlay
        self._fireworks_overlay.setGeometry(geo)
        self.hide()
        self._fireworks_overlay.show()
        self._fireworks_overlay.raise_()
        self._fireworks_overlay.activateWindow()
        self._fireworks_overlay.setFocus()
        self.last_interaction = self.time

    def _on_fireworks_closed(self, info):
        ov = self._game_overlay
        self._game_overlay = None
        self._fireworks_overlay = None
        if ov is not None:
            try:
                ov.deleteLater()
            except Exception:
                pass
        self._save_config()
        self.show()
        self.raise_()
        self._set_state("idle")
        self.last_interaction = self.time
        self._last_t = time.perf_counter()
        if info and int(info.get("count", 0) or 0) > 0:
            self.say(random.choice(["烟花真好看～下次再一起放！", "哇～刚才那几朵好漂亮！", "和你一起看烟花最开心啦～"]), 2.6)
            self._spawn_hearts(10)
            self._enter_pat(1.8, speak=False)
        else:
            self.say("不玩啦～回来陪你！", 1.8)

    # ------------------------------------------------------------ 抛硬币
    def _menu_coin(self):
        if self.state in ("drag", "fall", "hang"):
            return
        self._start_coin_flip()

    def _start_coin_flip(self):
        if self.state in ("drag", "fall", "hang"):
            return
        if self.state == "game":
            self._cancel_game()
        if self.state == "teaser":
            self._stop_teaser(announce=False)
        if self.state == "bombgame":
            self._close_bomb_overlay()
        if self.state == "badminton":
            self._close_badminton_overlay()
        if self.state == "magicgame":
            self._close_magic_overlay()
        if self.state == "breakout":
            self._close_breakout_overlay()
        if self.state == "whackgame":
            self._close_whack_overlay()
        if self.state == "fireworks":
            self._close_fireworks_overlay()
        if self.state == "coin":
            self._close_coin_overlay()
        if self.state == "sleep":
            self._enter_wake()
        self._stop_kb_hook()
        geo = QApplication.primaryScreen().availableGeometry()
        self._set_state("coin")
        self._game = None
        self._coin_overlay = CoinFlipOverlay(self)
        self._game_overlay = self._coin_overlay
        self._coin_overlay.setGeometry(geo)
        self.hide()
        self._coin_overlay.show()
        self._coin_overlay.raise_()
        self._coin_overlay.activateWindow()
        self._coin_overlay.setFocus()
        self.last_interaction = self.time

    def _close_coin_overlay(self):
        ov = getattr(self, "_coin_overlay", None) or self._game_overlay
        self._coin_overlay = None
        self._game_overlay = None
        if ov is not None:
            try:
                ov._closing = True
                ov._timer.stop()
                ov.unsetCursor()
                ov.close()
                ov.deleteLater()
            except Exception:
                pass
        if not self.isVisible():
            self.show()
            self.raise_()
        if self.state == "coin":
            self._set_state("idle")
            self.last_interaction = self.time

    def _on_coin_closed(self, info):
        ov = getattr(self, "_coin_overlay", None) or self._game_overlay
        self._coin_overlay = None
        self._game_overlay = None
        if ov is not None:
            try:
                ov.deleteLater()
            except Exception:
                pass
        self._save_config()
        self.show()
        self.raise_()
        self._set_state("idle")
        self.last_interaction = self.time
        self._last_t = time.perf_counter()
        last = (info or {}).get("last")
        cnt = int((info or {}).get("count", 0) or 0)
        if cnt > 0:
            self._record_coin(info or {})
        if cnt > 0 and last in ("正", "反"):
            if last == "正":
                line = random.choice(["硬币抛到正面啦～那就这么定！", "是正面！听硬币的，就选它吧～"])
            else:
                line = random.choice(["硬币抛到反面啦～那就这么定！", "是反面！听硬币的，就选它吧～"])
            self.say(line, 2.8)
            self._spawn_hearts(8)
            self._enter_pat(1.8, speak=False)
        else:
            self.say("不抛啦～回来陪你！", 1.8)

    def _menu_bomb_game(self, mode="bomb"):
        if self.state in ("drag", "fall", "hang"):
            return
        self._start_bomb_game(mode)

    def _start_bomb_game(self, mode="bomb"):
        if self.state in ("drag", "fall", "hang"):
            return
        if self.state == "game":
            self._cancel_game()
        if self.state == "teaser":
            self._stop_teaser(announce=False)
        if self.state == "bombgame":
            self._close_bomb_overlay()
        if self.state == "badminton":
            self._close_badminton_overlay()
        if self.state == "magicgame":
            self._close_magic_overlay()
        if self.state == "breakout":
            self._close_breakout_overlay()
        if self.state == "whackgame":
            self._close_whack_overlay()
        if self.state == "fireworks":
            self._close_fireworks_overlay()
        if self.state == "coin":
            self._close_coin_overlay()
        if self.state == "sleep":
            self._enter_wake()
        self._stop_kb_hook()
        geo = QApplication.primaryScreen().availableGeometry()
        self._set_state("bombgame")
        self._game = None
        self._bomb_overlay = BombGameOverlay(self, mode=mode)
        self._game_overlay = self._bomb_overlay
        self._bomb_overlay.setGeometry(geo)
        self.hide()
        self._bomb_overlay.show()
        self._bomb_overlay.raise_()
        self._bomb_overlay.activateWindow()
        self._bomb_overlay.setFocus()
        self.last_interaction = self.time

    def _on_bomb_closed(self, info):
        ov = self._game_overlay
        self._game_overlay = None
        self._bomb_overlay = None
        if ov is not None:
            try:
                ov.deleteLater()
            except Exception:
                pass
        if info:
            best_val = max(int(info.get("score", 0) or 0), int(info.get("best", 0) or 0))
            if info.get("mode") == "sling":
                self.best_sling = max(int(getattr(self, "best_sling", 0) or 0), best_val)
                self._record_game("sling", info.get("score", 0), info.get("aborted"))
            else:
                self.best_bomb = max(int(getattr(self, "best_bomb", 0) or 0), best_val)
                self._record_game("bomb", info.get("score", 0), info.get("aborted"))
        self._save_config()
        self.show()
        self.raise_()
        self._set_state("idle")
        self.last_interaction = self.time
        self._last_t = time.perf_counter()
        if info and info.get("aborted"):
            self.say("不玩啦～回来陪你！", 1.8)
        elif info:
            if info.get("win"):
                if info.get("mode") == "sling":
                    lines = ["弹弓发射大成功！偷饭团怪全被弹飞啦～", "肥鱼飞起来啦！哦鲸鲸～", "哼，看你们还偷不偷白米饭！"]
                else:
                    lines = ["偷饭团怪都被炸飞啦！哦鲸鲸～", " token 炸弹大成功！", "哼，看你们还偷不偷白米饭！"]
                self.say(random.choice(lines), 2.6)
                self._spawn_hearts(16)
                self._enter_pat(2.2, speak=False)
            else:
                self.say("米饭被偷走啦…再来一局！", 2.6)
                self._enter_emote("sad" if "sad" in self.skins[self.skin]["pm"] else "angry", 2.6, None)
        else:
            self.say("不玩啦～回来陪你！", 1.8)

    def _tick_bombgame(self, dt):
        pass

    def _menu_pat(self):
        self._cancel_game()
        if self.state in ("drag", "fall"):
            return
        if self.state == "sleep":
            self._enter_wake()
        else:
            self._enter_pat(2.6)

    def _menu_eat(self, food="rice"):
        self._cancel_game()
        if self.state in ("drag", "fall"):
            return
        if self.state == "sleep":
            self._enter_wake()
            return
        if self.state == "hang":
            return
        self._enter_eat(food)

    def _menu_game(self):
        if self.state in ("drag", "fall"):
            return
        self._start_game()

    def _menu_hop(self):
        self._cancel_game()
        if self.state in ("drag", "fall", "sleep"):
            return
        self._enter_hop()

    def _menu_sleep(self):
        self._cancel_game()
        if self.state in ("drag", "fall", "sleep"):
            return
        self._enter_sleep()

    def _menu_wake(self):
        self._cancel_game()
        if self.state == "sleep":
            self._enter_wake()

    def _menu_home(self):
        self._cancel_game()
        if self.state in ("drag", "fall"):
            return
        geo = QApplication.primaryScreen().availableGeometry()
        ground = self._ground_y()
        self.gx = geo.center().x() + geo.width() * 0.22
        self.gy = ground - self.disp_h * 0.45
        self.say(random.choice(LINES_HOME), 1.8)
        self._enter_fall(0.0, 0.0, 0.0)

    def _menu_help(self):
        self.say(HELP_TEXT, 9.0)

    # ------------------------------------------------------------ 自动更新
    def start_auto_update(self):
        """启动后自动联网检查一次新版，之后每 6 小时检查一次。"""
        try:
            cleanup_update_temp()
        except Exception:
            pass
        QTimer.singleShot(4000, lambda: self._check_update(auto=True))
        self._update_repeat_timer = QTimer(self)
        self._update_repeat_timer.timeout.connect(lambda: self._check_update(auto=True))
        self._update_repeat_timer.start(6 * 3600 * 1000)

    def _menu_check_update(self):
        if self.state in ("drag", "fall", "hang"):
            return
        self.say("我去看看 GitHub 上有没有新版本～", 2.0)
        self._check_update(manual=True)

    def _check_update(self, auto=False, manual=False):
        if getattr(self, "_update_dialog", None) is not None:
            if manual:
                try:
                    self._update_dialog.raise_()
                    self._update_dialog.activateWindow()
                except Exception:
                    pass
            return
        if getattr(self, "_update_checking", False):
            if manual:
                self.say("正在检查更新呢，稍等一下～", 1.8)
            return
        self._update_checking = True
        self._update_auto = auto
        self._update_manual = manual
        self._update_result = None

        def work():
            try:
                res = check_for_update()
            except Exception as e:
                res = {"ok": False, "error": friendly_network_error(e)}
            self._update_result = res

        threading.Thread(target=work, daemon=True, name="update-check").start()
        if self._update_poll_timer is None:
            self._update_poll_timer = QTimer(self)
            self._update_poll_timer.setInterval(120)
            self._update_poll_timer.timeout.connect(self._poll_update_check)
        self._update_poll_timer.start()

    def _poll_update_check(self):
        res = self._update_result
        if res is None:
            return
        self._update_result = None
        self._update_checking = False
        if self._update_poll_timer is not None:
            self._update_poll_timer.stop()
        auto = bool(getattr(self, "_update_auto", False))
        manual = bool(getattr(self, "_update_manual", False))
        if not res.get("ok"):
            reason = res.get("error") or "未知网络错误"
            if manual:
                self._show_update_msg(
                    QMessageBox.Warning, "检查更新失败",
                    f"没能连上更新服务器：\n{reason}\n\n请检查网络连接，或确认代理软件已开启后再试一次。",
                )
                self.say("连不上 GitHub 呀…检查下网络再试试～", 2.2)
            return
        latest = str(res.get("latest") or "")
        if res.get("has_update"):
            if auto and self._update_dismissed == latest:
                return
            if not auto:
                self.say(f"发现新版本 v{latest} 啦！", 2.2)
            self._open_update_dialog(res)
        else:
            if manual:
                self._show_update_msg(
                    QMessageBox.Information, "已经是最新版本",
                    f"当前版本 v{APP_VERSION}，已经是最新版本啦～",
                )
                self.say("已经是最新版啦～", 1.8)

    def _show_update_msg(self, icon, title, text):
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setWindowFlags(box.windowFlags() | Qt.WindowStaysOnTopHint)
        box.setIcon(icon)
        box.setText(text)
        box.setStandardButtons(QMessageBox.Ok)
        box.exec_()

    def _open_update_dialog(self, info):
        dlg = UpdateDialog(self, info)
        self._update_dialog = dlg

        def finished(_result=0, d=dlg):
            if getattr(d, "dismissed", True):
                self._update_dismissed = str(info.get("latest") or "")
            if self._update_dialog is d:
                self._update_dialog = None

        dlg.finished.connect(finished)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _apply_update_and_restart(self, new_root, tmp_dir):
        """写替换脚本并退出当前进程，由脚本等进程退出后覆盖文件并启动新版。"""
        exe = os.path.abspath(sys.executable)
        install_dir = os.path.dirname(exe)
        # 先确认安装目录可写，避免下完 100MB 才发现没权限
        probe = os.path.join(install_dir, f".update_write_test_{os.getpid()}")
        try:
            with open(probe, "w", encoding="utf-8") as f:
                f.write("ok")
            os.remove(probe)
        except Exception:
            raise RuntimeError("当前程序目录没有写入权限，请把「大肥鱼桌宠」文件夹移到桌面等可写位置后再更新")
        bat = prepare_update_script(new_root, install_dir, os.getpid(), tmp_dir)
        flags = 0
        flags |= getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        flags |= getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.Popen(
            ["cmd", "/c", bat], creationflags=flags, close_fds=True, cwd=tmp_dir,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        QTimer.singleShot(350, self._quit)

    def set_size_factor(self, factor):
        if self.state == "game":
            self._cancel_game()
        self.size_factor = factor
        self._apply_size()
        ground = self._ground_y()
        geo = QApplication.primaryScreen().availableGeometry()
        self.gx = clamp(self.gx, geo.left() + 0.3 * self.W, geo.right() - 0.3 * self.W)
        if self.state not in ("drag", "fall"):
            self.gy = ground
        self._apply_pos(force=True)

    def set_skin(self, sid):
        if sid not in self.skins or sid == self.skin:
            return
        if self.state == "game":
            self._cancel_game()
        self.skin = sid
        self.idle_emote = None
        if self.state == "sleep":
            self._enter_wake()
        elif self.state not in ("drag", "fall"):
            self._enter_pat(1.6, speak=False)
        self.say(random.choice(LINES_SKIN), 2.2)
        self.last_interaction = self.time
        self._save_config()

    def _restart_launch_command(self):
        """返回重启时要启动的 (可执行文件, 参数列表, 工作目录)。"""
        if getattr(sys, "frozen", False):
            exe = os.path.abspath(sys.executable)
            return exe, [], os.path.dirname(exe) or BASE_DIR
        py = os.path.abspath(sys.executable)
        if os.name == "nt":
            cand = os.path.join(os.path.dirname(py), "pythonw.exe")
            if os.path.basename(py).lower() == "python.exe" and os.path.isfile(cand):
                py = cand
        script = os.path.join(BASE_DIR, "main.py")
        if not os.path.isfile(script):
            script = os.path.abspath(__file__)
        return py, [script], BASE_DIR

    def _restart_now(self):
        if self.state in ("drag", "fall", "hang"):
            return
        try:
            exe, args, cwd = self._restart_launch_command()
            bat = os.path.join(tempfile.gettempdir(), f"ohjingjing_restart_{os.getpid()}.bat")
            prepare_restart_script(exe, args, cwd, os.getpid(), bat)
            flags = 0
            flags |= getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            flags |= getattr(subprocess, "CREATE_NO_WINDOW", 0)
            subprocess.Popen(
                ["cmd", "/c", bat], creationflags=flags, close_fds=True, cwd=tempfile.gettempdir(),
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        except Exception:
            self.say("重启没成功…先手动重新打开我吧！", 2.8)
            return
        QTimer.singleShot(250, self._quit)

    def _quit(self):
        self._stop_kb_hook()
        self._close_overlay()
        self._flush_stats()
        try:
            card = getattr(self, "_reminder_card", None)
            if card is not None:
                self._reminder_card = None
                card.close_silent()
        except Exception:
            pass
        try:
            dlg = getattr(self, "_report_dialog", None)
            if dlg is not None:
                dlg.close()
        except Exception:
            pass
        self._save_config()
        if self._tray:
            self._tray.hide()
        QApplication.quit()

    def _toggle_xmas(self, checked=False):
        self.xmas = bool(checked)
        if self.xmas and getattr(self, "lion_hat", False):
            # 圣诞装扮和醒狮帽互斥，避免两顶帽子叠在一起
            self.lion_hat = False
            if getattr(self, "_lion_action", None) is not None:
                self._lion_action.setChecked(False)
        if getattr(self, "_xmas_action", None) is not None:
            self._xmas_action.setChecked(self.xmas)
        self._xmas_snow_acc = 0.0
        if self.xmas:
            self.say(random.choice(LINES_XMAS_ON), 2.6)
            self._spawn_xmas_burst()
        else:
            self.say(random.choice(LINES_XMAS_OFF), 1.8)
            self.particles = [p for p in self.particles if p.kind != "snow"]
        self._save_config()

    def _toggle_lion_hat(self, checked=False):
        self.lion_hat = bool(checked)
        if self.lion_hat and self.xmas:
            # 戴上醒狮帽时自动收起圣诞装扮
            self.xmas = False
            self._xmas_snow_acc = 0.0
            self.particles = [p for p in self.particles if p.kind != "snow"]
        if getattr(self, "_xmas_action", None) is not None:
            self._xmas_action.setChecked(self.xmas)
        if getattr(self, "_lion_action", None) is not None:
            self._lion_action.setChecked(self.lion_hat)
        if self.lion_hat:
            self.say(random.choice(LINES_LION_ON), 2.4)
        else:
            self.say(random.choice(LINES_LION_OFF), 1.8)
        self._save_config()

    def _spawn_xmas_burst(self):
        if not getattr(self, "disp_h", 0):
            return
        for _ in range(10):
            self.particles.append(Particle(
                self.gx - self.ax + random.uniform(0.12, 0.88) * self.W,
                self.bubble_h + random.uniform(0.0, 0.45) * self.pet_area_h,
                random.uniform(-18.0, 18.0), random.uniform(4.0, 24.0),
                random.uniform(1.6, 2.8), color=(238, 247, 255),
                size=random.uniform(2.4, 4.4), grav=8.0, kind="snow",
            ))

    def _render_xmas_accessories(self, p, sid, pose, w, h, axp):
        """在立绘的同一变换里画圣诞帽和红围巾（跟随翻转/旋转/缩放）。"""
        def pick(table):
            d = table.get(sid, {})
            if pose in d:
                return d[pose]
            if pose.startswith("kb_"):
                return d.get("kb", d.get("_default"))
            if pose.startswith("walk_"):
                return d.get("walk", d.get("_default"))
            return d.get("_default")

        def draw_at(pix, pos, ax, ay):
            if pix.isNull() or pos is None:
                return
            fx, fy, wr, rot = pos
            X = -axp + fx * w
            Y = -h + fy * h
            pw = wr * h
            ph = pw * pix.height() / float(pix.width())
            p.save()
            p.translate(X, Y)
            p.rotate(rot)
            p.drawPixmap(QRectF(-pw * ax, -ph * ay, pw, ph), pix, QRectF(pix.rect()))
            p.restore()

        # 红围巾压在领口/裙子上，圣诞帽最后戴在最上层；侧身走路用侧面版围巾（领圈更窄、尾巴偏前）
        side = pose.startswith("walk_")
        draw_at(self._xmas_scarf_side if side else self._xmas_scarf, pick(XMAS_SCARF_POS), XMAS_SCARF_AX, XMAS_SCARF_AY)
        draw_at(self._xmas_hat, pick(XMAS_HAT_POS), XMAS_HAT_AX, XMAS_HAT_AY)

    def _lion_hat_geo(self, sid, pose, w, h, axp):
        """解析当前姿势醒狮帽的素材与几何参数。返回 (front_pix, back_pix, X, Y, pw, ph, rot)。"""
        d = LION_HAT_POS.get(sid, {})
        pix = self._lion_hat
        back = None
        side = pose.startswith("walk_")
        if side and not self._lion_hat_side.isNull():
            sd = LION_HAT_SIDE_POS.get(sid, {})
            pos = sd.get(pose)
            if pos is not None:
                pix = self._lion_hat_side
            else:
                side = False
                pos = d.get("walk", d.get("_default"))
        elif side:
            pos = d.get("walk", d.get("_default"))
        elif pose in d:
            pos = d[pose]
        elif pose.startswith("kb_"):
            pos = d.get("kb", d.get("_default"))
        else:
            pos = d.get("_default")
        if pix.isNull() or pos is None:
            return None
        if not side and not self._lion_hat_front.isNull() and not self._lion_hat_back.isNull():
            pix = self._lion_hat_front
            back = self._lion_hat_back
        fx, fy, wr, rot = pos
        X = -axp + fx * w
        Y = -h + fy * h
        pw = wr * h
        ph = pw * pix.height() / float(pix.width())
        return pix, back, X, Y, pw, ph, rot

    def _draw_lion_layer(self, p, pix, X, Y, pw, ph, rot):
        if pix is None or pix.isNull():
            return
        ph2 = pw * pix.height() / float(pix.width())
        p.save()
        p.translate(X, Y)
        p.rotate(rot)
        p.drawPixmap(QRectF(-pw * LION_HAT_AX, -ph2 * LION_HAT_AY, pw, ph2), pix, QRectF(pix.rect()))
        p.restore()

    def _render_lion_hat_back(self, p, sid, pose, w, h, axp):
        """醒狮帽后层（帽口内衬、底部绒毛、铃铛）：画在角色立绘之前，被头发/头部自然遮住。"""
        g = self._lion_hat_geo(sid, pose, w, h, axp)
        if g is None:
            return
        _, back, X, Y, pw, ph, rot = g
        if back is not None:
            self._draw_lion_layer(p, back, X, Y, pw, ph, rot)

    def _render_lion_hat(self, p, sid, pose, w, h, axp):
        """在立绘的同一变换里画醒狮帽前层（跟随翻转/旋转/缩放）；侧身走路自动换成侧面版。"""
        g = self._lion_hat_geo(sid, pose, w, h, axp)
        if g is None:
            return
        front, _, X, Y, pw, ph, rot = g
        self._draw_lion_layer(p, front, X, Y, pw, ph, rot)

    def _save_config(self):
        try:
            os.makedirs(os.path.dirname(self.cfg_file), exist_ok=True)
            with open(self.cfg_file, "w", encoding="utf-8") as f:
                json.dump({"x": self.gx, "size": self.size_factor, "skin": self.skin,
                           "best_game": int(self.best_game), "best_bomb": int(getattr(self, "best_bomb", 0)),
                           "best_sling": int(getattr(self, "best_sling", 0)),
                           "best_badminton": int(getattr(self, "best_badminton", 0)),
                           "best_magic": int(getattr(self, "best_magic", 0)),
                           "best_breakout": int(getattr(self, "best_breakout", 0)),
                           "best_whack": int(getattr(self, "best_whack", 0)),
                           "kb_mode": bool(self.kb_mode), "xmas": bool(getattr(self, "xmas", False)),
                           "lion_hat": bool(getattr(self, "lion_hat", False)),
                           "reminders": normalize_reminders(getattr(self, "reminders", None)),
                           "reminder_schedule": normalize_schedule(getattr(self, "reminder_schedule", None))},
                          f, ensure_ascii=False)
        except Exception:
            pass

    # ------------------------------------------------------------ 陪伴统计
    def _stats_day_data(self, day=None):
        day = day or today_key()
        days = self.stats.setdefault("days", {})
        d = days.get(day)
        if not isinstance(d, dict):
            d = new_day_stats()
            days[day] = d
        else:
            d = merge_day_stats(d)
        return d

    def _roll_stats_day(self):
        k = today_key()
        if k != self._stats_day:
            self._stats_day = k
            self._stats_streak = 0.0
            self._stats_tick_acc = 0.0
            self._stats_dirty = True
            self._stats_day_data(k)

    def _record_event(self, key, n=1):
        try:
            self._roll_stats_day()
            d = self._stats_day_data()
            d[key] = int(d.get(key, 0) or 0) + int(n)
            self._stats_dirty = True
        except Exception:
            pass

    def _record_coin(self, info):
        try:
            self._roll_stats_day()
            d = self._stats_day_data()
            cnt = int(info.get("count", 0) or 0)
            if cnt <= 0:
                return
            d["coin_flips"] = int(d.get("coin_flips", 0) or 0) + cnt
            d["coin_heads"] = int(d.get("coin_heads", 0) or 0) + int(info.get("heads", 0) or 0)
            d["coin_tails"] = int(d.get("coin_tails", 0) or 0) + int(info.get("tails", 0) or 0)
            self._stats_dirty = True
        except Exception:
            pass

    def _record_game(self, game, score=0, aborted=False):
        if aborted:
            return
        try:
            self._roll_stats_day()
            d = self._stats_day_data()
            d["games"] = int(d.get("games", 0) or 0) + 1
            rounds = d.setdefault("game_rounds", {})
            rounds[game] = int(rounds.get(game, 0) or 0) + 1
            bests = d.setdefault("game_best", {})
            sc = int(score or 0)
            if game not in bests:
                bests[game] = 0
            if sc > int(bests.get(game, 0) or 0):
                bests[game] = sc
            self._stats_dirty = True
        except Exception:
            pass

    def _tick_stats(self, dt):
        try:
            self._roll_stats_day()
            d = self._stats_day_data()
            d["companion"] = float(d.get("companion", 0.0) or 0.0) + dt
            self._stats_tick_acc += dt
            if self._stats_tick_acc >= 1.0:
                step = int(self._stats_tick_acc)
                self._stats_tick_acc -= step
                idle = get_idle_seconds()
                if idle < 60.0:
                    d["active"] = float(d.get("active", 0.0) or 0.0) + step
                    self._stats_streak += step
                    if self._stats_streak > float(d.get("longest_focus", 0.0) or 0.0):
                        d["longest_focus"] = self._stats_streak
                    h = d.get("hourly")
                    if not isinstance(h, list) or len(h) != 24:
                        h = [0.0] * 24
                        d["hourly"] = h
                    hr = time.localtime().tm_hour
                    h[hr] = float(h[hr] or 0.0) + step
                else:
                    # 短暂停（1~3 分钟）不打断连续专注；离开超过 3 分钟记一次休息并重新计时
                    if idle >= 180.0:
                        if self._stats_streak >= 300.0:
                            d["rests"] = int(d.get("rests", 0) or 0) + 1
                        self._stats_streak = 0.0
                self._stats_dirty = True
            self._stats_save_acc += dt
            if self._stats_dirty and self._stats_save_acc >= 15.0:
                self._flush_stats()
        except Exception:
            pass

    def _flush_stats(self):
        try:
            if not hasattr(self, "stats"):
                return
            self.stats["version"] = STATS_SCHEMA_VERSION
            self.stats["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
            save_stats_file(self.stats_file, self.stats)
            self._stats_dirty = False
            self._stats_save_acc = 0.0
        except Exception:
            pass

    def _menu_daily_report(self):
        if self.state in ("drag", "fall", "hang"):
            return
        self._flush_stats()
        dlg = getattr(self, "_report_dialog", None)
        if dlg is not None:
            try:
                dlg.show()
                dlg.raise_()
                dlg.activateWindow()
                return
            except Exception:
                self._report_dialog = None
        dlg = ReportDialog(self)
        self._report_dialog = dlg
        dlg.finished.connect(self._on_report_closed)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()
        if not self._bubble_active():
            self.say("这是今天的陪伴报告，看看吧～", 2.6)

    def _on_report_closed(self, _code=0):
        dlg = getattr(self, "_report_dialog", None)
        self._report_dialog = None
        if dlg is not None:
            try:
                dlg.deleteLater()
            except Exception:
                pass

    # ------------------------------------------------------------ 健康提醒
    def _rem_init_due(self):
        self._rem_next = {}
        for k, cfg in self.reminders.items():
            if cfg.get("on"):
                self._rem_next[k] = self.time + float(cfg.get("min", DEFAULT_REMINDERS[k]["min"])) * 60.0
            else:
                self._rem_next[k] = float("inf")

    def _reminder_schedule_allowed(self, now=None):
        """当前时刻是否允许弹健康提醒：按提醒日、时间段、法定/额外日期判断。"""
        sch = getattr(self, "reminder_schedule", None) or normalize_schedule(None)
        if not sch.get("on", True):
            return True
        dt = now or datetime.datetime.now()
        key = dt.strftime("%Y-%m-%d")
        extras = set(sch.get("extra_dates") or [])
        if key in extras:
            day_ok = True
        elif sch.get("holidays", True) and key in REMINDER_HOLIDAYS:
            day_ok = True
        else:
            days = sch.get("days") or []
            day_ok = bool(days[dt.weekday()]) if len(days) == 7 else False
        if not day_ok:
            return False
        total = dt.hour * 60 + dt.minute
        for p in sch.get("periods") or []:
            s = _hhmm_to_min(p.get("start"), 8 * 60 + 30)
            e = _hhmm_to_min(p.get("end"), 11 * 60 + 30)
            if s <= total < e:
                return True
        return False

    def _tick_reminders(self, dt=0.0):
        try:
            # 不在允许的提醒时段：不弹卡片，同时冻结倒计时（下班/夜里/周日的时间不计入间隔）
            if not self._reminder_schedule_allowed():
                if dt > 0:
                    for k, cfg in self.reminders.items():
                        if not cfg.get("on"):
                            continue
                        nxt = self._rem_next.get(k)
                        if nxt is not None and nxt < 1e15:
                            self._rem_next[k] = nxt + dt
                return
            if getattr(self, "_reminder_card", None) is not None:
                return
            if self.state in ("drag", "fall", "hang", "game", "bombgame", "badminton",
                              "magicgame", "breakout", "whackgame", "fireworks", "coin"):
                return
            if getattr(self, "_menu_open", False) or getattr(self, "_rem_settings_open", False):
                return
            if getattr(self, "_report_dialog", None) is not None:
                return
            for k in ("stand", "water", "eye"):
                cfg = self.reminders.get(k)
                if cfg and cfg.get("on") and self.time >= self._rem_next.get(k, float("inf")):
                    self._trigger_reminder(k)
                    break
        except Exception:
            pass

    def _trigger_reminder(self, kind):
        spec = REMINDER_SPECS.get(kind)
        if spec is None:
            return
        # 还没到点就跳过（避免重复弹）
        self._show_reminder_card(kind)
        try:
            if not self._bubble_active():
                self.say(spec["say"], 2.8)
        except Exception:
            pass

    def _show_reminder_card(self, kind):
        card = ReminderCard(self, kind)
        self._reminder_card = card
        card.show()
        card.adjustSize()
        geo = QApplication.primaryScreen().availableGeometry()
        x = geo.right() - card.width() - 22
        y = geo.top() + 26
        x = max(geo.left() + 8, x)
        y = max(geo.top() + 8, y)
        card.move(int(x), int(y))
        card.raise_()

    def _on_reminder_event(self, kind, action):
        """提醒卡片的结果：done 记一次完成并重新计时；snooze / closed 推迟 10 分钟。"""
        if getattr(self, "_reminder_card", None) is not None:
            self._reminder_card = None
        cfg = self.reminders.get(kind, DEFAULT_REMINDERS.get(kind))
        if not cfg:
            return
        interval = float(cfg.get("min", DEFAULT_REMINDERS[kind]["min"])) * 60.0
        if action == "done":
            key = {"stand": "stand", "water": "water", "eye": "eye"}.get(kind)
            if key:
                self._record_event(key)
            self._flush_stats()
            self._rem_next[kind] = self.time + interval
            n = int(self._stats_day_data().get(key, 0) or 0) if key else 0
            spec = REMINDER_SPECS.get(kind, {})
            line = spec.get("done", "记下来啦～")
            try:
                line = line.format(n=n)
            except Exception:
                pass
            self.say(line, 3.0)
            if self.state == "idle":
                try:
                    self._spawn_hearts(6)
                except Exception:
                    pass
        elif action == "snooze":
            self._rem_next[kind] = self.time + 600.0
            self.say("好～10 分钟后再提醒你哦。", 2.2)
        else:
            self._rem_next[kind] = self.time + 600.0

    def _menu_reminder_settings(self):
        if self.state in ("drag", "fall", "hang"):
            return
        self._rem_settings_open = True
        try:
            dlg = ReminderSettingsDialog(self, self.reminders, self.reminder_schedule)
            if dlg.exec_() == QDialog.Accepted and dlg.values is not None:
                self.apply_reminder_settings(dlg.values, dlg.schedule_values)
        finally:
            self._rem_settings_open = False

    def apply_reminder_settings(self, values, schedule=None):
        card = getattr(self, "_reminder_card", None)
        self._reminder_card = None
        if card is not None:
            try:
                card.close_silent()
            except Exception:
                pass
        self.reminders = normalize_reminders(values)
        if schedule is not None:
            self.reminder_schedule = normalize_schedule(schedule)
        self._rem_init_due()
        self._save_config()
        self.say("健康提醒设置好啦～", 2.2)

    # ------------------------------------------------------------ 状态切换
    def _set_state(self, st):
        was = getattr(self, "state", None)
        self.state = st
        self.state_t = 0.0
        if st != "idle":
            self.idle_emote = None
        if was == "hang" and st != "hang":
            # 离开荡秋千 / 键盘模式以外：恢复普通窗口尺寸
            if hasattr(self, "disp_h"):
                self._apply_size()
                self._apply_pos(force=True)

    def _skin_pix(self, pose):
        """取当前皮肤某个姿势的原始像素图；没有该姿势时退回 idle。"""
        raw = self.skins[self.skin]["raw"]
        return raw.get(pose) or raw["idle"]

    def say(self, text, ttl=2.6):
        self.bubble = {"text": text, "t0": self.time, "ttl": ttl}

    def _enter_idle(self):
        if self.kb_mode:
            self._enter_kb(announce=False)
            return
        self._set_state("idle")

    # ------------------------------------------------------------ 键盘模式
    def _set_kb_mode(self, on=False, announce=True):
        """右键菜单开关键盘模式：开启→坐到电脑桌前；关闭→站起来回到普通待机。"""
        on = bool(on)
        if on == self.kb_mode and self.state == "kb":
            if self._kb_action is not None:
                self._kb_action.setChecked(self.kb_mode)
            return
        self.kb_mode = on
        if getattr(self, "_kb_action", None) is not None:
            self._kb_action.setChecked(on)
        if on:
            if self.state in ("drag", "fall", "hang"):
                # 正被拎着/吊着：先记下开关，落下回到待机时会自动坐到电脑前
                self.last_interaction = self.time
                self._save_config()
                return
            if self.state == "game":
                self._cancel_game()
            if self.state == "teaser":
                self._stop_teaser(announce=False, restore_kb=False)
            self._enter_kb(announce=announce)
        else:
            if self.state == "kb":
                self._stop_kb_hook()
                self._apply_size()
                geo = QApplication.primaryScreen().availableGeometry()
                self.gx = clamp(self.gx, geo.left() + 0.5 * self.W, geo.right() - 0.5 * self.W)
                self.gy = self._ground_y()
                self._apply_pos(force=True)
                self._set_state("idle")
                if announce:
                    self.say(random.choice(LINES_KB_OFF), 1.8)
            else:
                self._stop_kb_hook()
        self.last_interaction = self.time
        self._save_config()

    def _start_kb_hook(self):
        if getattr(self, "_kb_hook", None) is not None and self._kb_hook.ok:
            return
        try:
            hook = WinKeyboardHook(self._kb_events)
            if hook.start():
                self._kb_hook = hook
            else:
                self._kb_hook = None
        except Exception:
            self._kb_hook = None

    def _stop_kb_hook(self):
        h = getattr(self, "_kb_hook", None)
        self._kb_hook = None
        if h is not None:
            try:
                h.stop()
            except Exception:
                pass

    def _enter_kb(self, announce=True):
        """进入键盘模式：窗口加宽到能放下办公桌，切到敲键盘立绘，开全局键盘监听。"""
        self.kb_mode = True
        if getattr(self, "_kb_action", None) is not None:
            self._kb_action.setChecked(True)
        old_w = self.W
        self._apply_size()
        geo = QApplication.primaryScreen().availableGeometry()
        hw = self.W / 2.0
        self.gx = clamp(self.gx, geo.left() + hw, geo.right() - hw)
        self.gy = self._ground_y()
        self._apply_pos(force=True)
        self._set_state("kb")
        self._kb_active = True
        self._kb_rest_said = False
        try:
            self._kb_events.clear()
        except Exception:
            self._kb_events = deque()
        now = self.time
        self._kb_last_pos = QCursor.pos()
        self._kb_type_t = -99.0
        self._kb_mouse_t = -99.0
        self._kb_key_pulse = 0.0
        self._kb_mouse_dx = 0.0
        self._kb_chat_t = now - 3.0
        self._kb_typing = False
        self._kb_phase = 0
        self._kb_phase_t = now
        self._kb_mouse_dir = 0
        self._kb_enter_t = now
        self._kb_asleep = False
        self._kb_zzz_t = now + 0.15
        self.last_interaction = now
        self._start_kb_hook()
        pm = self.skins[self.skin]["pm"]
        self._pv("kb_type" if "kb_type" in pm else "idle", sx=KB_SCALE, sy=KB_SCALE, flip=1)
        if announce:
            self.say(random.choice(LINES_KB_ON), 2.8)

    def _kb_sprite_point(self, frac_map):
        """办公桌立绘里某个点（如键盘/鼠标）在窗口中的坐标。"""
        skin = self.skins[self.skin]
        pose = self._pose["pose"] if self._pose["pose"] in skin["size"] else "idle"
        w, h = skin["size"][pose]
        axp = skin["anchor"].get(pose, w / 2.0)
        fx, fy = frac_map.get(self.skin, frac_map.get("maid", (0.5, 0.5)))
        pv = self._pose
        x = self.ax + pv.get("dx", 0.0) + (-axp + fx * w) * pv.get("sx", 1.0)
        y = self.ay + pv.get("dy", 0.0) + (-h + fy * h) * pv.get("sy", 1.0)
        return x, y

    def _spawn_keycap(self, label):
        if len(self.particles) > 36:
            return
        kx, ky = self._kb_sprite_point(KB_KEY_POS)
        label = str(label)[:3]
        self.particles.append(Particle(
            kx + random.uniform(-0.16, 0.16) * self.disp_h, ky - random.uniform(0.02, 0.10) * self.disp_h,
            random.uniform(-38, 38), random.uniform(-95, -62) * (self.disp_h / 230.0),
            random.uniform(0.65, 0.95), text=label, color=(52, 96, 178),
            size=14, grav=-18.0, kind="key"))

    def _spawn_kb_spark(self, dx):
        if len(self.particles) > 36:
            return
        mx, my = self._kb_sprite_point(KB_MOUSE_POS)
        ch = random.choice(("♪", "✦", "·", "～"))
        self.particles.append(Particle(
            mx + random.uniform(-0.06, 0.06) * self.disp_h, my - random.uniform(0.04, 0.14) * self.disp_h,
            clamp(dx * 4.0, -50, 50) + random.uniform(-14, 14), random.uniform(-55, -30),
            random.uniform(0.45, 0.7), text=ch, color=(98, 152, 226), size=13, kind="text"))

    def _spawn_kb_sleep_zzz(self):
        """键盘模式睡着时头顶慢慢飘起的 Zzz。"""
        if len(self.particles) > 34:
            return
        zx, zy = self._kb_sprite_point(KB_SLEEP_ZZZ)
        h = self.disp_h
        for txt, mul, dx, dy, ttl in (("Z", 0.115, 0.02, -0.02, 1.9),
                                      ("z", 0.080, -0.03, 0.03, 1.5)):
            self.particles.append(Particle(
                zx + (dx + random.uniform(-0.025, 0.025)) * h,
                zy + (dy + random.uniform(-0.02, 0.02)) * h,
                random.uniform(8.0, 20.0), random.uniform(-30.0, -22.0) * (h / 230.0),
                ttl + random.uniform(-0.1, 0.15), text=txt,
                color=(92, 126, 206), size=max(13, int(h * mul)),
                grav=-7.0, kind="text"))

    def _tick_kb(self, dt):
        now = self.time
        t = self.time
        dh = self.disp_h
        skin = self.skins[self.skin]
        pm = skin["pm"]
        # 屏幕边界内站稳
        geo = QApplication.primaryScreen().availableGeometry()
        hw = self.W / 2.0
        self.gx = clamp(self.gx, geo.left() + hw, geo.right() - hw)
        self.gy = self._ground_y()

        # ---- 取键盘事件（钩子线程 → 队列）
        burst = 0
        woke = False
        while self._kb_events:
            try:
                vk = self._kb_events.popleft()
            except Exception:
                break
            if self._kb_asleep:
                self._kb_asleep = False
                woke = True
            self._kb_type_t = now
            self._kb_rest_said = False
            label = _vk_label(vk)
            if label is None:
                continue
            self._kb_key_pulse = 1.0
            burst += 1
            if random.random() < 0.9:
                self._spawn_keycap(label)
            # 连敲时偶尔一次多冒一个键帽/音符
            if burst >= 2 and random.random() < 0.35:
                self._spawn_keycap(random.choice(("♪", "✦", "~", "A", "S", "D", "F", "J", "K", "L")))
            if len(self.particles) > 40:
                break

        # ---- 鼠标活动：跟上次光标位置比较
        pos = self._cursor
        dx = pos.x() - self._kb_last_pos.x()
        dy = pos.y() - self._kb_last_pos.y()
        self._kb_last_pos = QPoint(pos)
        moved = False
        if abs(dx) + abs(dy) >= 3:
            moved = True
            if self._kb_asleep:
                self._kb_asleep = False
                woke = True
            self._kb_mouse_t = now
            self._kb_rest_said = False
            if abs(dx) >= 1:
                self._kb_mouse_dir = 1 if dx > 0 else -1
            self._kb_mouse_dx = lerp(self._kb_mouse_dx, clamp(dx, -45.0, 45.0), 0.35)
            if random.random() < 0.10:
                self._spawn_kb_spark(dx)
        else:
            self._kb_mouse_dx = lerp(self._kb_mouse_dx, 0.0, 0.20)

        if woke:
            self._kb_chat_t = now
            self._kb_rest_said = False
            if not self._bubble_active():
                self.say(random.choice(LINES_KB_WAKE), 1.7)

        typing = (now - self._kb_type_t) < 0.42
        mousing = (now - self._kb_mouse_t) < 0.42
        typing_pose = "kb_type" if "kb_type" in pm else "idle"
        mouse_pose = "kb_mouse" if "kb_mouse" in pm else typing_pose

        # 立绘（含桌子、显示器、键盘）保持完全静止，不再整体晃动/旋转/缩放：
        # 敲键盘 → 左右手交替抬起/落下的打字帧；动鼠标 → 右手带着鼠标左右滑动的帧
        if typing:
            self._kb_key_pulse *= math.exp(-dt * 15.0)
            if not self._kb_typing:
                self._kb_typing = True
                self._kb_phase = 0
                self._kb_phase_t = now
            else:
                # 约 0.105 秒换一次手，两只手交替上下敲
                if now - self._kb_phase_t >= 0.105:
                    self._kb_phase_t = now
                    self._kb_phase ^= 1
            pose_a = "kb_type_a" if "kb_type_a" in pm else typing_pose
            pose_b = "kb_type_b" if "kb_type_b" in pm else typing_pose
            self._pv(pose_a if self._kb_phase == 0 else pose_b, sx=KB_SCALE, sy=KB_SCALE, flip=1, shadow=1.0)
            if burst and not self._bubble_active() and now - self._kb_chat_t > 13.0:
                self._kb_chat_t = now
                self.say(random.choice(LINES_KB_TYPING), 2.0)
        elif mousing:
            self._kb_typing = False
            if self._kb_mouse_dir > 0:
                mpose = "kb_mouse_r" if "kb_mouse_r" in pm else mouse_pose
            elif self._kb_mouse_dir < 0:
                mpose = "kb_mouse_l" if "kb_mouse_l" in pm else mouse_pose
            else:
                mpose = mouse_pose
            self._pv(mpose, sx=KB_SCALE, sy=KB_SCALE, flip=1, shadow=1.0)
            if moved and not self._bubble_active() and now - self._kb_chat_t > 16.0:
                self._kb_chat_t = now
                self.say(random.choice(LINES_KB_MOUSE), 1.8)
        else:
            self._kb_typing = False
            self._kb_key_pulse *= math.exp(-dt * 8.0)
            last_act = max(self._kb_type_t, self._kb_mouse_t, self._kb_enter_t)
            if not self._kb_asleep and now - last_act >= KB_SLEEP_AFTER:
                self._kb_asleep = True
                self._kb_zzz_t = now
                self._kb_chat_t = now
            if self._kb_asleep:
                # 太久没敲键盘也没动鼠标：趴在桌上睡着了，头顶慢慢飘 Zzz
                sleep_pose = "kb_sleep" if "kb_sleep" in pm else ("sleep" if "sleep" in pm else typing_pose)
                self._pv(sleep_pose, sx=KB_SCALE, sy=KB_SCALE, flip=1, shadow=1.0)
                if now >= self._kb_zzz_t:
                    self._kb_zzz_t = now + random.uniform(0.8, 1.15)
                    self._spawn_kb_sleep_zzz()
            else:
                self._pv(typing_pose, sx=KB_SCALE, sy=KB_SCALE, flip=1, shadow=1.0)
                if (not self._kb_rest_said and now - last_act > 16.0
                        and not self._bubble_active() and now - self._kb_chat_t > 20.0):
                    self._kb_rest_said = True
                    self._kb_chat_t = now
                    self.say(random.choice(LINES_KB_REST), 2.2)

    def _spawn_teaser_anger(self):
        """太高够不到时头顶冒火气。"""
        h = self.disp_h
        cx = self.ax
        top = self.ay - h * 1.08
        self.particles.append(Particle(cx + random.uniform(-0.22, 0.22) * h, top + random.uniform(-6, 6),
                                       random.uniform(-16, 16), random.uniform(-54, -34), 0.62,
                                       text="!", color=(238, 82, 74), size=max(15, int(h * 0.13)), kind="text"))
        self.particles.append(Particle(cx + random.uniform(-0.28, 0.28) * h, top + random.uniform(-2, 10),
                                       random.uniform(-10, 10), random.uniform(-24, -6), 0.42,
                                       color=(240, 110, 96), size=random.uniform(4.0, 7.0), kind="dot"))

    def _spawn_teaser_stars(self):
        """跳起来够到米饭时的小星星。"""
        h = self.disp_h
        for _ in range(4):
            self.particles.append(Particle(self.ax + random.uniform(-0.26, 0.26) * h,
                                           self.ay - h * random.uniform(1.12, 1.34),
                                           random.uniform(-42, 42), random.uniform(-70, -34), random.uniform(0.45, 0.68),
                                           text=random.choice(("✦", "✧", "★")), color=(255, 210, 96),
                                           size=max(11, int(h * 0.085)), kind="text"))

    def _tick_teaser(self, dt):
        """逗猫棒：跟着吊饭团的竿尖跑；高一点跳着够；太高够不到就原地生气。"""
        ov = getattr(self, "_teaser_overlay", None)
        if ov is None:
            self._enter_idle()
            return
        geo = QApplication.primaryScreen().availableGeometry()
        if ov._geo != geo:
            ov.set_geo(geo)
        ov.step(dt)

        h = self.disp_h
        ground = self._ground_y()
        left = geo.left() + 0.5 * self.W
        right = geo.right() - 0.5 * self.W
        bx, bottom = ov.bait_screen_and_bottom()
        dx = bx - self.gx

        # 三种高度区间：低（够得着）/ 中（跳着够）/ 高（太高够不到）
        if bottom < ground - 1.40 * h:
            zone = "high"
        elif bottom < ground - 0.90 * h:
            zone = "mid"
        else:
            zone = "low"
        self._teaser_zone = zone
        t = self.state_t

        if zone == "high":
            # 太高：不再追，原地鼓脸生气 + 抖动
            self._teaser_jump_active = False
            self._teaser_jump_t = 0.0
            self.gy = ground
            self.gx = clamp(self.gx, left, right)
            shake = math.sin(self.time * 46.0)
            self._pv("angry", dx=shake * 2.4, sy=1.0 + 0.016 * math.sin(self.time * 11.0),
                     rot=shake * 1.3, flip=1 if dx >= 0 else -1)
            if not self._teaser_angry_said:
                self._teaser_angry_said = True
                self._teaser_next_angry_say = t + 2.6
                self.say(random.choice(LINES_TEASER_ANGRY), 2.2)
                self._spawn_teaser_anger()
            elif t >= self._teaser_next_angry_say:
                self._teaser_next_angry_say = t + 2.8
                self.say(random.choice(LINES_TEASER_ANGRY), 2.0)
                self._spawn_teaser_anger()
            if random.random() < dt * 3.0:
                self._spawn_teaser_anger()
            return

        self._teaser_angry_said = False
        self._teaser_next_angry_say = 0.0

        if zone == "mid":
            # 偏高：跑到米饭正下方，然后一遍遍跳起来够
            if abs(dx) > 24.0 and not self._teaser_jump_active:
                self._run_toward_bowl(dx, dt, h, geo, left, right)
                self._teaser_jump_t = 0.0
                return
            self.gx = clamp(self.gx, left, right)
            self.gy = ground
            self.flip = 1 if dx >= 0 else -1
            T = 0.80
            if not self._teaser_jump_active:
                self._teaser_jump_t = max(0.0, self._teaser_jump_t - dt)
                if self._teaser_jump_t <= 0.0:
                    self._teaser_jump_active = True
                    self._teaser_jump_t = 0.0
                    self._teaser_jump_hit = False
                else:
                    # 落地缓冲一下再跳
                    self._pv("idle", sy=1.0 - 0.05 * math.sin(math.pi * clamp(self._teaser_jump_t / 0.17, 0.0, 1.0)),
                             rot=-3.0 * self.flip)
                    return
            self._teaser_jump_t += dt
            p = clamp(self._teaser_jump_t / T, 0.0, 1.0)
            dy = -0.30 * h * math.sin(math.pi * p)
            self._pv("jump", dy=dy, rot=math.sin(math.pi * p) * 4.0 * self.flip,
                     shadow=1.0 - 0.55 * math.sin(math.pi * p))
            # 跳到最高点附近、到饭团正下方就一把抓住
            if (not self._teaser_jump_hit) and 0.36 <= p <= 0.74 and abs(bx - self.gx) <= 34.0:
                self._teaser_jump_hit = True
                self._spawn_teaser_stars()
                self._catch_teaser_bait()
                return
            if p >= 1.0:
                self._teaser_jump_active = False
                self._teaser_jump_t = 0.18
                self.squash = 0.55
            return

        # zone == "low"：饭团很低，追着跑；追到跟前就抓住饭团吃掉，逗猫棒结束
        self._teaser_jump_active = False
        self.gy = ground
        stop_off = 0.30 * h + 6.0
        if abs(dx) > stop_off + 4.0:
            self._run_toward_bowl(dx, dt, h, geo, left, right, stop_off=stop_off)
        else:
            self.gx = clamp(self.gx, left, right)
            self.flip = 1 if dx >= 0 else -1
            self._catch_teaser_bait()

    def _catch_teaser_bait(self):
        """肥鱼抓住饭团：收起逗猫棒，直接吃播把饭团吃掉，吃完这一轮就结束。"""
        self._teaser_jump_active = False
        self._teaser_jump_t = 0.0
        self._teaser_jump_hit = False
        self._stop_teaser(announce=False)
        # 直接进入吃饭状态（不受“最近 90 秒吃撑了”的限制，饭团是她自己抓到的）
        self.food = "rice"
        self._set_state("eat")
        self._eat_end_said = False
        self._pat_acc = 0.0
        self.last_interaction = self.time
        self.say(random.choice(LINES_TEASER_CATCH), 2.3)

    def _run_toward_bowl(self, dx, dt, h, geo, left, right, stop_off=0.0):
        """逗猫棒模式里朝饭碗小跑，复用散步的走路帧；stop_off 表示在饭碗前留出的距离。"""
        dirn = 1 if dx > 0 else -1
        spd = 0.62 * h
        step = spd * dt
        remain = max(0.0, abs(dx) - stop_off)
        self.gx = clamp(self.gx + dirn * min(remain, step), left, right)
        self.gy = self._ground_y()
        self._teaser_walk_phase += dt * 12.5
        pose, kw, ok = self._walk_cycle_state(self._teaser_walk_phase, dirn)
        if ok:
            self._pv(pose, **kw)
        else:
            self.flip = 1 if dx >= 0 else -1
            lift = abs(math.sin(self._teaser_walk_phase * math.pi * 0.5))
            self._pv("idle", dy=-lift * 0.02 * h, rot=dirn * 2.2, sy=1.0 + 0.01 * lift)

    def _enter_pat(self, duration=2.4, speak=True, lines=None):
        self._set_state("pat")
        self.pat_dur = duration
        self._pat_acc = 0.0
        self.last_interaction = self.time
        if speak:
            self.say(random.choice(lines or LINES_PAT), 2.3)

    def _enter_angry(self, lines=None):
        self._set_state("angry")
        self.last_interaction = self.time
        self.say(random.choice(lines or LINES_ANGRY), 2.2)

    def _enter_emote(self, pose, dur, text=None, shake=False):
        """显示某个表情立绘一段时间（没有该立绘时自动退回 idle/angry）。"""
        pm = self.skins[self.skin]["pm"]
        if pose not in pm:
            pose = "angry" if pose == "sad" else ("pat" if pose == "shy" else "idle")
        self._set_state("emote")
        self._emote = (pose, dur, shake)
        self.last_interaction = self.time
        if text:
            self.say(text, min(2.6, max(1.8, dur)))

    def _enter_eat(self, food=None):
        if food:
            self.food = food if food in FOODS else "rice"
        # 最近 90 秒内已经被喂了 3 次 → 吃撑了，拒绝再吃
        now = self.time
        self._eat_times = [t for t in self._eat_times if now - t < 90.0]
        if len(self._eat_times) >= 3:
            self._enter_emote("pat", 1.8, random.choice(LINES_FULL), shake=True)
            return
        self._eat_times.append(now)
        self._record_event("feeds")
        spec = FOODS.get(self.food, FOODS["rice"])
        self._set_state("eat")
        self._eat_end_said = False
        self._pat_acc = 0.0
        self.last_interaction = self.time
        self.say(random.choice(spec["start"]), 2.5)

    def _enter_sleep(self, night=False):
        self._set_state("sleep")
        self._z_acc = 0.0
        self.last_interaction = self.time
        self._night_asleep = night
        self.say(random.choice(LINES_SLEEP_NIGHT if night else LINES_SLEEP), 2.2)

    def _enter_wake(self):
        self._set_state("wake")
        self.last_interaction = self.time
        self.say(random.choice(LINES_WAKE), 2.0)

    def _enter_walk(self):
        self._set_state("walk")
        self.walk_dir = random.choice((-1, 1))
        self.walk_dur = random.uniform(2.2, 4.6)
        self.next_walk_at = self.time + random.uniform(9.0, 22.0)

    def _enter_hop(self):
        self._set_state("hop")
        self.last_interaction = self.time
        self.say(random.choice(LINES_HOP), 1.4)

    def _enter_drag(self):
        self._set_state("drag")
        self._grab_mouse()
        self.drag_vx = 0.0
        self._drag_rot = 0.0
        self._drag_prev_gx = self.gx
        self._dizzy = 0.0
        self._dizzy_said = False
        self._dizzy_acc = 0.0
        self.last_interaction = self.time
        self.say(random.choice(LINES_DRAG), 2.4)
        self.setCursor(Qt.ClosedHandCursor)

    def _enter_hang(self):
        """拖到屏幕顶边：挂在边缘荡秋千。"""
        geo = QApplication.primaryScreen().availableGeometry()
        self._set_state("hang")
        self._apply_size()
        self._hang_x = clamp(self.gx, geo.left() + 0.5 * self.W, geo.right() - 0.5 * self.W)
        self.gy = geo.top() + self.disp_h * 1.0
        self.gx = self._hang_x
        self._apply_pos(force=True)
        self._dizzy = 0.0
        self._emote = None
        self._pat_acc = 0.0
        self._hang_say_at = 3.4
        self.vx = 0.0
        self.vy = 0.0
        self.last_interaction = self.time
        self.setCursor(Qt.PointingHandCursor)
        self.say(random.choice(LINES_HANG), 2.2)

    def _enter_sulk(self):
        """长时间没人理：自己走到最近的屏幕角落生闷气。"""
        geo = QApplication.primaryScreen().availableGeometry()
        self._set_state("sulk")
        left_corner = geo.left() + 0.5 * self.W + 6
        right_corner = geo.right() - 0.5 * self.W - 6
        self.sulk_target = left_corner if abs(self.gx - left_corner) < abs(self.gx - right_corner) else right_corner
        self._sulk_said = False
        self._sulk_dir = 1 if self.sulk_target > self.gx else -1
        self.last_interaction = self.time

    def _clamp_inside(self, gx, gy):
        """把宠物窗口中心限制在屏幕内，保证整个窗口不会跑出屏幕外。"""
        geo = QApplication.primaryScreen().availableGeometry()
        hw = self.W / 2.0
        gx = clamp(gx, geo.left() + hw, geo.right() - hw)
        gy = clamp(gy, geo.top() + self.disp_h + 1.0, geo.bottom() - 8.0)
        return gx, gy

    def _release_drag(self):
        speed = abs(self.drag_vx)
        unit = self.disp_h / 230.0
        if speed > 1100.0 * unit:
            # 只有明显甩出去才带水平惯性（幅度收敛，不会飞出屏幕）
            vx = clamp(self.drag_vx * 0.42, -900.0, 900.0)
            vy = -0.35 * self.disp_h
        else:
            # 普通拖放：原地轻轻落下，不乱飞
            vx = 0.0
            vy = 0.0
        dizzy = self._dizzy
        self._enter_fall(vy, clamp(self._drag_rot, -24.0, 24.0), vx)
        self._dizzy = dizzy
        self.setCursor(Qt.PointingHandCursor)

    def _enter_fall(self, vy=0.0, rot=0.0, vx=0.0):
        self._set_state("fall")
        self.vy = vy
        self.vx = vx
        self.fall_rot = rot
        self.squash = 0.0
        self._bounced = False
        self.last_interaction = self.time

    # ------------------------------------------------------------ 事件
    def showEvent(self, e):
        super().showEvent(e)
        try:
            self._hwnd = int(self.winId())
        except Exception:
            self._hwnd = None

    def _grab_mouse(self):
        """握住鼠标：拖动/小游戏按住期间，鼠标事件全部归桌宠，避免点到底下的窗口按钮。"""
        if not getattr(self, "_mouse_grabbed", False):
            try:
                self.grabMouse()
                self._mouse_grabbed = True
            except Exception:
                self._mouse_grabbed = False

    def _release_mouse(self):
        if getattr(self, "_mouse_grabbed", False):
            try:
                self.releaseMouse()
            except Exception:
                pass
            self._mouse_grabbed = False

    def _end_game_input(self):
        """小游戏结束/中止时处理仍按着的左键：等这次按键松开前不再触发拖动/点击。"""
        self._game_hold = False
        self._maybe_drag = False
        if self._pressing:
            self._ignore_mouse_until_release = True
        else:
            self._release_mouse()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            if self.state in ("fall",):
                return
            if self._ignore_mouse_until_release:
                return
            self._press_local = e.pos()
            self._pressing = True
            self._maybe_drag = False
            self._press_global = e.globalPos()
            self._grab_dx = e.globalPos().x() - self.gx
            self._grab_dy = e.globalPos().y() - self.gy
            if self.state == "game":
                # 小游戏：按住即开始左右操控，并抓住鼠标，移动过程中不会点到身后的窗口
                self._game_hold = True
                self._grab_mouse()
            elif self.state == "drag":
                self._drag_prev_gx = self.gx
        elif e.button() == Qt.RightButton:
            self._show_menu(e.globalPos())

    def mouseMoveEvent(self, e):
        if self._ignore_mouse_until_release:
            return
        if self.state == "game":
            return
        if not self._pressing or not (e.buttons() & Qt.LeftButton):
            return
        g = e.globalPos()
        if not self._maybe_drag:
            if (g - self._press_global).manhattanLength() > 5:
                self._maybe_drag = True
                if self.state == "teaser":
                    self._stop_teaser(announce=False)
                self._enter_drag()
                # 保证进入拖拽的瞬间位置不跳
                self.gx, self.gy = self._clamp_inside(g.x() - self._grab_dx, g.y() - self._grab_dy)
                self._drag_prev_gx = self.gx
                self._apply_pos(force=True)
        else:
            self.gx, self.gy = self._clamp_inside(g.x() - self._grab_dx, g.y() - self._grab_dy)
            self._apply_pos()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        if self._ignore_mouse_until_release:
            # 小游戏结束时还没松开的那次按压：只负责收尾，不算点击、不触发拖动
            self._ignore_mouse_until_release = False
            self._pressing = False
            self._maybe_drag = False
            self._release_mouse()
            return
        if not self._pressing:
            self._game_hold = False
            self._release_mouse()
            return
        self._pressing = False
        self._release_mouse()
        if self.state == "game":
            self._game_hold = False
            self._maybe_drag = False
            return
        if self._maybe_drag:
            self._maybe_drag = False
            self._release_drag()
        else:
            self._click_timer.start()

    def mouseDoubleClickEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        if self._ignore_mouse_until_release:
            return
        if self.state == "game":
            # 小游戏里快速连按仍然是按住操控，不切换成喂食，也不放开鼠标捕获
            self._pressing = True
            self._game_hold = True
            self._grab_mouse()
            return
        self._click_timer.stop()
        self._pressing = False
        self._maybe_drag = False
        self._release_mouse()
        if self.state in ("fall", "hang", "sulk"):
            return
        if self.state == "teaser":
            self._stop_teaser(announce=False)
            self._enter_eat("rice")
            return
        if self.state == "sleep":
            self._enter_wake()
        elif self.state in ("idle", "pat", "angry", "wake", "eat", "hop", "emote"):
            self._enter_eat("rice")

    def _part_at(self, x, y):
        """根据点击位置判断点到了哪个部位：head / face / tail / body。"""
        pv = getattr(self, "_pose", None) or {}
        dx = pv.get("dx", 0.0)
        dy = pv.get("dy", 0.0)
        flip = pv.get("flip", 1)
        hx = self.ax + dx
        ay = self.ay + dy
        h = self.disp_h
        rel_x = (x - hx) * (1 if flip >= 0 else -1)/ 1.0
        rel_y = y - ay
        if rel_y < -0.70 * h and abs(rel_x) < 0.34 * h:
            return "head"
        if -0.70 * h <= rel_y < -0.44 * h and abs(rel_x) < 0.24 * h:
            return "face"
        if rel_y >= -0.52 * h and rel_x > 0.08 * h:
            return "tail"
        return "body"

    def _on_single_click(self):
        if self._ignore_mouse_until_release:
            return
        if self.state in ("drag", "fall", "game"):
            return
        if self.state == "teaser":
            self._stop_teaser(announce=False)
            self._enter_pat(2.2)
            return
        if self.state == "sleep":
            self._enter_wake()
            return
        if self.state == "eat":
            return
        if self.state == "hang":
            # 挂在顶边时点一下 → 松手掉下来
            self.say(random.choice(LINES_HANG_DROP), 1.4)
            self._enter_fall(0.0, 0.0, 0.0)
            return
        if self.state == "sulk":
            # 生闷气时摸一下就哄好了
            self._enter_pat(2.6, speak=False)
            self.say(random.choice(LINES_FORGIVE), 2.4)
            return
        if self.state == "emote" and self._emote and self._emote[0] in ("sad", "angry"):
            # 难过/鼓脸时点一下 → 哄好
            self._enter_pat(2.4, speak=False)
            self.say(random.choice(LINES_FORGIVE), 2.2)
            return
        now = self.time
        self.click_times = [t for t in self.click_times if now - t < 1.6]
        self.click_times.append(now)
        if len(self.click_times) >= 3:
            self.click_times.clear()
            self._enter_angry()
            return
        part = self._part_at(self._press_local.x(), self._press_local.y())
        if part == "head":
            self._enter_pat(2.4, lines=LINES_PAT)
        elif part == "face":
            self._enter_emote("shy", 2.4, random.choice(LINES_FACE_SHY))
            self._spawn_hearts(3)
        elif part == "tail":
            self._enter_angry(lines=LINES_TAIL)
        else:
            self._enter_pat(1.8, lines=LINES_BODY)

    # ------------------------------------------------------------ 主循环
    def _tick(self):
        now = time.perf_counter()
        dt = clamp(now - self._last_t, 0.0, 0.25)
        self._last_t = now
        self.time += dt
        self.state_t += dt
        self._tick_stats(dt)
        self._tick_reminders(dt)
        self._cursor = QCursor.pos()

        handler = getattr(self, "_tick_" + self.state, None)
        if handler is not None:
            handler(dt)

        # 粒子
        for p in self.particles:
            p.age += dt
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.vy += p.grav * dt
            p.size += p.grow * dt
        if self.particles:
            self.particles = [p for p in self.particles if p.age < p.ttl]

        # 圣诞装扮：持续飘落小雪花
        if self.xmas and getattr(self, "disp_h", 0):
            self._xmas_snow_acc += dt
            while self._xmas_snow_acc >= 0.26:
                self._xmas_snow_acc -= 0.26
                snow_n = sum(1 for pt in self.particles if pt.kind == "snow")
                if snow_n < 16:
                    self.particles.append(Particle(
                        self.gx - self.ax + random.uniform(0.05, 0.95) * self.W,
                        self.bubble_h + random.uniform(-0.08, 0.28) * self.disp_h,
                        random.uniform(-14.0, 14.0), random.uniform(10.0, 26.0),
                        random.uniform(2.2, 3.8), color=(238, 247, 255),
                        size=random.uniform(2.0, 4.0), grav=7.0, kind="snow",
                    ))

        if self._ignore_mouse_until_release or self._pressing:
            # 兜底：如果系统没把鼠标松开事件送到（比如切走了窗口），这里补收尾
            if not (QApplication.mouseButtons() & Qt.LeftButton):
                self._ignore_mouse_until_release = False
                self._pressing = False
                self._maybe_drag = False
                self._game_hold = False
                self._release_mouse()
        self._apply_pos()
        self._render()
        self._update_click_through()

    def _pv(self, pose="idle", dx=0.0, dy=0.0, sx=1.0, sy=1.0, rot=0.0, flip=None, shadow=1.0, pivot=None):
        ox, oy = POSE_OFFSET.get(pose, (0.0, 0.0))
        self._pose = {
            "pose": pose,
            "dx": dx + ox * self.disp_h,
            "dy": dy + oy * self.disp_h,
            "sx": sx,
            "sy": sy,
            "rot": rot,
            "flip": self.flip if flip is None else flip,
            "shadow": shadow,
            "pivot": pivot,
        }

    # ---- 各状态 tick
    def _walk_cycle_state(self, x, direction):
        """按连续相位 x（每 4 拍一步）计算走路帧与起伏/前倾参数，供散步、生闷气跑角落、小游戏共用。"""
        frames = [p for p in ("walk_a", "walk_d", "walk_b", "walk_e", "walk_c", "walk_e", "walk_b", "walk_d")
                  if p in self.skins[self.skin]["pm"]]
        step = (x / 4.0) % 1.0
        lift = math.sin(2.0 * math.pi * step)
        kw = dict(dy=lift * 0.010 * self.disp_h, sx=1.0 + 0.005 * lift, sy=1.0 - 0.008 * lift,
                  rot=direction * (2.2 + 1.3 * math.sin(2.0 * math.pi * (step + 0.08))),
                  flip=(1 if direction < 0 else -1))
        if len(frames) == 8:
            return frames[int(x) % 8], kw, True
        return None, kw, False

    def _tick_idle(self, dt):
        t = self.time
        # 始终把窗口收在屏幕内，避免停在屏幕边缘露出一半
        geo = QApplication.primaryScreen().availableGeometry()
        hw = self.W / 2.0
        self.gx = clamp(self.gx, geo.left() + hw, geo.right() - hw)
        self.gy = self._ground_y()
        breath = math.sin(2.0 * math.pi * t / 2.8)
        dy = -0.012 * self.disp_h * breath
        sx = 1.0 - 0.006 * breath
        sy = 1.0 + 0.010 * breath
        # 落地缓冲
        if self.squash > 0.001:
            sq = self.squash
            self.squash *= math.exp(-dt * 11.0)
            sx *= 1.0 + 0.09 * sq
            sy *= 1.0 - 0.09 * sq
        # 看向鼠标：转身 + 身体朝鼠标方向轻轻倾斜/移动
        dxc = self._cursor.x() - self.gx
        dyc = self._cursor.y() - (self.gy - 0.55 * self.disp_h)
        target_flip = -1 if dxc < -0.10 * self.disp_h else 1
        self.flip = target_flip
        tx = clamp(dxc / (2.2 * self.disp_h), -1.0, 1.0)
        ty = clamp(-dyc / (1.8 * self.disp_h), -1.0, 1.0)   # 光标在上方时为负→抬头
        k = min(1.0, dt * 4.5)
        self._look_x = lerp(self._look_x, tx, k)
        self._look_y = lerp(self._look_y, ty, k)
        look_dx = self._look_x * 0.030 * self.disp_h
        look_rot = self._look_x * 3.4
        # 鼠标凑近时偶尔小声打招呼
        if (abs(dxc) < 0.8 * self.disp_h and abs(dyc) < 0.9 * self.disp_h
                and self.time - self._near_said_at > 14.0 and not self._bubble_active()):
            self._near_said_at = self.time
            self.say(random.choice(["哦鲸鲸？", "嗯？找我吗～", "在的在的！", "嘿嘿…"]), 1.6)

        since = self.time - self.last_interaction
        is_night = self._is_night()
        # 额外小表情（女仆装·白饭鱼皮肤有 shy/confused/sad/wake 立绘）
        pose = "idle"
        extra = [p for p in ("shy", "confused", "sad", "wake") if p in self.skins[self.skin]["pm"]]
        if extra and self.time > self.next_emote_at and since > 4.0 and not self._bubble_active():
            name = random.choice(extra)
            self.idle_emote = (name, self.time + random.uniform(2.0, 3.0))
            self.next_emote_at = self.time + random.uniform(10.0, 22.0)
            self.say(random.choice(EMOTE_LINES.get(name, ["哦鲸鲸…"])), 2.4)
        if self.idle_emote:
            if self.time < self.idle_emote[1]:
                pose = self.idle_emote[0]
            else:
                self.idle_emote = None
        self._pv(pose, dx=look_dx, dy=dy + self._look_y * 0.008 * self.disp_h,
                 sx=sx, sy=sy, rot=look_rot)

        # 长时间没人理：去角落生闷气（白天）
        if since > 150.0 and not is_night:
            self._enter_sulk()
            return
        # 自动散步
        if since < 35.0 and self.time > self.next_walk_at:
            self._enter_walk()
            return
        # 自动说话（深夜换台词）
        if self.time > self.next_chat_at:
            self.next_chat_at = self.time + random.uniform(22.0, 45.0)
            if not self._bubble_active():
                self.say(random.choice(LINES_NIGHT_CHAT if is_night else LINES_CHAT), 2.8)
        # 打瞌睡：深夜 23:00-6:00 更容易犯困
        sleep_after = 26.0 if is_night else 80.0
        if since > sleep_after:
            self._enter_sleep(night=is_night)

    @staticmethod
    def _is_night():
        hour = time.localtime().tm_hour
        return hour >= 23 or hour < 6

    def _tick_walk(self, dt):
        geo = QApplication.primaryScreen().availableGeometry()
        skin_pm = self.skins[self.skin]["pm"]
        # 走路循环：5 张关键帧构成 8 拍往返（迈左腿→补间→并腿→补间→迈右腿→…），
        # 每一拍之间由平滑的上下起伏、挤压与身体前倾衔接，避免生硬跳帧
        walk_frames = [p for p in ("walk_a", "walk_d", "walk_b", "walk_e", "walk_c", "walk_e", "walk_b", "walk_d") if p in skin_pm]
        has_walk_cycle = len(walk_frames) == 8
        fps = 10.5                              # 每秒 10.5 拍，一个循环约 0.76 秒 = 两步
        if has_walk_cycle:
            x = self.state_t * fps
            step = (x / 4.0) % 1.0              # 单步进度 0~1：0 落脚，0.5 并腿经过，1 下一步落脚
            # 落地瞬间稍慢、摆腿经过时稍快，让平移速度与步伐同步
            speed = 0.46 * self.disp_h * (1.0 - 0.14 * math.cos(2.0 * math.pi * step))
        else:
            speed = 0.30 * self.disp_h
        self.gx += self.walk_dir * speed * dt
        margin_l = geo.left() + 0.5 * self.W
        margin_r = geo.right() - 0.5 * self.W
        if self.gx < margin_l:
            self.gx = margin_l
            self.walk_dir = 1
        elif self.gx > margin_r:
            self.gx = margin_r
            self.walk_dir = -1
        self.gy = self._ground_y()

        if has_walk_cycle:
            pose = walk_frames[int(x) % 8]
            # 重心起伏：落脚后下沉（step=0.25 最低），并腿之后抬到最高（step=0.75）
            lift = math.sin(2.0 * math.pi * step)
            dy = lift * 0.010 * self.disp_h
            sx = 1.0 + 0.005 * lift
            sy = 1.0 - 0.008 * lift
            # 身体略微前倾 + 随步伐轻轻摆动
            rot = self.walk_dir * (2.2 + 1.3 * math.sin(2.0 * math.pi * (step + 0.08)))
            # 走路帧画的是朝左的侧面，向右走时水平镜像
            self._pv(pose, dy=dy, sx=sx, sy=sy, rot=rot, flip=(1 if self.walk_dir < 0 else -1))
        else:
            # 没有走路帧的皮肤退回原来的蹦跳散步
            ph = 2.0 * math.pi * 2.6 * self.state_t
            u = abs(math.sin(ph * 0.5))  # 每次起跳 0->1->0
            dy = -u * 0.055 * self.disp_h
            sx = 1.0 + (1.0 - u) * 0.035
            sy = 1.0 - (1.0 - u) * 0.028
            rot = math.sin(ph) * 3.2 * (1 if self.walk_dir > 0 else -1)
            self._pv("idle", dy=dy, sx=sx, sy=sy, rot=rot, flip=(1 if self.walk_dir > 0 else -1))

        if self.state_t >= self.walk_dur:
            self._enter_idle()

    def _tick_drag(self, dt):
        vx = (self.gx - self._drag_prev_gx) / dt if dt > 1e-4 else 0.0
        self._drag_prev_gx = self.gx
        self.drag_vx = lerp(self.drag_vx, vx, min(1.0, dt * 11.0))
        target = clamp(self.drag_vx * 0.045, -22.0, 22.0)
        self._drag_rot = lerp(self._drag_rot, target, min(1.0, dt * 12.0))
        stretch = min(0.06, abs(self.drag_vx) * 0.000045)
        # 甩晕：速度越快越晕，头冒小星星、身体打晃
        unit = self.disp_h / 230.0
        spin = abs(self.drag_vx) / (1650.0 * unit)
        if spin > 0.9:
            self._dizzy = min(1.0, self._dizzy + dt * 1.9)
            if not self._dizzy_said and self._dizzy > 0.35:
                self._dizzy_said = True
                self.say(random.choice(LINES_DIZZY), 2.0)
        elif spin < 0.4:
            self._dizzy = max(0.0, self._dizzy - dt * 0.8)
        if self._dizzy > 0.05:
            self._dizzy_acc += dt
            if self._dizzy_acc > 0.09:
                self._dizzy_acc = 0.0
                self._spawn_dizzy_star()
        wob = math.sin(self.time * 17.0) * 7.0 * self._dizzy
        self._pv("drag", rot=self._drag_rot + wob, sx=1.0 - stretch * 0.5, sy=1.0 + stretch, shadow=0.0)
        # 拖到屏幕顶边 → 挂在边缘荡秋千
        geo = QApplication.primaryScreen().availableGeometry()
        if self.gy - self.disp_h * 1.02 <= geo.top() + 3.0:
            self._pressing = False
            self._maybe_drag = False
            self._release_mouse()
            self._enter_hang()

    def _tick_fall(self, dt):
        g = 9.5 * self.disp_h
        self.vy = clamp(self.vy + g * dt, -2600.0, 2600.0)
        self.gy += self.vy * dt
        # 水平惯性（带空气阻力，撞到屏幕边缘会反弹）——始终限制在屏幕内
        self.gx += self.vx * dt
        self.vx *= math.exp(-dt * 1.7)
        geo = QApplication.primaryScreen().availableGeometry()
        hw = self.W / 2.0
        ml = geo.left() + hw
        mr = geo.right() - hw
        if self.gx < ml:
            self.gx = ml
            self.vx = -self.vx * 0.5
        elif self.gx > mr:
            self.gx = mr
            self.vx = -self.vx * 0.5
        if abs(self.vx) < 12.0:
            self.vx = 0.0
        ground = self._ground_y()
        if self.gy >= ground:
            self.gy = ground
            if self.vy > 0.85 * self.disp_h:
                self.vy = -self.vy * 0.42
                self.vx *= 0.6
                self.squash = 1.0
                self._spawn_dust()
                self._bounced = True
            else:
                self.vy = 0.0
                self.vx = 0.0
                self.squash = max(self.squash, 0.75)
                self.fall_rot = 0.0
                if self._dizzy > 0.4:
                    self.say(random.choice(["呜…晕乎乎的…", "再也不敢转这么快了…", "哦鲸鲸…下次轻点甩…"]), 1.9)
                else:
                    self.say(random.choice(LINES_LAND), 1.8)
                self._dizzy = 0.0
                self._enter_idle()
                return
        # 下落时只做小幅度倾斜晃动（不再整圈翻转/横躺），并且很快回正
        wobble = math.sin(self.time * 9.0) * 7.0 * self._dizzy
        self.fall_rot = clamp(self.fall_rot, -26.0, 26.0)
        self.fall_rot *= math.exp(-dt * 7.0)
        self.squash *= math.exp(-dt * 10.0)
        if self._dizzy > 0.3:
            self._dizzy_acc += dt
            if self._dizzy_acc > 0.1:
                self._dizzy_acc = 0.0
                self._spawn_dizzy_star()
        self._pv("idle", rot=self.fall_rot + wobble, sx=1.0 + 0.10 * self.squash, sy=1.0 - 0.10 * self.squash, shadow=0.0)

    # ---- 新增状态：表情 / 生闷气 / 荡秋千
    def _tick_emote(self, dt):
        t = self.state_t
        pose, dur, shake = self._emote or ("idle", 1.5, False)
        if shake:
            dx = math.sin(2.0 * math.pi * 11.0 * t) * 0.012 * self.disp_h * max(0.2, 1.0 - t / dur)
            self._pv(pose, dx=dx, sy=1.0 + 0.012 * math.sin(2.0 * math.pi * 3.0 * t))
        else:
            # 害羞：轻轻扭动 + 偶尔飘爱心
            rot = math.sin(2.0 * math.pi * 2.2 * t) * 3.2
            dy = -abs(math.sin(2.0 * math.pi * 1.6 * t)) * 0.010 * self.disp_h
            self._pv(pose, dy=dy, sx=1.0 - 0.012 * math.sin(2.0 * math.pi * 2.2 * t), rot=rot)
            self._pat_acc += dt
            if self._pat_acc > 0.38:
                self._pat_acc = 0.0
                self._spawn_hearts(1)
        if t >= dur:
            self._enter_idle()

    def _tick_sulk(self, dt):
        t = self.state_t
        geo = QApplication.primaryScreen().availableGeometry()
        self.gy = self._ground_y()
        dist = abs(self.sulk_target - self.gx)
        if dist > 6.0:
            # 低着头慢吞吞走向角落（复用走路循环，速度放慢、不外露开心）
            speed = 0.36 * self.disp_h
            step_px = 0.19 * self.disp_h
            x0 = self._game_x
            self.gx += self._sulk_dir * min(dist, speed * dt)
            self._game_x = x0 + min(dist, speed * dt) / step_px * 4.0
            pose, kw, ok = self._walk_cycle_state(self._game_x, self._sulk_dir)
            if ok:
                self._pv(pose, **kw)
            else:
                self._pv("idle", rot=self._sulk_dir * 4.0)
        else:
            self.gx = self.sulk_target
            if not self._sulk_said:
                self._sulk_said = True
                self.say(random.choice(LINES_SULK), 2.6)
            pm = self.skins[self.skin]["pm"]
            pose = "sad" if "sad" in pm else ("angry" if "angry" in pm else "idle")
            bob = math.sin(2.0 * math.pi * 0.45 * t)
            self._pv(pose, dy=0.012 * self.disp_h + 0.004 * self.disp_h * bob, sy=0.985, rot=self._sulk_dir * -2.5)
        if t > 240.0:
            self._enter_idle()

    def _tick_hang(self, dt):
        t = self.state_t
        geo = QApplication.primaryScreen().availableGeometry()
        skin = self.skins[self.skin]
        pm = skin["pm"]
        # 像荡秋千：以抓住顶边的手为轴心，钟摆式左右大幅度来回摆，起手逐渐加力后持续摆动
        ramp = min(1.0, t / 0.85)
        ang = ramp * (17.0 * math.sin(2.0 * math.pi * 0.52 * t)
                      + 3.5 * math.sin(2.0 * math.pi * 0.27 * t + 0.7))
        sc = 1.0
        self.gx = self._hang_x
        if "hang" in pm:
            w, h = skin["size"]["hang"]
            # 用真正的秋千立绘：两根绳子分别挂在屏幕上沿两侧，绕两绳中点（挂点）钟摆式大摆
            pivx = HANG_PIV_X.get(self.skin, 0.04) * h
            hidden = HANG_HIDDEN.get(self.skin, 0.08) * h + 4.0
            self.gy = geo.top() + h - hidden
            self._pv("hang", rot=ang, shadow=0.0, flip=1, pivot=(pivx, -h))
        else:
            # 没有专用秋千立绘的皮肤：退回拖拽立绘，也绕顶端摆
            w, h = skin["size"]["drag"]
            hidden = 0.06 * h + 4.0
            self.gy = geo.top() + h - hidden
            self._pv("drag", rot=ang, shadow=0.0, flip=1, pivot=(0.0, -h))
        # 摆到高处时冒小星星/音符，像荡秋千带起的风
        self._pat_acc += dt
        if self._pat_acc > 0.24:
            self._pat_acc = 0.0
            if abs(ang) > 8.0 and len(self.particles) < 24 and random.random() < 0.8:
                side = 1 if ang > 0 else -1
                px = self.ax + side * self.disp_h * (0.34 + random.uniform(-0.08, 0.10))
                py = self.ay - self.disp_h * (0.55 + random.uniform(-0.15, 0.2))
                self.particles.append(Particle(
                    px, py, -side * random.uniform(18, 48), random.uniform(-18, 8),
                    random.uniform(0.45, 0.72), text=random.choice(("♪", "✦", "～", "♪")),
                    color=(116, 170, 240), size=13, kind="text"))
        # 荡着荡着偶尔再喊一句
        if not hasattr(self, "_hang_say_at"):
            self._hang_say_at = 3.2
        if t > self._hang_say_at and not self._bubble_active():
            self._hang_say_at = t + random.uniform(4.5, 7.0)
            self.say(random.choice(LINES_HANG_SWING), 1.9)

    def _tick_pat(self, dt):
        t = self.state_t
        T = self.pat_dur
        env = max(0.0, 1.0 - t / T)
        ph = 2.0 * math.pi * 2.4 * t
        u = abs(math.sin(ph * 0.5))
        dy = -0.085 * self.disp_h * u * (env ** 0.6)
        sy = 1.0 + 0.035 * u * env
        sx = 1.0 - 0.020 * u * env
        rot = math.sin(2.0 * math.pi * 1.5 * t) * 4.0 * env
        self._pv("pat", dy=dy, sx=sx, sy=sy, rot=rot)
        self._pat_acc += dt
        if t < T * 0.78 and self._pat_acc > 0.20:
            self._pat_acc = 0.0
            self._spawn_hearts()
        if t >= T:
            self._enter_idle()

    def _tick_angry(self, dt):
        t = self.state_t
        T = 2.6
        decay = max(0.15, 1.0 - t / T)
        dx = math.sin(2.0 * math.pi * 15.0 * t) * 0.022 * self.disp_h * decay
        sy = 1.0 + 0.018 * math.sin(2.0 * math.pi * 4.0 * t)
        self._pv("angry", dx=dx, sy=sy, rot=math.sin(2.0 * math.pi * 7.5 * t) * 1.6 * decay)
        if t >= T:
            self._enter_idle()

    def _tick_eat(self, dt):
        t = self.state_t
        spec = FOODS.get(self.food, FOODS["rice"])
        T = spec["T"]
        chew_hz = spec["chew"]
        chew = math.sin(2.0 * math.pi * chew_hz * t)
        sy = 1.0 + 0.032 * chew
        sx = 1.0 - 0.016 * chew
        dy = -abs(math.sin(2.0 * math.pi * 1.25 * t)) * 0.018 * self.disp_h
        rot = math.sin(2.0 * math.pi * 1.25 * t) * 2.0
        eat_pose = "eat_" + self.food
        if eat_pose not in self.skins[self.skin]["pm"]:
            eat_pose = "eat"
        self._pv(eat_pose, dy=dy, sx=sx, sy=sy, rot=rot)
        self._pat_acc += dt
        if self._pat_acc > (0.33 if self.food == "rice" else 0.26):
            self._pat_acc = 0.0
            self._spawn_food_fx(self.food)
        if t > T * 0.62 and not self._eat_end_said:
            self._eat_end_said = True
            self.say(random.choice(spec["end"]), 1.9)
        if t >= T:
            self._enter_pat(1.4, speak=False)

    def _tick_sleep(self, dt):
        b = math.sin(self.time * 2.0 * math.pi * 0.33)
        self._pv("sleep", sx=1.0 + 0.014 * b, sy=1.0 - 0.012 * b)
        self._z_acc += dt
        if self._z_acc > 1.05:
            self._z_acc = 0.0
            self._spawn_z()

    def _tick_wake(self, dt):
        t = self.state_t
        T = 1.5
        wob = math.sin(2.0 * math.pi * 2.0 * t) * math.exp(-t * 2.4)
        sy = 1.0 + 0.075 * wob
        sx = 1.0 - 0.045 * wob
        dy = -0.02 * self.disp_h * max(0.0, math.sin(math.pi * t / T))
        self._pv("wake", dy=dy, sx=sx, sy=sy)
        if t >= T:
            self._enter_idle()

    def _tick_hop(self, dt):
        t = self.state_t
        T = 1.15
        p = clamp(t / T, 0.0, 1.0)
        dy = -0.30 * self.disp_h * math.sin(math.pi * p)
        self._pv("jump", dy=dy, sx=1.0, sy=1.0, rot=math.sin(math.pi * p) * 3.0)
        if t >= T:
            self.squash = 0.6
            self._enter_idle()

    # ------------------------------------------------------------ 小游戏：接白米饭
    def _close_overlay(self):
        ov = self._game_overlay
        self._game_overlay = None
        if ov is not None:
            try:
                ov.close()
                ov.deleteLater()
            except Exception:
                pass

    def _start_game(self):
        if self.state in ("drag", "fall"):
            return
        self._cancel_game()
        geo = QApplication.primaryScreen().availableGeometry()
        # 接饭区域：居中、约占屏幕宽度的 42%（520~860px），不会横跨整个屏幕
        play_w = clamp(int(geo.width() * 0.42), 520, 860)
        pcx = geo.center().x()
        g = {
            "geo": (geo.left(), geo.top(), geo.right(), geo.bottom()),
            "play": (pcx - play_w / 2.0, pcx + play_w / 2.0),
            "t": GAME_DURATION, "dur": GAME_DURATION,
            "score": 0, "caught": 0, "missed": 0, "combo": 0, "best_combo": 0,
            "grains": [], "popups": [], "spawn_acc": 0.0, "hit_flash": 0.0,
            "next_milestone": 5,
        }
        self._game = g
        self._set_state("game")
        self._game_hold = False
        self._game_x = 0.0
        self._game_vx = 0.0
        self._game_dir = 1
        self.idle_emote = None
        self.last_interaction = self.time
        self.gx = pcx
        self.gy = self._ground_y()
        self._apply_pos(force=True)
        ov = GameOverlay(self)
        ov.setGeometry(geo)
        ov.set_data(g, self.best_game)
        ov.show()
        self._game_overlay = ov
        self.raise_()
        self.say(random.choice(LINES_GAME_START), 2.6)

    def _spawn_grain(self, g):
        l, t, r, b = g["geo"]
        pl, pr = g["play"]
        prog = 1.0 - clamp(g["t"] / g["dur"], 0.0, 1.0)
        fall_time = lerp(2.25, 1.30, prog)           # 越到后面落得越快
        travel = self._ground_y() - t
        vy = travel / fall_time
        g["grains"].append({
            "x": random.uniform(pl + 36.0, pr - 36.0), "draw_x": 0.0, "y": t - 14.0,
            "vy": vy, "t": 0.0,
            "sway": random.uniform(10.0, 26.0), "phase": random.uniform(0.0, 6.283),
            "rot": random.uniform(-12.0, 12.0), "rot_v": random.uniform(-26.0, 26.0),
            "size": random.uniform(50.0, 60.0),     # 一碗白米饭的碗口宽度
        })

    def _spawn_catch_fx(self, sx, sy):
        """在接住的位置飘出小星星/爱心（把屏幕坐标换算到窗口内坐标）。"""
        lx = self.W / 2.0 + (sx - self.gx)
        ly = self.ay + (sy - self.gy)
        for _ in range(2):
            text = random.choice(["✦", "♥", "♪", "✧"])
            color = random.choice([(255, 196, 60), (255, 143, 177), (127, 184, 240)])
            self.particles.append(Particle(
                lx + random.uniform(-10, 10), ly + random.uniform(-6, 6),
                random.uniform(-26, 26), random.uniform(-74, -38), random.uniform(0.5, 0.9),
                text=text, color=color, size=random.uniform(12, 17),
            ))

    def _tick_game(self, dt):
        g = self._game
        if g is None:
            self._enter_idle()
            return
        l, t, r, b = g["geo"]
        pl, pr = g["play"]
        ground = self._ground_y()
        prev_gx = self.gx
        margin = 0.30 * self.W
        # 按住左键 → 肥鱼跟着鼠标在接饭区域内水平移动（鼠标左键放在她身上控制左右）
        if self._game_hold:
            target = clamp(self._cursor.x(), pl + margin, pr - margin)
            self.gx = lerp(self.gx, target, min(1.0, dt * 16.0))
            self.gx = clamp(self.gx, pl + margin, pr - margin)
        else:
            self.gx = clamp(self.gx, pl + margin, pr - margin)
        self.gy = ground
        self._game_vx = (self.gx - prev_gx) / dt if dt > 1e-4 else 0.0
        speed = abs(self._game_vx)
        if speed > 0.05 * self.disp_h:
            self._game_dir = 1 if self._game_vx > 0 else -1

        # 倒计时 & 投放米粒
        g["t"] = max(0.0, g["t"] - dt)
        g["hit_flash"] = max(0.0, g["hit_flash"] - dt)
        prog = 1.0 - g["t"] / g["dur"]
        interval = lerp(0.64, 0.34, prog)
        g["spawn_acc"] += dt
        guard = 0
        while g["spawn_acc"] >= interval and guard < 4 and g["t"] > 0.0:
            g["spawn_acc"] -= interval
            guard += 1
            self._spawn_grain(g)

        # 更新米粒：判断接住 / 漏掉
        catch_y = ground - 0.56 * self.disp_h
        catch_r = 0.31 * self.disp_h
        kept = []
        for gr in g["grains"]:
            gr["t"] += dt
            gr["y"] += gr["vy"] * dt
            gr["rot"] += gr["rot_v"] * dt
            x = gr["x"] + math.sin(gr["phase"] + gr["t"] * 2.4) * gr["sway"]
            gr["draw_x"] = x
            if gr["y"] >= catch_y:
                if abs(x - self.gx) <= catch_r:
                    g["score"] += 1
                    g["caught"] += 1
                    g["combo"] += 1
                    g["best_combo"] = max(g["best_combo"], g["combo"])
                    g["hit_flash"] = 0.22
                    extra = f"  x{g['combo']}" if g["combo"] >= 3 else ""
                    g["popups"].append({"x": x, "y": catch_y - 10.0, "age": 0.0, "ttl": 0.7,
                                        "text": "+1" + extra,
                                        "color": (255, 170, 40) if g["combo"] >= 3 else (72, 132, 220)})
                    self._spawn_catch_fx(x, catch_y)
                    if g["score"] >= g["next_milestone"]:
                        g["next_milestone"] += 6
                        self.say(random.choice(LINES_GAME_MILESTONE), 1.5)
                    continue
                if gr["y"] >= ground - 6.0:
                    g["combo"] = 0
                    g["missed"] += 1
                    g["popups"].append({"x": x, "y": ground - 30.0, "age": 0.0, "ttl": 0.6,
                                        "text": "漏了…", "color": (150, 165, 190)})
                    continue
            kept.append(gr)
        g["grains"] = kept
        for pp in g["popups"]:
            pp["age"] += dt
            pp["y"] -= 34.0 * dt
        g["popups"] = [pp for pp in g["popups"] if pp["age"] < pp["ttl"]]

        # 角色动作：接到时短暂干饭咀嚼，移动时播放走路循环，站定转身看鼠标
        if g["hit_flash"] > 0.0:
            k = g["hit_flash"] / 0.22
            chew = math.sin(math.pi * k)
            self._pv("eat", sy=1.0 + 0.05 * chew, sx=1.0 - 0.03 * chew, dy=-0.02 * self.disp_h * chew)
        elif speed > 0.06 * self.disp_h:
            step_px = 0.19 * self.disp_h
            self._game_x += speed * dt / step_px * 4.0
            pose, kw, ok = self._walk_cycle_state(self._game_x, self._game_dir)
            if ok:
                self._pv(pose, **kw)
            else:
                self._pv("idle", rot=self._game_dir * 3.0)
        else:
            fl = -1 if self._cursor.x() < self.gx - 0.08 * self.disp_h else 1
            lean = clamp((self._cursor.x() - self.gx) / (2.0 * self.disp_h), -1.0, 1.0) * 2.5
            breath = math.sin(2.0 * math.pi * self.time / 2.8)
            self._pv("idle", dy=-0.010 * self.disp_h * breath, rot=lean, flip=fl)

        if self._game_overlay is not None:
            self._game_overlay.set_data(g, self.best_game)
            self._game_overlay.update()
        if g["t"] <= 0.0:
            self._finish_game()

    def _finish_game(self):
        g = self._game
        if g is None:
            return
        score = g["score"]
        self._close_overlay()
        self._game = None
        # 如果结束时还按着左键：保持鼠标捕获直到真正松开，期间不触发拖动/点击，保证结算反应完整显示
        self._end_game_input()
        if score > self.best_game:
            self.best_game = score
        self._record_game("rice", score)
        self._save_config()
        tier = "poor"
        for th, name in GAME_TIERS:
            if score >= th:
                tier = name
                break
        self.last_interaction = self.time
        if tier == "amazing":
            # 大丰收：蹦起来欢呼 + 爱心礼花（先蹦，再保留得分台词）
            for _ in range(28):
                self._spawn_hearts()
            self._enter_hop()
            self.say(random.choice(LINES_GAME_AMAZING).format(n=score), 3.4)
        elif tier == "great":
            self.say(random.choice(LINES_GAME_GREAT).format(n=score), 2.8)
            for _ in range(16):
                self._spawn_hearts()
            self._enter_pat(2.8, speak=False)
        elif tier == "normal":
            self.say(random.choice(LINES_GAME_NORMAL).format(n=score), 2.4)
            self._enter_pat(2.0, speak=False)
        else:
            self.say(random.choice(LINES_GAME_POOR).format(n=score), 2.8)
            pm = self.skins[self.skin]["pm"]
            pose = "sad" if "sad" in pm else "angry"
            self._enter_emote(pose, 3.0, None, shake=(pose == "angry"))

    # ------------------------------------------------------------ 粒子生成
    def _spawn_hearts(self, n=None):
        dx = getattr(self, "_pose", {}).get("dx", 0.0)
        dy = getattr(self, "_pose", {}).get("dy", 0.0)
        x = self.ax + dx + random.uniform(-0.24, 0.24) * self.disp_h
        y = self.ay + dy - self.disp_h * random.uniform(0.86, 1.0)
        text = random.choice(["♥", "♥", "♡", "✦", "♪"])
        color = random.choice([(255, 143, 177), (255, 207, 92), (127, 184, 240), (255, 170, 195)])
        self.particles.append(Particle(
            x, y, random.uniform(-14, 14), random.uniform(-58, -32), random.uniform(1.0, 1.5),
            text=text, color=color, size=random.uniform(13, 19), grav=6.0,
        ))

    def _spawn_food_fx(self, food="rice"):
        dx = getattr(self, "_pose", {}).get("dx", 0.0)
        dy = getattr(self, "_pose", {}).get("dy", 0.0)
        x = self.ax + dx + random.uniform(-0.12, 0.16) * self.disp_h
        y = self.ay + dy - self.disp_h * random.uniform(0.45, 0.56)
        if food == "rice":
            # 白米饭：白色米粒 + 小星星
            self.particles.append(Particle(
                x, y, random.uniform(-26, 26), random.uniform(-52, -26), random.uniform(0.6, 1.0),
                color=(255, 255, 255), size=random.uniform(2.6, 4.2), grav=140.0, kind="rice",
            ))
            text = random.choice(["✦", "♥", "♪"])
            color = random.choice([(255, 207, 92), (255, 143, 177), (127, 184, 240)])
            self.particles.append(Particle(
                x + 10, y - 10, random.uniform(-16, 22), random.uniform(-48, -26), random.uniform(0.8, 1.3),
                text=text, color=color, size=random.uniform(11, 17),
            ))
        elif food == "fish":
            self.particles.append(Particle(
                x, y, random.uniform(-22, 22), random.uniform(-46, -24), random.uniform(0.7, 1.1),
                color=(255, 176, 102), size=random.uniform(3.0, 4.6), grav=90.0, kind="dot",
            ))
            self.particles.append(Particle(
                x - 8, y - 6, random.uniform(-14, 18), random.uniform(-42, -24), random.uniform(0.7, 1.1),
                text="✦", color=(255, 196, 120), size=random.uniform(11, 15),
            ))
        elif food == "cake":
            self.particles.append(Particle(
                x, y, random.uniform(-18, 18), random.uniform(-52, -30), random.uniform(1.0, 1.5),
                text=random.choice(["♥", "♪", "♡"]), color=random.choice([(255, 130, 170), (255, 90, 140), (255, 178, 206)]),
                size=random.uniform(13, 18),
            ))
        else:  # tea：珍珠 + 气泡
            self.particles.append(Particle(
                x, y, random.uniform(-12, 12), random.uniform(-30, -18), random.uniform(1.0, 1.5),
                color=(176, 132, 220), size=random.uniform(2.4, 3.6), kind="ring", grow=5.0,
            ))
            self.particles.append(Particle(
                x + 12, y - 4, random.uniform(-10, 14), random.uniform(-40, -24), random.uniform(0.8, 1.3),
                color=(150, 96, 190), size=random.uniform(2.6, 3.8), grav=70.0, kind="dot",
            ))
            self.particles.append(Particle(
                x - 14, y, random.uniform(-8, 8), random.uniform(-38, -24), random.uniform(0.7, 1.1),
                text="♪", color=(186, 140, 230), size=random.uniform(11, 15),
            ))

    def _spawn_dizzy_star(self):
        """甩晕时头顶绕圈的小星星。"""
        a = self.time * 11.0 + random.uniform(0, 6.28)
        cx = self.ax + getattr(self, "_pose", {}).get("dx", 0.0)
        cy = self.ay + getattr(self, "_pose", {}).get("dy", 0.0) - self.disp_h * 1.0
        r = self.disp_h * 0.16
        self.particles.append(Particle(
            cx + math.cos(a) * r, cy + math.sin(a) * r * 0.35,
            math.cos(a + 1.57) * 26, math.sin(a + 1.57) * 10, 0.55,
            text=random.choice(["✦", "✧", "★"]), color=random.choice([(255, 208, 80), (255, 232, 120), (255, 180, 90)]),
            size=random.uniform(11, 15),
        ))

    def _spawn_eat_fx(self):
        self._spawn_food_fx(self.food)

    def _spawn_z(self):
        x = self.ax + 0.26 * self.disp_h + random.uniform(-8, 8)
        y = self.ay - 0.64 * self.disp_h + random.uniform(-6, 6)
        self.particles.append(Particle(
            x, y, random.uniform(10, 18), random.uniform(-26, -18), 2.8,
            text="Z", color=(127, 168, 230), size=13.0, grow=4.5,
        ))

    def _spawn_dust(self):
        dx = getattr(self, "_pose", {}).get("dx", 0.0)
        for i in range(7):
            side = -1 if i % 2 == 0 else 1
            x = self.ax + dx + side * random.uniform(0.06, 0.26) * self.disp_h
            y = self.ay - random.uniform(0, 0.02) * self.disp_h
            self.particles.append(Particle(
                x, y, side * random.uniform(24, 70), random.uniform(-30, -6), random.uniform(0.3, 0.55),
                color=(170, 190, 220), size=random.uniform(3.0, 6.0), grav=60.0, kind="dot",
            ))

    # ------------------------------------------------------------ 绘制
    def _render(self):
        img = QImage(self.W, self.H, QImage.Format_ARGB32_Premultiplied)
        img.fill(Qt.transparent)
        p = QPainter(img)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)

        pv = getattr(self, "_pose", None)
        if pv is None:
            self._pv("idle")
            pv = self._pose
        pose = pv["pose"]
        skin = self.skins[self.skin]
        if pose not in skin["pm"]:
            # 当前皮肤没有这个姿势的立绘时退回待机图（例如浅蓝形象没有 wake 表情）
            pose = "idle"
        pm = skin["pm"][pose]
        w, h = skin["size"][pose]
        axp = skin["anchor"].get(pose, w / 2.0)
        ax, ay = self.ax, self.ay

        # 地面阴影
        sh = pv.get("shadow", 1.0)
        if sh > 0.02:
            rad = self.disp_h * 0.36 * (0.55 + 0.45 * sh)
            p.save()
            p.translate(ax + pv["dx"], ay + 2.0)
            p.scale(1.0, 0.26)
            grad = QRadialGradient(QPointF(0.0, 0.0), rad)
            grad.setColorAt(0.0, _rgba(24, 46, 88, 78 * sh))
            grad.setColorAt(0.62, _rgba(24, 46, 88, 34 * sh))
            grad.setColorAt(1.0, _rgba(24, 46, 88, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(grad))
            p.drawEllipse(QPointF(0.0, 0.0), rad, rad)
            p.restore()

        # 角色立绘
        p.save()
        p.translate(ax + pv["dx"], ay + pv["dy"])
        piv = pv.get("pivot")
        if piv is not None:
            # 绕指定支点旋转（例如荡秋千时绕顶边抓握点摆动）
            p.translate(piv[0], piv[1])
            p.rotate(pv["rot"])
            p.translate(-piv[0], -piv[1])
        else:
            p.rotate(pv["rot"])
        p.scale(pv["sx"] * pv["flip"], pv["sy"])
        if getattr(self, "lion_hat", False):
            self._render_lion_hat_back(p, self.skin, pose, w, h, axp)
        p.drawPixmap(QRectF(-axp, -h, w, h), pm, QRectF(pm.rect()))
        if self.xmas:
            self._render_xmas_accessories(p, self.skin, pose, w, h, axp)
        if getattr(self, "lion_hat", False):
            self._render_lion_hat(p, self.skin, pose, w, h, axp)
        p.restore()

        self._head_y = ay + pv["dy"] - self.disp_h * 0.97

        # 粒子
        for pt in self.particles:
            k = 1.0 - pt.age / pt.ttl
            if k <= 0.0:
                continue
            if pt.kind == "dot":
                p.setPen(Qt.NoPen)
                p.setBrush(_rgba(*pt.color, 150 * k))
                p.drawEllipse(QPointF(pt.x, pt.y), pt.size, pt.size)
            elif pt.kind == "rice":
                # 白米粒：带一点阴影的小椭圆
                a = 235 * min(1.0, k * 2.2)
                p.save()
                p.translate(pt.x, pt.y)
                p.rotate((pt.vx * 1.4) % 360)
                p.setPen(Qt.NoPen)
                p.setBrush(_rgba(60, 80, 120, a * 0.35))
                p.drawRoundedRect(QRectF(-pt.size + 1.0, -pt.size * 0.52 + 1.2, pt.size * 2, pt.size * 1.04), pt.size * 0.5, pt.size * 0.5)
                p.setBrush(_rgba(255, 255, 255, a))
                p.drawRoundedRect(QRectF(-pt.size, -pt.size * 0.52, pt.size * 2, pt.size * 1.04), pt.size * 0.5, pt.size * 0.5)
                p.restore()
            elif pt.kind == "snow":
                # 小雪花：六角细线 + 中心亮点
                a = 235 * min(1.0, k * 2.2) * min(1.0, pt.age / 0.25)
                p.save()
                p.translate(pt.x, pt.y)
                p.rotate((pt.age * 80.0 + pt.x * 0.7) % 360)
                r = pt.size
                shpen = QPen(_rgba(96, 150, 220, a * 0.42))
                shpen.setWidthF(max(2.0, pt.size * 0.34 + 1.8))
                shpen.setCapStyle(Qt.RoundCap)
                p.setPen(shpen)
                for ang in (0, 60, 120):
                    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
                    p.drawLine(QPointF(-r * ca, -r * sa), QPointF(r * ca, r * sa))
                pen = QPen(_rgba(255, 255, 255, a))
                pen.setWidthF(max(1.0, pt.size * 0.34))
                pen.setCapStyle(Qt.RoundCap)
                p.setPen(pen)
                for ang in (0, 60, 120):
                    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
                    p.drawLine(QPointF(-r * ca, -r * sa), QPointF(r * ca, r * sa))
                p.setPen(Qt.NoPen)
                p.setBrush(_rgba(255, 255, 255, a))
                p.drawEllipse(QPointF(0.0, 0.0), max(0.8, pt.size * 0.28), max(0.8, pt.size * 0.28))
                p.restore()
            elif pt.kind == "ring":
                pen = QPen(_rgba(*pt.color, 200 * k))
                pen.setWidthF(1.6)
                p.setPen(pen)
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(QPointF(pt.x, pt.y), pt.size, pt.size)
            elif pt.kind == "key":
                # 键帽：圆角小方块 + 键名，像从键盘上蹦出来一样往上飘
                a = 255 * min(1.0, k * 2.0)
                pop = min(1.0, pt.age / 0.09)
                label = pt.text if len(pt.text) <= 2 else pt.text[:2]
                bw = max(22.0, 13.0 + len(label) * 9.0) * (0.72 + 0.28 * pop)
                bh = 21.0 * (0.72 + 0.28 * pop)
                p.save()
                p.translate(pt.x, pt.y)
                p.rotate(clamp(pt.vx * 0.18, -14.0, 14.0))
                p.setPen(Qt.NoPen)
                p.setBrush(_rgba(70, 104, 166, a * 0.28))
                p.drawRoundedRect(QRectF(-bw / 2.0, -bh / 2.0 + 2.4, bw, bh), 5.0, 5.0)
                p.setBrush(_rgba(255, 255, 255, a * 0.96))
                p.drawRoundedRect(QRectF(-bw / 2.0, -bh / 2.0, bw, bh), 5.0, 5.0)
                pen = QPen(_rgba(92, 138, 214, a))
                pen.setWidthF(1.5)
                p.setPen(pen)
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(QRectF(-bw / 2.0, -bh / 2.0, bw, bh), 5.0, 5.0)
                f = QFont("Microsoft YaHei")
                f.setPixelSize(12 if len(label) <= 1 else 10)
                f.setBold(True)
                p.setFont(f)
                p.setPen(_rgba(*pt.color, a))
                p.drawText(QRectF(-bw / 2.0, -bh / 2.0, bw, bh), Qt.AlignCenter, label)
                p.restore()
            else:
                f = self._font(int(round(pt.size)))
                p.setFont(f)
                p.setPen(_rgba(*pt.color, 255 * min(1.0, k * 1.6)))
                p.drawText(QRectF(pt.x - 24, pt.y - 24, 48, 48), Qt.AlignCenter, pt.text)

        # 对话气泡
        self._draw_bubble(p)
        p.end()
        self._frame = img
        self.update()

    def _font(self, px):
        f = self._font_cache.get(px)
        if f is None:
            f = QFont("Microsoft YaHei")
            f.setPixelSize(max(8, px))
            self._font_cache[px] = f
        return f

    def _bubble_active(self):
        if not self.bubble:
            return False
        age = self.time - self.bubble["t0"]
        return 0.0 <= age <= self.bubble["ttl"]

    @staticmethod
    def _wrap_text(text, fm, max_w):
        lines = []
        for para in text.split("\n"):
            cur = ""
            for ch in para:
                if fm.horizontalAdvance(cur + ch) <= max_w or not cur:
                    cur += ch
                else:
                    lines.append(cur)
                    cur = ch
            lines.append(cur)
        return lines or [""]

    def _draw_bubble(self, p):
        if not self._bubble_active():
            return
        age = self.time - self.bubble["t0"]
        ttl = self.bubble["ttl"]
        fade = 1.0
        if age < 0.14:
            fade = age / 0.14
        elif age > ttl - 0.35:
            fade = max(0.0, (ttl - age) / 0.35)
        fade = clamp(fade, 0.0, 1.0)

        font = self._font(int(round(14 * self.ui_scale())))
        fm = QFontMetrics(font)
        max_w = self.W - 36
        lines = self._wrap_text(self.bubble["text"], fm, max_w)
        tw = max(fm.horizontalAdvance(l) for l in lines)
        th = fm.lineSpacing() * len(lines)
        pad_x, pad_y = 11, 7
        bw = tw + pad_x * 2
        bh = th + pad_y * 2

        pv = getattr(self, "_pose", {"dx": 0.0})
        cx = self.ax + pv.get("dx", 0.0)
        bx = clamp(cx - bw / 2.0, 4.0, self.W - 4.0 - bw)
        by = self._head_y - bh - 10.0
        # 荡秋千时窗口顶部有部分伸到屏幕外（绳子从屏幕上沿垂下来），气泡要压回屏幕可见范围内
        min_y = 3.0
        if getattr(self, "state", "") == "hang":
            try:
                geo = QApplication.primaryScreen().availableGeometry()
                screen_y0 = self.ay - (self.gy - geo.top())
                min_y = max(min_y, screen_y0 + 4.0)
            except Exception:
                pass
        if by < min_y:
            by = min_y

        # 轻微弹出
        if age < 0.16:
            grow = 0.94 + 0.06 * (age / 0.16)
            cxb, cyb = bx + bw / 2.0, by + bh / 2.0
            p.save()
            p.translate(cxb, cyb)
            p.scale(grow, grow)
            p.translate(-cxb, -cyb)

        # 小尾巴
        tip_x = clamp(cx, bx + 16.0, bx + bw - 16.0)
        tail = QPolygonF([QPointF(tip_x - 6.0, by + bh - 1.0),
                          QPointF(tip_x + 6.0, by + bh - 1.0),
                          QPointF(tip_x, by + bh + 8.0)])
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(255, 255, 255, 244 * fade))
        p.drawPolygon(tail)

        path = QPainterPath()
        path.addRoundedRect(QRectF(bx, by, bw, bh), 11.0, 11.0)
        p.setBrush(_rgba(255, 255, 255, 246 * fade))
        pen = QPen(_rgba(120, 164, 228, 235 * fade))
        pen.setWidthF(1.6)
        p.setPen(pen)
        p.drawPath(path)

        p.setFont(font)
        p.setPen(_rgba(46, 62, 92, 255 * fade))
        y = by + pad_y + fm.ascent()
        for i, line in enumerate(lines):
            lw = fm.horizontalAdvance(line)
            p.drawText(QPointF(bx + (bw - lw) / 2.0, y + i * fm.lineSpacing()), line)

        if age < 0.16:
            p.restore()

    def paintEvent(self, e):
        if self._frame is not None:
            p = QPainter(self)
            p.setCompositionMode(QPainter.CompositionMode_Source)
            p.drawImage(0, 0, self._frame)
            p.end()

    # ------------------------------------------------------------ 鼠标穿透
    def _set_click_through(self, on):
        if self._click_through == on or not self._hwnd:
            return
        self._click_through = on
        GWL_EXSTYLE = -20
        WS_EX_TRANSPARENT = 0x20
        try:
            u = ctypes.windll.user32
            st = u.GetWindowLongW(self._hwnd, GWL_EXSTYLE)
            if on:
                st |= WS_EX_TRANSPARENT
            else:
                st &= ~WS_EX_TRANSPARENT
            u.SetWindowLongW(self._hwnd, GWL_EXSTYLE, st)
        except Exception:
            pass

    def _hit_test(self, x, y):
        img = self._frame
        if img is None:
            return False
        if not (0 <= x < self.W and 0 <= y < self.H):
            return False
        for ox, oy in ((0, 0), (-2, 0), (2, 0), (0, -2), (0, 2), (-4, 0), (4, 0)):
            xx, yy = x + ox, y + oy
            if 0 <= xx < self.W and 0 <= yy < self.H and qAlpha(img.pixel(xx, yy)) > 24:
                return True
        return False

    def _update_click_through(self):
        if (self._menu_open or self._pressing or self._ignore_mouse_until_release
                or self.state == "drag"):
            self._set_click_through(False)
            return
        loc = self.mapFromGlobal(self._cursor)
        hit = self._hit_test(loc.x(), loc.y())
        self._set_click_through(not hit)

    # ------------------------------------------------------------ 关闭
    def closeEvent(self, e):
        self._stop_kb_hook()
        self._stop_teaser(announce=False, restore_kb=False)
        self._close_overlay()
        self._save_config()
        super().closeEvent(e)


# ------------------------------------------------------------ 小游戏覆盖层（透明、鼠标穿透，只负责画白米饭和计分）
def _draw_rice_bowl(p, cx, cy, w, rot):
    """画一碗白米饭：碗口宽 w，碗口中心在 (cx, cy)。"""
    p.save()
    p.translate(cx, cy)
    p.rotate(rot)
    ink = _rgba(70, 104, 166, 255)
    pen = QPen(ink)
    pen.setWidthF(max(1.7, w * 0.042))
    pen.setJoinStyle(Qt.RoundJoin)
    pen.setCapStyle(Qt.RoundCap)

    # 1) 米饭堆：三团蓬松的白色小山（略窄于碗口，暖白色）
    rice = QPainterPath()
    rice.moveTo(-0.42 * w, 0.0)
    rice.cubicTo(-0.44 * w, -0.22 * w, -0.34 * w, -0.36 * w, -0.20 * w, -0.33 * w)
    rice.cubicTo(-0.13 * w, -0.47 * w, 0.13 * w, -0.47 * w, 0.20 * w, -0.33 * w)
    rice.cubicTo(0.34 * w, -0.36 * w, 0.44 * w, -0.22 * w, 0.42 * w, 0.0)
    rice.closeSubpath()
    p.setPen(pen)
    p.setBrush(_rgba(255, 252, 238, 255))
    p.drawPath(rice)
    # 米粒颗粒点缀
    p.setPen(Qt.NoPen)
    p.setBrush(_rgba(214, 206, 184, 255))
    for gx, gy, gr, ga in ((-0.24, -0.16, 0.038, -24), (0.02, -0.30, 0.040, 18), (0.24, -0.15, 0.038, 30),
                           (-0.06, -0.12, 0.034, -10), (0.12, -0.19, 0.032, 22), (-0.30, -0.24, 0.030, -30),
                           (0.30, -0.25, 0.030, 34)):
        p.save()
        p.translate(gx * w, gy * w)
        p.rotate(ga)
        p.drawEllipse(QPointF(0.0, 0.0), w * gr * 1.6, w * gr * 0.8)
        p.restore()

    # 2) 碗身：上宽下窄的圆底瓷碗
    bowl = QPainterPath()
    bowl.moveTo(-0.50 * w, -0.01 * w)
    bowl.lineTo(-0.455 * w, 0.20 * w)
    bowl.quadTo(-0.40 * w, 0.45 * w, 0.0, 0.45 * w)
    bowl.quadTo(0.40 * w, 0.45 * w, 0.455 * w, 0.20 * w)
    bowl.lineTo(0.50 * w, -0.01 * w)
    bowl.closeSubpath()
    p.setPen(pen)
    p.setBrush(_rgba(230, 241, 255, 255))
    p.drawPath(bowl)
    # 碗身装饰：淡蓝腰线 + 小鲸鱼
    p.save()
    p.setClipPath(bowl)
    p.setPen(Qt.NoPen)
    p.setBrush(_rgba(158, 192, 240, 240))
    p.drawRect(QRectF(-0.5 * w, 0.225 * w, w, 0.085 * w))
    p.setBrush(_rgba(255, 255, 255, 200))
    p.drawRect(QRectF(-0.5 * w, 0.255 * w, w, 0.028 * w))
    p.setBrush(_rgba(108, 148, 220, 255))
    p.drawEllipse(QPointF(0.0, 0.115 * w), 0.085 * w, 0.055 * w)
    p.drawEllipse(QPointF(-0.10 * w, 0.125 * w), 0.032 * w, 0.032 * w)
    p.restore()
    # 3) 碗口沿（盖住米饭根部）
    p.setPen(pen)
    p.setBrush(_rgba(246, 251, 255, 255))
    p.drawRoundedRect(QRectF(-0.53 * w, -0.065 * w, 1.06 * w, 0.115 * w), 0.055 * w, 0.055 * w)
    # 4) 碗底足
    p.setPen(pen)
    p.setBrush(_rgba(178, 206, 244, 255))
    p.drawRoundedRect(QRectF(-0.17 * w, 0.42 * w, 0.34 * w, 0.085 * w), 0.035 * w, 0.035 * w)
    p.restore()


# ------------------------------------------------------------ 逗猫棒覆盖层（透明、鼠标穿透）
class CatTeaserOverlay(QWidget):
    """逗猫棒：握把跟着鼠标（鼠标就在握把上），竿尖下方垂着一个海苔饭团。"""

    WAND_ANCHOR_X = 0.126    # 握把中心在逗猫棒图片里的归一化位置
    WAND_ANCHOR_Y = 0.659
    WAND_TIP_X = 0.800       # 竿尖小铃铛底部，绳子从这里垂下去
    WAND_TIP_Y = 0.512
    BAIT_APEX_Y = 0.45       # 饭团挂绳点（饭团顶部）相对饭团高度的位置

    def __init__(self, pet):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                         | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput)
        self.pet = pet
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._wand_pm = QPixmap(os.path.join(GAME_DIR, "teaser_wand.png"))
        self._bait_pm = QPixmap(os.path.join(GAME_DIR, "onigiri.png"))
        self._geo = None
        self._t = 0.0
        self._handle = QPointF(0.0, 0.0)
        self._bait_x = 0.0
        self._bait_y = 0.0
        self._bait_vx = 0.0
        self._init = False
        self._flip = False
        self._kick_t = 0.0

    def set_geo(self, geo):
        self._geo = geo
        self.setGeometry(geo)

    def _wand_w(self):
        return max(166.0, self.pet.disp_h * 0.98)

    def _wand_h(self):
        if self._wand_pm.isNull() or self._wand_pm.width() <= 0:
            return self._wand_w() * 0.74
        return self._wand_w() * self._wand_pm.height() / float(self._wand_pm.width())

    def _bait_w(self):
        return max(52.0, self.pet.disp_h * 0.33)

    def _bait_h(self):
        if self._bait_pm.isNull() or self._bait_pm.width() <= 0:
            return self._bait_w() * 0.98
        return self._bait_w() * self._bait_pm.height() / float(self._bait_pm.width())

    def _string_len(self):
        return max(94.0, self.pet.disp_h * 0.62)

    def _string_attach_local(self):
        """竿尖铃铛底部在覆盖层里的坐标（绳子从这里往下吊）。"""
        ww, wh = self._wand_w(), self._wand_h()
        sgn = -1.0 if self._flip else 1.0
        return QPointF(self._handle.x() + sgn * (self.WAND_TIP_X - self.WAND_ANCHOR_X) * ww,
                       self._handle.y() + (self.WAND_TIP_Y - self.WAND_ANCHOR_Y) * wh)

    def step(self, dt):
        geo = self._geo
        if geo is None:
            return
        self._t += dt
        cur = QCursor.pos()
        w = max(80.0, geo.width())
        h = max(140.0, geo.height())
        hx = clamp(cur.x() - geo.left(), 16.0, w - 16.0)
        hy = clamp(cur.y() - geo.top(), 16.0, h - 16.0)
        if not self._init:
            self._handle = QPointF(hx, hy)
            self._flip = hx > w - 150.0
            self._init = True
        else:
            # 握把平滑跟随鼠标（鼠标一直在握把上）
            k = min(1.0, max(0.0, dt) * 32.0)
            self._handle = QPointF(lerp(self._handle.x(), hx, k), lerp(self._handle.y(), hy, k))
            # 靠近屏幕右边时把逗猫棒镜像朝左，避免伸出去看不见
            if self._flip:
                if self._handle.x() < w - 200.0:
                    self._flip = False
            elif self._handle.x() > w - 150.0:
                self._flip = True
        attach = self._string_attach_local()
        bw = self._bait_w()
        bh = self._bait_h()
        L = self._string_len()
        target_x = attach.x()
        target_y = attach.y() + L + bh * 0.40 + math.sin(self._t * 2.2) * 3.0
        # 饭团不能掉出屏幕底部，否则鱼永远追不到
        target_y = min(target_y, geo.height() - bh * 0.48 - 2.0)
        if dt > 0.0:
            if self._bait_x == 0.0 and self._bait_y == 0.0:
                self._bait_x = target_x
            # 水平方向弹簧滞后 → 饭团在绳子末端晃荡
            self._bait_vx += (target_x - self._bait_x) * 105.0 * dt
            self._bait_vx *= math.exp(-dt * 6.2)
            self._bait_x += self._bait_vx * dt
        self._bait_y = target_y
        if self._kick_t > 0.0:
            self._kick_t = max(0.0, self._kick_t - dt)
        # 每帧重绘，逗猫棒才会实时跟着鼠标走
        self.update()

    def bait_screen_and_bottom(self):
        geo = self._geo
        bx = geo.left() + self._bait_x
        bottom = geo.top() + self._bait_y + self._bait_h() * 0.48
        return bx, bottom

    def kick(self):
        """饭团被碰到时晃一下（保留备用）。"""
        self._kick_t = 0.45
        self._bait_vx += random.uniform(-130.0, 130.0)

    def paintEvent(self, e):
        if not self._init or self._geo is None:
            return
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        handle = self._handle
        attach = self._string_attach_local()
        bx = self._bait_x
        by = self._bait_y
        bw = self._bait_w()
        bh = self._bait_h()
        L = max(1.0, self._string_len())

        # 晃动角度（弹簧滞后越大，饭团和绳子歪得越明显）
        ang = clamp(-(bx - attach.x()) / L * 1.15, -0.62, 0.62)
        rot_deg = math.degrees(ang) * 0.8
        kick_pop = 0.0
        if self._kick_t > 0.0:
            kf = self._kick_t / 0.45
            ang += math.sin((0.45 - self._kick_t) * 42.0) * 0.28 * kf
            rot_deg += math.sin((0.45 - self._kick_t) * 36.0) * 10.0 * kf
            kick_pop = -9.0 * kf

        # ---- 绳子：从竿尖铃铛垂到饭团顶端（浅蓝灰描边 + 奶白绳）
        a = bh * self.BAIT_APEX_Y
        rr = math.radians(rot_deg)
        topx = bx + math.sin(rr) * a
        topy = by + kick_pop - math.cos(rr) * a
        p.setPen(QPen(_rgba(52, 74, 110, 110), 2.8, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(attach, QPointF(topx, topy))
        p.setPen(QPen(_rgba(255, 250, 238, 248), 1.6, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(attach, QPointF(topx, topy))
        # 绳子中间的小粉珠
        mx, my = lerp(attach.x(), topx, 0.42), lerp(attach.y(), topy, 0.42)
        p.setPen(QPen(_rgba(160, 86, 104, 210), 1.1))
        p.setBrush(_rgba(255, 182, 196, 255))
        p.drawEllipse(QPointF(mx, my), 2.8, 2.8)

        # ---- 海苔饭团（透明 PNG 素材）
        if not self._bait_pm.isNull():
            p.save()
            p.translate(bx, by + kick_pop)
            p.rotate(rot_deg)
            p.drawPixmap(QRectF(-bw / 2.0, -bh / 2.0, bw, bh),
                         self._bait_pm, QRectF(self._bait_pm.rect()))
            p.restore()

        # ---- 逗猫棒（透明 PNG 素材）：握把中心钉在鼠标位置
        if not self._wand_pm.isNull():
            ww, wh = self._wand_w(), self._wand_h()
            p.save()
            p.translate(handle.x(), handle.y())
            if self._flip:
                p.scale(-1.0, 1.0)
            p.drawPixmap(QRectF(-self.WAND_ANCHOR_X * ww, -self.WAND_ANCHOR_Y * wh, ww, wh),
                         self._wand_pm, QRectF(self._wand_pm.rect()))
            p.restore()
        p.end()


class GameOverlay(QWidget):
    def __init__(self, pet):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                         | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput)
        self.pet = pet
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._g = None
        self._best = 0
        self._font_cache = {}

    def set_data(self, g, best):
        self._g = g
        self._best = best

    def _font(self, px, bold=False):
        key = (px, bold)
        f = self._font_cache.get(key)
        if f is None:
            f = QFont("Microsoft YaHei")
            f.setPixelSize(px)
            f.setBold(bold)
            self._font_cache[key] = f
        return f

    def paintEvent(self, e):
        g = self._g
        if not g:
            return
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        W, H = self.width(), self.height()
        l, t, r, b = g["geo"]
        pl, pr = g["play"]
        ox, oy = l, t
        pcx = (pl + pr) / 2.0 - ox

        # 接饭区域两侧的虚线栏杆（不再铺两侧阴影遮罩，保持桌面干净）
        rail_pen = QPen(_rgba(96, 146, 224, 210))
        rail_pen.setWidthF(2.6)
        rail_pen.setStyle(Qt.DashLine)
        rail_pen.setCapStyle(Qt.RoundCap)
        p.setPen(rail_pen)
        p.drawLine(QPointF(pl - ox, 74.0), QPointF(pl - ox, H - 6.0))
        p.drawLine(QPointF(pr - ox, 74.0), QPointF(pr - ox, H - 6.0))

        # 顶部计分条（居中在接饭区域上方）
        score = g["score"]
        left = g["t"]
        txt = f"接白米饭    接到 {score} 碗    剩余 {left:4.1f}s    最高 {self._best} 碗"
        f = self._font(17, True)
        fm = QFontMetrics(f)
        tw = fm.horizontalAdvance(txt)
        bw = tw + 44
        bh = 48
        bx = pcx - bw / 2.0
        by = 16.0
        path = QPainterPath()
        path.addRoundedRect(QRectF(bx, by, bw, bh), 16.0, 16.0)
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(255, 255, 255, 234))
        p.drawPath(path)
        pen = QPen(_rgba(120, 164, 228, 220))
        pen.setWidthF(1.6)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        # 时间进度条
        prog = clamp(left / g["dur"], 0.0, 1.0)
        bar_x, bar_y, bar_w, bar_h = bx + 16, by + bh - 13, bw - 32, 5
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(222, 232, 247, 255))
        p.drawRoundedRect(QRectF(bar_x, bar_y, bar_w, bar_h), 2.5, 2.5)
        bar_col = (255, 120, 110) if prog < 0.2 else ((255, 190, 80) if prog < 0.45 else (120, 176, 240))
        p.setBrush(_rgba(*bar_col, 255))
        p.drawRoundedRect(QRectF(bar_x, bar_y, max(bar_h, bar_w * prog), bar_h), 2.5, 2.5)
        p.setFont(f)
        p.setPen(_rgba(40, 62, 100, 255))
        p.drawText(QRectF(bx, by + 2, bw, bh - 14), Qt.AlignCenter, txt)
        # 操作提示
        fh = self._font(13, True)
        p.setFont(fh)
        p.setPen(_rgba(70, 96, 140, 230))
        p.drawText(QRectF(pcx - 240, by + bh + 6, 480, 24), Qt.AlignCenter,
                   "按住肥鱼左右拖动，接住掉下来的白米饭")
        if g["combo"] >= 3:
            f2 = self._font(15, True)
            p.setFont(f2)
            p.setPen(_rgba(255, 150, 40, 255))
            p.drawText(QRectF(bx + bw + 14, by + 4, 180, 30), Qt.AlignLeft | Qt.AlignVCenter, f"连击 x{g['combo']}")

        # 掉落物：一碗一碗的白米饭
        for gr in g["grains"]:
            x = gr.get("draw_x", gr["x"]) - ox
            y = gr["y"] - oy
            _draw_rice_bowl(p, x, y, gr["size"], gr["rot"])

        # +1 / 漏了 飘字
        fp = self._font(16, True)
        for pp in g["popups"]:
            k = 1.0 - pp["age"] / pp["ttl"]
            p.setFont(fp)
            p.setPen(_rgba(*pp["color"], 255 * clamp(k * 1.5, 0.0, 1.0)))
            p.drawText(QRectF(pp["x"] - ox - 70, pp["y"] - oy - 14, 140, 28), Qt.AlignCenter, pp["text"])
        p.end()


# ---------------------------------------------------------------- 小游戏：弹弹堂·扔 token 炸弹
GAME_DIR = os.path.join(ASSET_DIR, "game")
VW, VH = 1560.0, 600.0         # 游戏画板虚拟尺寸（加宽到 1560，弹弓肥鱼与积木塔拉开约一倍距离）
BOMB_G = 620.0                 # 重力（虚拟像素/秒²）
BOMB_GROUND = 548.0            # 桌面地面基准高度（无背景，直接置于屏幕底部）
BOMB_LAUNCH = (286.0, 438.0)   # 默认出手点（会按立绘手部微调）


class BombGameOverlay(QWidget):
    """两个弹射小游戏（同一个全屏透明叠加层）：

    - mode="bomb"：弹弹堂，肥鱼趴在地上往右边扔 token 炸弹；
    - mode="sling"：愤怒的小鸟，用弹弓把肥鱼自己弹出去撞塔。
    内部用 960x600 虚拟坐标系绘制，自适应屏幕；整个场景再按桌宠当前大小缩放，
    让画面里的肥鱼和桌面上选的「小/中/大」肥鱼一样大。
    """

    def __init__(self, pet, mode="bomb"):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.pet = pet
        self.mode = "sling" if mode == "sling" else "bomb"
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, False)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self._font_cache = {}
        self._pm = {}
        for name in ("bomb", "thief", "crate", "rice", "tea", "cake", "lie_maid", "lie_sky",
                     "fly_maid", "fly_sky", "back_maid", "back_sky"):
            pm = QPixmap(os.path.join(GAME_DIR, name + ".png"))
            self._pm[name] = pm
        self.skin = pet.skin if pet.skin in ("maid", "sky") else "sky"
        # 弹弓模式用待机立绘当肥鱼子弹（和平时桌宠是同一只）
        fish_pm = None
        try:
            fish_pm = pet.skins[self.skin]["pm"].get("idle")
        except Exception:
            fish_pm = None
        if fish_pm is None or fish_pm.isNull():
            fish_pm = self._pm["lie_maid" if self.skin == "maid" else "lie_sky"]
        self._pm["fish"] = fish_pm
        # 背面立绘：坐在弹弓里时背对镜头，皮筋和皮兜从背后能看到
        back_pm = self._pm.get("back_" + self.skin)
        if back_pm is None or back_pm.isNull():
            back_pm = fish_pm
        self._pm["back"] = back_pm
        if self.mode == "sling":
            self.best = int(getattr(pet, "best_sling", 0) or 0)
        else:
            self.best = int(getattr(pet, "best_bomb", 0) or 0)
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._on_frame)
        self._last_t = time.perf_counter()
        self._closing = False
        self._hover_btn = None
        self._btn_rects = {}
        self.result_info = None
        self._wave_t = 0.0
        self._shake = 0.0
        self._restart_round()
        self._timer.start()

    # ---------------- 游戏数据
    BLOCK_DIMS = {"crate": (76.0, 76.0), "rice": (82.0, 58.0),
                  "tea": (46.0, 76.0), "cake": (68.0, 54.0)}

    def _make_tower_and_monsters(self, g):
        """每局随机塔型 + 随机位置：3 只偷饭团怪分别蹲在地上/积木上/塔顶。"""
        dims = self.BLOCK_DIMS

        def blk(kind, cx, bottom):
            w, h = dims[kind]
            return {"kind": kind, "x": cx, "y": bottom - h / 2.0, "w": w, "h": h,
                    "bottom": bottom, "dynamic": False, "t": 0.0, "rot": 0.0,
                    "vx": 0.0, "vy": 0.0, "rot_v": 0.0, "alive": True, "hit": False}

        def mon(cx, bottom, w=62.0, h=66.0):
            return {"x": cx, "y": bottom - h / 2.0, "w": w, "h": h, "bottom": bottom,
                    "state": "idle", "t": 0.0, "vx": 0.0, "vy": 0.0, "rot": 0.0,
                    "rot_v": 0.0, "pts": 0, "phase": random.uniform(0.0, 6.28),
                    "home_x": cx, "home_y": bottom - h / 2.0}

        pattern = random.choice(("classic", "tea_stack", "twin_top", "triple_base"))
        blocks, mons = [], []
        if pattern == "classic":
            tx = random.uniform(1032.0, 1046.0)
            blocks = [blk("crate", tx - 38.0, g), blk("crate", tx + 38.0, g),
                      blk("crate", tx, g - 76.0), blk("cake", tx, g - 152.0),
                      blk("tea", tx + 114.0, g), blk("rice", tx + 114.0, g - 76.0)]
            mons = [mon(tx - 118.0, g), mon(tx, g - 206.0), mon(tx + 114.0, g - 134.0)]
        elif pattern == "tea_stack":
            tx = random.uniform(1012.0, 1072.0)
            blocks = [blk("crate", tx - 38.0, g), blk("tea", tx + 38.0, g),
                      blk("crate", tx - 38.0, g - 76.0),
                      blk("rice", tx + 38.0, g - 76.0), blk("cake", tx + 38.0, g - 134.0)]
            mons = [mon(tx - 120.0, g), mon(tx - 38.0, g - 152.0), mon(tx + 38.0, g - 188.0)]
        elif pattern == "twin_top":
            tx = random.uniform(1014.0, 1080.0)
            blocks = [blk("crate", tx - 38.0, g), blk("crate", tx + 38.0, g),
                      blk("rice", tx - 38.0, g - 76.0), blk("cake", tx + 38.0, g - 76.0)]
            mons = [mon(tx - 120.0, g), mon(tx - 38.0, g - 134.0), mon(tx + 38.0, g - 130.0)]
        else:  # triple_base
            tx = random.uniform(1010.0, 1044.0)
            blocks = [blk("crate", tx - 76.0, g), blk("crate", tx, g), blk("crate", tx + 76.0, g),
                      blk("rice", tx, g - 76.0), blk("cake", tx, g - 134.0)]
            mons = [mon(tx - 158.0, g), mon(tx - 76.0, g - 76.0), mon(tx, g - 188.0)]
        return pattern, blocks, mons

    def _restart_round(self):
        self.phase = "aim"
        self.bombs_left = 3
        self.score = 0
        self.shots = 0
        self.knocked_n = 0
        self.recovered = 0
        self.aiming = False
        self.aim_power = 0.0
        self.aim_dir = (1.0, -0.5)
        self.bomb = None
        self.settle_t = 0.0
        self.result_info = None
        self._explosions = []
        self._parts = []
        self._popups = []
        self._shake = 0.0
        self._fish_kick = 0.0
        self._fish_cool = 0.0
        self.ground = BOMB_GROUND
        g = self.ground
        # 肥鱼立绘尺寸：站立弹弓鱼 150；趴姿立绘横向很宽，同样高 150 时视觉上比小号桌宠大一圈，
        # 所以趴姿按 0.75 倍（112）绘制，视觉大小和小号站姿肥鱼接近
        self.lie_key = "lie_maid" if self.skin == "maid" else "lie_sky"
        self.fish_h = 150.0 if self.mode == "sling" else 112.0
        pm_lie = self._pm[self.lie_key]
        self.fish_w = self.fish_h * (pm_lie.width() / float(pm_lie.height() or 1))
        self.fish_x = 36.0
        self.fish_bottom = g + 4.0
        self.sling_x = 168.0
        self.sling_top = g - 184.0
        if self.mode == "sling":
            self.launch = (self.sling_x, g - 124.0)
            fish_pm = self._pm["fish"]
            back_pm = self._pm.get("back", fish_pm)
            self.bullet_w = self.fish_h * (back_pm.width() / float(back_pm.height() or 1)) if not back_pm.isNull() else self.fish_h
            self.bullet_h = self.fish_h
            # 被弹出去后换成「超人飞行」横躺姿势的立绘（头朝右、单臂前伸）
            fly_pm = self._pm.get("fly_" + self.skin)
            if fly_pm is None or fly_pm.isNull():
                fly_pm = fish_pm
            self.fly_h = 112.0
            self.fly_w = self.fly_h * (fly_pm.width() / float(fly_pm.height() or 1)) if not fly_pm.isNull() else self.fly_h
        else:
            self.fly_w = self.fly_h = 0.0
            hand_fx = 0.84 if self.skin == "maid" else 0.90
            self.launch = (self.fish_x + self.fish_w * hand_fx, self.fish_bottom - self.fish_h * 0.43)
            self.bullet_w = self.fish_h
            self.bullet_h = self.fish_h
        self.aim_cursor = (self.launch[0] - 80.0, self.launch[1] + 60.0)
        # 每局随机塔与小怪位置
        self.pattern, self.blocks, self.monsters = self._make_tower_and_monsters(g)
        # 场景内容（肥鱼/弹弓 + 积木塔）的水平中心，用于把整个游戏画面居中到屏幕正中
        right = 0.0
        for bl in self.blocks:
            right = max(right, bl["x"] + bl["w"] / 2.0)
        for m in self.monsters:
            right = max(right, m["x"] + m["w"] / 2.0)
        left = (self.sling_x - 56.0) if self.mode == "sling" else self.fish_x
        self.scene_center_x = (left + right) / 2.0

    def _scene_dx(self):
        """把场景内容中心平移到屏幕正中所需的横向偏移（对象坐标）。"""
        z = self._scene_scale()
        return (VW / 2.0 - 40.0) / max(0.2, z) - (self.scene_center_x - 40.0)

    # ---------------- 坐标与字体
    def _font(self, px, bold=False):
        key = (int(px), bold)
        f = self._font_cache.get(key)
        if f is None:
            f = QFont("Microsoft YaHei")
            f.setPixelSize(int(px))
            f.setBold(bold)
            self._font_cache[key] = f
        return f

    def _layout(self):
        W, H = self.width(), self.height()
        s = min((W - 48.0) / VW, (H - 48.0) / VH)
        s = max(0.4, s)
        bx = (W - VW * s) / 2.0
        by = (H - VH * s) / 2.0
        return bx, by, s

    def _scene_scale(self):
        """场景缩放：保证画面里 150 设计像素高的肥鱼 = 桌宠当前 disp_h 像素（小/中/大一致）。"""
        _, _, s = self._layout()
        target = float(getattr(self.pet, "disp_h", BASE_H) or BASE_H)
        return clamp(target / (150.0 * max(0.2, s)), 0.55, 1.25)

    def _x_limit(self):
        z = self._scene_scale()
        return 40.0 + (VW - 18.0 - 40.0) / z - self._scene_dx()

    def _to_virtual(self, pos, scene=True):
        bx, by, s = self._layout()
        vx = (pos.x() - bx) / s
        vy = (pos.y() - by) / s
        if scene:
            z = self._scene_scale()
            ax, ay = 40.0, self.ground
            vx = ax + (vx - ax) / z - self._scene_dx()
            vy = ay + (vy - ay) / z
        return vx, vy

    # ---------------- 输入
    def mousePressEvent(self, e):
        if e.button() == Qt.RightButton:
            self.close_game()
            return
        if self.phase == "result":
            vx, vy = self._to_virtual(e.pos(), scene=False)
            if e.button() == Qt.LeftButton:
                for name, rect in self._btn_rects.items():
                    if rect.contains(QPointF(vx, vy)):
                        if name == "restart":
                            self._restart_round()
                            self.update()
                        elif name == "exit":
                            self.close_game()
                        return
            return
        if e.button() == Qt.LeftButton and self.phase == "aim":
            vx, vy = self._to_virtual(e.pos())
            self.aiming = True
            self.aim_cursor = (vx, vy)
            self._update_aim()
            self.update()

    def mouseMoveEvent(self, e):
        if self.phase == "result":
            vx, vy = self._to_virtual(e.pos(), scene=False)
            self._hover_btn = None
            for name, rect in self._btn_rects.items():
                if rect.contains(QPointF(vx, vy)):
                    self._hover_btn = name
            self.update()
            return
        if self.aiming and self.phase == "aim":
            vx, vy = self._to_virtual(e.pos())
            self.aim_cursor = (vx, vy)
            self._update_aim()
            self.update()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        if self.phase == "aim" and self.aiming:
            self.aiming = False
            vx, vy = self._to_virtual(e.pos())
            self.aim_cursor = (vx, vy)
            self._update_aim()
            if self.aim_power >= 0.10 and self.bombs_left > 0:
                self._launch()
            self.update()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close_game()
        elif e.key() == Qt.Key_R and self.phase == "result":
            self._restart_round()
            self.update()
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space) and self.phase == "result":
            self._restart_round()
            self.update()
        else:
            super().keyPressEvent(e)

    def closeEvent(self, e):
        self._timer.stop()
        super().closeEvent(e)

    def close_game(self):
        if self._closing:
            return
        self._closing = True
        self._timer.stop()
        pet = self.pet
        info = dict(self.result_info) if self.result_info else None
        best_val = max(int(self.best), int(self.score))
        if info is not None:
            info["best"] = best_val
        elif best_val > 0:
            info = {"aborted": True, "mode": self.mode, "best": best_val, "score": int(self.score)}
        self.close()
        try:
            self.deleteLater()
        except Exception:
            pass
        if pet is not None:
            pet._on_bomb_closed(info)

    # ---------------- 瞄准 / 发射
    def _update_aim(self):
        lx, ly = self.launch
        cx, cy = self.aim_cursor
        dx, dy = lx - cx, ly - cy     # 像弹弓一样往后拖，反方向就是出手方向
        dist = math.hypot(dx, dy)
        self.aim_power = clamp(dist / 210.0, 0.0, 1.0)
        if dist > 1e-3:
            self.aim_dir = (dx / dist, dy / dist)
        self._aim_trail = self._simulate_trail(self.aim_power, self.aim_dir)

    def _simulate_trail(self, power, direction):
        speed = 380.0 + 420.0 * power
        vx = direction[0] * speed
        vy = direction[1] * speed
        x, y = self.launch
        pts = []
        dt = 0.016
        # 终点高度必须和实际落地判定一致：炸弹在 ground-14 爆炸，弹弓肥鱼在 ground-44 落地
        gy = self.ground - (44.0 if self.mode == "sling" else 14.0)
        xlim = self._x_limit()
        for i in range(170):
            vy += BOMB_G * dt
            x += vx * dt
            y += vy * dt
            if i % 4 == 0:
                pts.append((x, y))
            if y >= gy:
                pts.append((x, min(y, gy)))
                break
            if x > xlim or x < 8.0:
                break
        return pts

    def _launch(self):
        if self.bombs_left <= 0:
            return
        self.shots += 1
        self.bombs_left -= 1
        lx, ly = self.launch
        cx, cy = self.aim_cursor
        dx, dy = lx - cx, ly - cy
        dist = max(1e-3, math.hypot(dx, dy))
        power = clamp(dist / 210.0, 0.0, 1.0)
        speed = 380.0 + 420.0 * power
        if self.mode == "sling":
            self.bomb = {
                "x": lx, "y": ly, "vx": dx / dist * speed, "vy": dy / dist * speed,
                "rot": 0.0, "trail": [], "life": 0.0, "rest": 0.0,
            }
        else:
            self.bomb = {
                "x": lx, "y": ly, "vx": dx / dist * speed, "vy": dy / dist * speed,
                "rot": 0.0, "rot_v": 360.0, "fuse": 2.8, "trail": [],
                "life": 0.0, "hit_monster": None, "hit_block": None,
            }
        self.phase = "flight"
        self._fish_kick = 1.0

    # ---------------- 主循环
    def _on_frame(self):
        now = time.perf_counter()
        dt = clamp(now - self._last_t, 0.0, 0.05)
        self._last_t = now
        self._step(dt)
        self.update()

    def _step(self, dt):
        self._wave_t += dt
        self._fish_kick = max(0.0, self._fish_kick - dt * 2.4)
        self._shake = max(0.0, self._shake - dt * 3.2)
        # 爆炸 / 碎屑 / 飘字
        for ex in self._explosions:
            ex["age"] += dt
        self._explosions = [ex for ex in self._explosions if ex["age"] < ex["ttl"]]
        for pt in self._parts:
            pt["age"] += dt
            pt["x"] += pt["vx"] * dt
            pt["y"] += pt["vy"] * dt
            pt["vy"] += pt.get("grav", 420.0) * dt
            pt["rot"] = pt.get("rot", 0.0) + pt.get("rot_v", 0.0) * dt
        self._parts = [pt for pt in self._parts if pt["age"] < pt["ttl"] and pt["y"] < VH + 40]
        for pp in self._popups:
            pp["age"] += dt
            pp["y"] -= 38.0 * dt
        self._popups = [pp for pp in self._popups if pp["age"] < pp["ttl"]]

        if self.phase == "flight" and self.bomb is not None:
            if self.mode == "sling":
                self._step_fish(dt)
            else:
                self._step_bomb(dt)
        elif self.phase == "settle":
            self.settle_t += dt
            self._step_world(dt)
            if self.settle_t >= 1.05:
                self._after_settle()
        elif self.phase in ("aim", "result"):
            self._step_world(dt)

    def _step_bomb(self, dt):
        b = self.bomb
        b["life"] += dt
        b["fuse"] -= dt
        prev = (b["x"], b["y"])
        b["vy"] += BOMB_G * dt
        b["x"] += b["vx"] * dt
        b["y"] += b["vy"] * dt
        b["rot"] += b["rot_v"] * dt
        b["trail"].append((b["x"], b["y"]))
        if len(b["trail"]) > 18:
            b["trail"].pop(0)
        r = 20.0
        # 直接撞怪
        for m in self.monsters:
            if m["state"] != "idle":
                continue
            if math.hypot(b["x"] - m["x"], b["y"] - m["y"]) < r + m["w"] * 0.36:
                b["hit_monster"] = m
                self._explode(b["x"], b["y"], direct=m)
                return
        # 撞积木
        for bl in self.blocks:
            if not bl["alive"]:
                continue
            dx = b["x"] - bl["x"]
            dy = b["y"] - bl["y"]
            nx = clamp(dx, -bl["w"] / 2.0, bl["w"] / 2.0)
            ny = clamp(dy, -bl["h"] / 2.0, bl["h"] / 2.0)
            if math.hypot(b["x"] - (bl["x"] + nx), b["y"] - (bl["y"] + ny)) < r:
                b["hit_block"] = bl
                self._explode(b["x"], b["y"])
                return
        # 落地 / 出界 / 引信到时
        if b["y"] >= self.ground - 14.0:
            self._explode(b["x"], self.ground - 12.0)
            return
        if b["x"] > self._x_limit() + 20 or b["x"] < -40 or b["y"] > VH + 40 or b["life"] > 6.0:
            self._explode(clamp(b["x"], 30.0, self._x_limit()), min(b["y"], self.ground - 12.0))
            return
        if b["fuse"] <= 0.0:
            self._explode(b["x"], b["y"])
            return

    def _step_fish(self, dt):
        """愤怒的小鸟模式：肥鱼子弹的抛物线飞行、撞怪、撞积木、落地弹跳。"""
        self._step_world(dt)
        b = self.bomb
        b["life"] += dt
        b["vy"] += BOMB_G * dt
        b["x"] += b["vx"] * dt
        b["y"] += b["vy"] * dt
        b["rot"] = math.atan2(b["vy"], max(40.0, abs(b["vx"]))) * 0.82
        b["trail"].append((b["x"], b["y"]))
        if len(b["trail"]) > 16:
            b["trail"].pop(0)
        r = 34.0
        # 撞到偷饭团怪：直接弹飞（同一只只算一次），肥鱼稍微减速继续飞
        for m in self.monsters:
            if m["state"] != "idle":
                continue
            if math.hypot(b["x"] - m["x"], b["y"] - m["y"]) < r + m["w"] * 0.38:
                self._knock_monster(m, 1.0 if b["vx"] >= 0 else -1.0, via="direct")
                b["vx"] *= 0.62
                b["vy"] = b["vy"] * 0.35 - 120.0
                self._shake = max(self._shake, 0.55)
        # 撞积木：把冲击力传给积木，积木翻飞后也能砸倒小怪
        for bl in self.blocks:
            if not bl["alive"]:
                continue
            dx = b["x"] - bl["x"]
            dy = b["y"] - bl["y"]
            hw, hh = bl["w"] / 2.0, bl["h"] / 2.0
            nx = clamp(dx, -hw, hw)
            ny = clamp(dy, -hh, hh)
            if math.hypot(b["x"] - (bl["x"] + nx), b["y"] - (bl["y"] + ny)) < r * 0.78:
                if not bl.get("hit"):
                    bl["hit"] = True
                    bl["dynamic"] = True
                    bl["t"] = 0.0
                    bl["vx"] = b["vx"] * 0.82 + 40.0
                    bl["vy"] = b["vy"] * 0.50 - 110.0
                    bl["rot_v"] = random.uniform(-260.0, 260.0)
                    self.score += 1
                    self._popups.append({"x": bl["x"], "y": bl["y"] - 30.0, "age": 0.0, "ttl": 0.75,
                                         "text": "+1", "color": (72, 132, 220)})
                    for _ in range(6):
                        self._parts.append({
                            "x": bl["x"], "y": bl["y"], "vx": random.uniform(-150, 150),
                            "vy": random.uniform(-200, -40), "age": 0.0, "ttl": random.uniform(0.4, 0.8),
                            "kind": "crumb", "color": (214, 166, 102) if bl["kind"] == "crate" else (255, 255, 255),
                            "size": random.uniform(4.0, 7.0), "grav": 520.0,
                        })
                # 把肥鱼推到积木外面并反弹
                if abs(dx) / max(1.0, hw) > abs(dy) / max(1.0, hh):
                    b["x"] = bl["x"] + (1.0 if dx >= 0 else -1.0) * (hw + r * 0.8)
                    b["vx"] = -b["vx"] * 0.30
                else:
                    b["y"] = bl["y"] + (1.0 if dy >= 0 else -1.0) * (hh + r * 0.8)
                    b["vy"] = -abs(b["vy"]) * 0.28 - 20.0
                self._shake = max(self._shake, 0.45)
        # 落地弹跳 / 停住
        floor = self.ground - 46.0
        if b["y"] >= floor:
            b["y"] = floor
            if abs(b["vy"]) > 120.0:
                b["vy"] = -abs(b["vy"]) * 0.34
                b["vx"] *= 0.74
                b["rest"] = 0.0
            else:
                b["vy"] = 0.0
                b["vx"] *= 0.86
                b["rest"] += dt
        # 出界 / 停住 / 超时 → 进入结算等待
        if (b["x"] > self._x_limit() + 30 or b["x"] < -50 or b["y"] > VH + 60
                or b["life"] > 7.5 or (b["rest"] > 0.35 and math.hypot(b["vx"], b["vy"]) < 70.0)):
            self.bomb = None
            self.phase = "settle"
            self.settle_t = 0.0

    def _step_world(self, dt):
        # 怪物被打飞的动画
        for m in self.monsters:
            if m["state"] == "knocked":
                m["t"] += dt
                m["vy"] += BOMB_G * 0.72 * dt
                m["x"] += m["vx"] * dt
                m["y"] += m["vy"] * dt
                m["rot"] += m["rot_v"] * dt
                if m["t"] > 0.85:
                    m["state"] = "gone"
        # 飞出的积木：下落滚动 + 砸中怪物
        for bl in self.blocks:
            if bl["dynamic"] and bl["alive"]:
                bl["t"] += dt
                bl["vy"] += BOMB_G * 0.9 * dt
                bl["x"] += bl["vx"] * dt
                bl["y"] += bl["vy"] * dt
                bl["rot"] += bl["rot_v"] * dt
                if bl["y"] + bl["h"] / 2.0 > self.ground:
                    bl["y"] = self.ground - bl["h"] / 2.0
                    bl["vy"] = -abs(bl["vy"]) * 0.32
                    bl["vx"] *= 0.62
                    bl["rot_v"] *= 0.55
                    if abs(bl["vy"]) < 40:
                        bl["vy"] = 0.0
                speed = math.hypot(bl["vx"], bl["vy"])
                if speed > 95.0:
                    for m in self.monsters:
                        if m["state"] == "idle" and math.hypot(bl["x"] - m["x"], bl["y"] - m["y"]) < (max(bl["w"], bl["h"]) * 0.36 + m["w"] * 0.36):
                            self._knock_monster(m, 1.0 if bl["vx"] >= 0 else -1.0, via="block")
                if bl["t"] > 1.6:
                    bl["alive"] = False

    def _explode(self, ex, ey, direct=None):
        self.bomb = None
        self.phase = "settle"
        self.settle_t = 0.0
        self._shake = 1.0
        self._explosions.append({"x": ex, "y": ey, "age": 0.0, "ttl": 0.42, "r": 116.0})
        # 火花 / 烟雾 / 碎屑
        for _ in range(18):
            ang = random.uniform(0.0, 6.283)
            sp = random.uniform(80.0, 330.0)
            self._parts.append({
                "x": ex, "y": ey, "vx": math.cos(ang) * sp, "vy": math.sin(ang) * sp - 60.0,
                "age": 0.0, "ttl": random.uniform(0.35, 0.7), "kind": random.choice(("spark", "spark", "star")),
                "color": random.choice([(255, 206, 84), (255, 160, 70), (255, 240, 180), (120, 180, 255)]),
                "size": random.uniform(3.0, 7.0), "text": random.choice(["✦", "★", "✧"]), "grav": 260.0,
            })
        for _ in range(8):
            self._parts.append({
                "x": ex + random.uniform(-18, 18), "y": ey + random.uniform(-14, 14),
                "vx": random.uniform(-28, 28), "vy": random.uniform(-90, -30),
                "age": 0.0, "ttl": random.uniform(0.5, 0.9), "kind": "smoke",
                "color": (210, 225, 245), "size": random.uniform(12.0, 24.0), "grav": -30.0,
            })
        # 半径内的怪物与积木
        R = 112.0
        if direct is not None and direct["state"] == "idle":
            self._knock_monster(direct, 1.0 if direct["x"] >= ex else -1.0, via="direct")
        for m in self.monsters:
            if m["state"] != "idle":
                continue
            d = math.hypot(m["x"] - ex, m["y"] - ey)
            if d < R:
                self._knock_monster(m, 1.0 if m["x"] >= ex else -1.0, via="blast")
        for bl in self.blocks:
            if not bl["alive"] or bl.get("hit"):
                continue
            d = math.hypot(bl["x"] - ex, bl["y"] - ey)
            if d < R * 1.05:
                bl["hit"] = True
                bl["dynamic"] = True
                bl["t"] = 0.0
                ang = math.atan2(bl["y"] - ey, bl["x"] - ex)
                sp = random.uniform(240.0, 430.0)
                bl["vx"] = math.cos(ang) * sp + 90.0
                bl["vy"] = -abs(random.uniform(220.0, 390.0))
                bl["rot_v"] = random.uniform(-420.0, 420.0)
                self.score += 1
                self._popups.append({"x": bl["x"], "y": bl["y"] - 30.0, "age": 0.0, "ttl": 0.75,
                                     "text": "+1", "color": (72, 132, 220)})
                for _ in range(6):
                    self._parts.append({
                        "x": bl["x"], "y": bl["y"], "vx": random.uniform(-160, 160),
                        "vy": random.uniform(-220, -40), "age": 0.0, "ttl": random.uniform(0.4, 0.8),
                        "kind": "crumb", "color": (214, 166, 102) if bl["kind"] == "crate" else (255, 255, 255),
                        "size": random.uniform(4.0, 7.0), "grav": 520.0,
                    })

    def _knock_monster(self, m, dirx, via="blast"):
        if m["state"] != "idle":
            return
        m["state"] = "knocked"
        m["t"] = 0.0
        m["vx"] = (1.0 if dirx >= 0 else -1.0) * random.uniform(170.0, 300.0)
        m["vy"] = -random.uniform(250.0, 380.0)
        m["rot_v"] = random.uniform(-380.0, 380.0)
        pts = 3 if via == "direct" else 2
        m["pts"] = pts
        self.score += pts
        self.knocked_n += 1
        self.recovered += 2
        self._popups.append({"x": m["x"], "y": m["y"] - 36.0, "age": 0.0, "ttl": 0.9,
                             "text": f"+{pts}", "color": (255, 160, 40) if pts == 3 else (72, 132, 220)})
        for _ in range(5):
            self._parts.append({
                "x": m["x"] + random.uniform(-14, 14), "y": m["y"] - random.uniform(8, 26),
                "vx": random.uniform(-70, 70), "vy": random.uniform(-130, -40),
                "age": 0.0, "ttl": random.uniform(0.5, 0.85), "kind": "star",
                "color": random.choice([(255, 206, 84), (255, 150, 80), (120, 180, 255)]),
                "size": random.uniform(8.0, 13.0), "text": random.choice(["✦", "★", "✧"]), "grav": 80.0,
            })

    def _after_settle(self):
        # 结算本发
        alive = [m for m in self.monsters if m["state"] in ("idle", "knocked") and m["state"] != "gone"]
        knocked_still = [m for m in self.monsters if m["state"] == "knocked"]
        remaining = [m for m in self.monsters if m["state"] == "idle"]
        if not remaining:
            # 通关：剩余没用的炸弹每颗 +2
            bonus = self.bombs_left * 2
            if bonus:
                self.score += bonus
            stars = 3 if self.score >= 16 else (2 if self.score >= 11 else 1)
            self.phase = "result"
            self.result_info = {"win": True, "score": self.score, "stars": stars, "bonus": bonus,
                                "knocked": self.knocked_n, "recovered": self.recovered, "mode": self.mode}
            if self.score > self.best:
                self.best = self.score
            self._toast_result_lines()
            return
        if self.bombs_left <= 0:
            self.phase = "result"
            self.result_info = {"win": False, "score": self.score, "stars": 0, "bonus": 0,
                                "knocked": self.knocked_n, "recovered": self.recovered, "mode": self.mode}
            if self.score > self.best:
                self.best = self.score
            self._toast_result_lines()
            return
        self.phase = "aim"
        self.aiming = False

    def _toast_result_lines(self):
        pet = self.pet
        if pet is None or self.result_info is None:
            return
        try:
            rose = getattr(pet, "say", None)
            if callable(rose):
                if self.result_info["win"]:
                    if self.mode == "sling":
                        lines = ["偷饭团怪都被弹飞啦！哦鲸鲸～", "弹弓大成功！", "哼，看你们还偷不偷白米饭！"]
                    else:
                        lines = ["偷饭团怪都被炸飞啦！哦鲸鲸～", " token 炸弹大成功！", "哼，看你们还偷不偷白米饭！"]
                    rose(random.choice(lines), 2.2)
                else:
                    rose("糟糕，白米饭被偷光了…再来一局！", 2.4)
        except Exception:
            pass

    # ---------------- 绘制
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
        W, H = self.width(), self.height()
        # 无背景：整块画布保持透明，直接露出桌面，只绘制肥鱼、积木、小怪、炸弹和界面
        bx, by, s = self._layout()
        # 小震动
        shx = shy = 0.0
        if self._shake > 0.01:
            amp = 7.0 * self._shake
            shx = math.sin(self.time_seed() * 53.0) * amp
            shy = math.cos(self.time_seed() * 47.0) * amp
        p.save()
        p.translate(bx + shx * s, by + shy * s)
        p.scale(s, s)
        # 场景整体按桌宠当前大小缩放（以左下角地面为锚点），HUD/结算卡保持正常字号
        z = self._scene_scale()
        ax, ay = 40.0, self.ground
        sdx = self._scene_dx()
        p.save()
        p.translate(ax, ay)
        p.scale(z, z)
        p.translate(sdx - ax, -ay)
        self._draw_bg(p)
        self._draw_scene(p)
        p.restore()
        if self.phase == "result":
            self._draw_result(p)
        else:
            self._draw_hud(p)
        p.restore()
        p.end()

    def time_seed(self):
        return self._wave_t

    def _draw_bg(self, p):
        # 不画天空/海面/木栈道等背景，只保留贴地的柔和阴影，桌面完全透出
        p.setPen(Qt.NoPen)
        if self.mode == "sling":
            p.setBrush(_rgba(20, 34, 58, 46))
            p.drawEllipse(QPointF(self.sling_x, self.ground + 2.0), 56.0, 9.0)
        else:
            # 趴姿肥鱼身下阴影
            p.setBrush(_rgba(20, 34, 58, 46))
            p.drawEllipse(QPointF(self.fish_x + self.fish_w * 0.52, self.ground + 2.0),
                          self.fish_w * 0.42, 10.0)
        # 积木与小怪贴地阴影（飞出去的积木不画）
        for bl in self.blocks:
            if not bl["alive"] or bl["dynamic"]:
                continue
            p.setBrush(_rgba(20, 34, 58, 44))
            p.drawEllipse(QPointF(bl["x"], self.ground + 3.0), bl["w"] * 0.44, 7.0)
        for m in self.monsters:
            if m["state"] != "idle":
                continue
            p.setBrush(_rgba(20, 34, 58, 40))
            p.drawEllipse(QPointF(m["x"], m["bottom"] + 2.0), m["w"] * 0.40, 6.0)

    def _sling_pouch(self):
        """弹弓皮兜当前位置：瞄准时跟着向后拉的鼠标走（最多拉 105），否则回弹到出手点。"""
        lx, ly = self.launch
        if self.phase == "aim" and self.aiming:
            vx, vy = self.aim_cursor[0] - lx, self.aim_cursor[1] - ly
            d = math.hypot(vx, vy)
            if d > 1e-3:
                k = min(d, 105.0) / d
                return lx + vx * k, ly + vy * k
        return lx, ly

    def _sling_tips(self):
        # 四分之三侧背视角（参考愤怒的小鸟）：左叉离镜头近、略低略粗，右叉离镜头远、略高略细
        sx, top = self.sling_x, self.sling_top
        return (sx - 46.0, top + 4.0), (sx + 50.0, top - 4.0)

    def _draw_slingshot_frame(self, p):
        """木弹弓本体（主干 + 有前后透视的两根叉臂 + 叉尖木纹），画在肥鱼后面。"""
        sx, g = self.sling_x, self.ground
        trunk = QPainterPath()
        trunk.moveTo(sx - 15, g)
        trunk.lineTo(sx - 9, g - 92)
        trunk.quadTo(sx, g - 104, sx + 9, g - 92)
        trunk.lineTo(sx + 15, g)
        trunk.closeSubpath()
        p.setPen(QPen(_rgba(92, 58, 29, 235), 2.6))
        p.setBrush(_rgba(164, 110, 64, 255))
        p.drawPath(trunk)
        # 树干底部的立体弧面
        p.setPen(QPen(_rgba(92, 58, 29, 210), 2.0))
        p.setBrush(_rgba(140, 92, 52, 255))
        p.drawEllipse(QPointF(sx, g - 2.0), 17.0, 6.0)
        # 树皮高光
        p.setPen(QPen(_rgba(212, 160, 106, 190), 3.0, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(sx - 4, g - 12), QPointF(sx - 2, g - 88))
        tip_l, tip_r = self._sling_tips()
        # 远叉（右）先画，近叉（左）后画，形成前后层次
        for idx, tip in ((1, tip_r), (0, tip_l)):
            near = idx == 0
            outer_w, inner_w = (19.0, 13.5) if near else (16.0, 11.0)
            pen = QPen(_rgba(92, 58, 29, 235), outer_w, Qt.SolidLine, Qt.RoundCap)
            p.setPen(pen)
            p.drawLine(QPointF(sx, g - 96), QPointF(tip[0], tip[1]))
            pen2 = QPen(_rgba(170, 116, 69, 255) if near else _rgba(154, 102, 60, 255),
                        inner_w, Qt.SolidLine, Qt.RoundCap)
            p.setPen(pen2)
            p.drawLine(QPointF(sx, g - 96), QPointF(tip[0], tip[1]))
            hi = QPen(_rgba(214, 164, 110, 170), 3.2, Qt.SolidLine, Qt.RoundCap)
            p.setPen(hi)
            p.drawLine(QPointF(sx + (tip[0] - sx) * 0.28 - 2, g - 101 + (tip[1] - (g - 96)) * 0.28),
                       QPointF(sx + (tip[0] - sx) * 0.86 - 2, g - 96 + (tip[1] - (g - 96)) * 0.86))
        # 叉尖木纹（画在皮筋下面）
        for tip, r in ((tip_r, 7.2), (tip_l, 8.2)):
            p.setPen(QPen(_rgba(92, 58, 29, 220), 2.0))
            p.setBrush(_rgba(196, 140, 86, 255))
            p.drawEllipse(QPointF(tip[0], tip[1]), r, r)

    def _sling_pouch_cy(self):
        # 皮兜高度（跟随待机时的轻微上下浮动）
        px, py = self._sling_pouch()
        bob = 0.0 if (self.phase != "aim" or self.aiming) else math.sin(self._wave_t * 2.6) * 2.5
        return py + bob + 8.0

    def _draw_sling_band(self, p, a, b, width=6.2, hl=2.3):
        p.setPen(QPen(_rgba(104, 44, 38, 250), width, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(a[0], a[1]), QPointF(b[0], b[1]))
        p.setPen(QPen(_rgba(178, 84, 66, 240), hl, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(a[0], a[1]), QPointF(b[0], b[1]))

    def _draw_slingshot_behind(self, p):
        """皮兜 + 两条皮筋：全部画在肥鱼后面（和愤怒的小鸟一样，小鸟挡在皮兜和皮筋前面）。

        待发时皮筋被肥鱼身体挡住大半；向后拉时肥鱼离开叉口，两条皮筋从叉尖拉出来在身后绷紧可见。
        """
        tip_l, tip_r = self._sling_tips()
        px, py = self._sling_pouch()
        pouch_cy = self._sling_pouch_cy()
        # 皮兜：挂在肥鱼背后，被身体挡住，只从边缘露出一点
        p.setPen(QPen(_rgba(70, 40, 22, 245), 2.0))
        p.setBrush(_rgba(122, 76, 42, 255))
        p.drawRoundedRect(QRectF(px - 17.0, pouch_cy - 10.0, 34.0, 20.0), 7, 7)
        # 两条皮筋从叉尖拉到皮兜左右两端
        self._draw_sling_band(p, tip_l, (px - 15.0, pouch_cy))
        self._draw_sling_band(p, tip_r, (px + 15.0, pouch_cy))
        # 叉尖的小绑结
        for tip in (tip_l, tip_r):
            p.setPen(QPen(_rgba(70, 40, 22, 230), 1.6))
            p.setBrush(_rgba(130, 70, 52, 255))
            p.drawEllipse(QPointF(tip[0], tip[1] + 3.0), 5.2, 4.6)

    def _draw_sling_fish(self, p):
        """弹弓里待发的肥鱼：背面视角，背对镜头，坐在皮兜里（和桌宠一样大）。"""
        if self.phase != "aim" or self.bombs_left <= 0 or self.bomb is not None:
            return
        pm = self._pm.get("back")
        if pm is None or pm.isNull():
            pm = self._pm["fish"]
        if pm.isNull():
            return
        px, py = self._sling_pouch()
        pull = self.aim_power if self.aiming else 0.0
        bob = 0.0 if self.aiming else math.sin(self._wave_t * 2.6) * 2.5
        p.save()
        p.translate(px, py + bob)
        p.rotate(-9.0 * pull)
        p.drawPixmap(QRectF(-self.bullet_w / 2.0, -self.bullet_h / 2.0, self.bullet_w, self.bullet_h),
                     pm, QRectF(pm.rect()))
        p.restore()

    def _draw_scene(self, p):
        lx, ly = self.launch
        if self.mode == "sling":
            self._draw_slingshot_frame(p)
            self._draw_slingshot_behind(p)
            self._draw_sling_fish(p)
        else:
            # 肥鱼（趴姿）
            pull = self.aim_power if (self.phase == "aim" and self.aiming) else 0.0
            dx = -16.0 * pull
            rot = -4.0 * pull
            if self._fish_kick > 0.01:
                dx += 10.0 * self._fish_kick
                rot += 6.0 * self._fish_kick
            pm = self._pm[self.lie_key]
            if not pm.isNull():
                p.save()
                p.translate(self.fish_x + self.fish_w / 2.0 + dx, self.fish_bottom - self.fish_h / 2.0)
                p.rotate(rot)
                p.translate(-(self.fish_x + self.fish_w / 2.0), -(self.fish_bottom - self.fish_h / 2.0))
                p.drawPixmap(QRectF(self.fish_x, self.fish_bottom - self.fish_h, self.fish_w, self.fish_h), pm, QRectF(pm.rect()))
                p.restore()
            # 手中待发的 token 炸弹
            if self.phase == "aim" and self.bombs_left > 0 and self.bomb is None:
                bomb_pm = self._pm["bomb"]
                bob = math.sin(self._wave_t * 3.2) * 3.0
                if not bomb_pm.isNull():
                    bw = 46.0
                    bh = bw * bomb_pm.height() / float(bomb_pm.width() or 1)
                    by_ = ly - bh * 0.5 + 10.0 + bob
                    p.drawPixmap(QRectF(lx - bw * 0.25, by_, bw, bh), bomb_pm, QRectF(bomb_pm.rect()))
        # 积木
        for bl in self.blocks:
            if not bl["alive"]:
                continue
            pm = self._pm.get(bl["kind"])
            if pm is None or pm.isNull():
                continue
            p.save()
            alpha = 1.0
            if bl["dynamic"] and bl["t"] > 1.0:
                alpha = clamp(1.0 - (bl["t"] - 1.0) / 0.6, 0.0, 1.0)
            p.setOpacity(alpha)
            p.translate(bl["x"], bl["y"])
            p.rotate(math.degrees(bl["rot"]))
            p.drawPixmap(QRectF(-bl["w"] / 2.0, -bl["h"] / 2.0, bl["w"], bl["h"]), pm, QRectF(pm.rect()))
            p.restore()
        # 饭团小怪
        thief_pm = self._pm["thief"]
        for m in self.monsters:
            if m["state"] == "gone":
                continue
            bob = 0.0
            if m["state"] == "idle":
                bob = math.sin(self._wave_t * 2.2 + m["phase"]) * 2.5
            alpha = 1.0
            if m["state"] == "knocked" and m["t"] > 0.5:
                alpha = clamp(1.0 - (m["t"] - 0.5) / 0.35, 0.0, 1.0)
            p.save()
            p.setOpacity(alpha)
            p.translate(m["x"], m["y"] + bob)
            p.rotate(math.degrees(m["rot"]))
            if not thief_pm.isNull():
                p.drawPixmap(QRectF(-m["w"] / 2.0, -m["h"] / 2.0, m["w"], m["h"]), thief_pm, QRectF(thief_pm.rect()))
            p.restore()
            if m["state"] == "knocked" and m["t"] < 0.65:
                # 头顶转圈小星星
                for k in range(3):
                    a = self._wave_t * 9.0 + k * 2.094
                    sx = m["x"] + math.cos(a) * 26.0
                    sy = m["y"] - m["h"] * 0.55 + math.sin(a) * 7.0
                    p.setFont(self._font(13, True))
                    p.setPen(_rgba(255, 190, 60, 255 * alpha))
                    p.drawText(QRectF(sx - 12, sy - 12, 24, 24), Qt.AlignCenter, "★")
        # 飞行中的 token 炸弹 / 弹弓弹出去的肥鱼
        b = self.bomb
        if b is not None:
            if self.mode == "sling":
                # 星星尾迹
                for i, (tx, ty) in enumerate(b["trail"]):
                    k = (i + 1) / float(len(b["trail"]) + 1)
                    p.setPen(Qt.NoPen)
                    p.setBrush(_rgba(255, 232, 150, 150 * k))
                    p.drawEllipse(QPointF(tx, ty), 2.5 + 5.0 * k, 2.5 + 5.0 * k)
                fish_pm = self._pm.get("fly_" + self.skin)
                if fish_pm is None or fish_pm.isNull():
                    fish_pm = self._pm["fish"]
                if not fish_pm.isNull():
                    p.save()
                    p.translate(b["x"], b["y"])
                    p.rotate(math.degrees(b["rot"]))
                    fw = self.fly_w or self.bullet_w
                    fh = self.fly_h or self.bullet_h
                    p.drawPixmap(QRectF(-fw / 2.0, -fh / 2.0, fw, fh),
                                 fish_pm, QRectF(fish_pm.rect()))
                    p.restore()
            else:
                # 尾迹
                for i, (tx, ty) in enumerate(b["trail"]):
                    k = (i + 1) / float(len(b["trail"]) + 1)
                    p.setPen(Qt.NoPen)
                    p.setBrush(_rgba(255, 214, 120, 140 * k))
                    p.drawEllipse(QPointF(tx, ty), 2.0 + 4.5 * k, 2.0 + 4.5 * k)
                bomb_pm = self._pm["bomb"]
                if not bomb_pm.isNull():
                    p.save()
                    p.translate(b["x"], b["y"])
                    p.rotate(math.degrees(b["rot"]))
                    bw = 46.0
                    bh = bw * bomb_pm.height() / float(bomb_pm.width() or 1)
                    p.drawPixmap(QRectF(-bw / 2.0, -bh / 2.0, bw, bh), bomb_pm, QRectF(bomb_pm.rect()))
                    p.restore()
        # 瞄准虚线抛物线
        if self.phase == "aim" and self.aiming:
            self._draw_trajectory(p)
            cx, cy = self.aim_cursor
            if self.mode != "sling":
                # 拖拽线（往回拉的感觉）
                pen = QPen(_rgba(255, 255, 255, 190))
                pen.setWidthF(2.2)
                pen.setStyle(Qt.DashLine)
                pen.setCapStyle(Qt.RoundCap)
                p.setPen(pen)
                p.drawLine(QPointF(lx, ly), QPointF(cx, cy))
            # 力度条
            bx0, by0 = clamp(cx - 54, 20, VW - 130), clamp(cy + 26, 30, VH - 34)
            p.setPen(Qt.NoPen)
            p.setBrush(_rgba(24, 48, 82, 150))
            p.drawRoundedRect(QRectF(bx0, by0, 108, 10), 5, 5)
            p.setBrush(_rgba(255, 176, 66, 255))
            p.drawRoundedRect(QRectF(bx0 + 1, by0 + 1, max(6.0, 106 * self.aim_power), 8), 4, 4)
            p.setFont(self._font(12, True))
            p.setPen(_rgba(255, 255, 255, 235))
            p.drawText(QRectF(bx0, by0 - 22, 108, 20), Qt.AlignCenter, f"力度 {int(self.aim_power * 100)}%")
        # 爆炸光圈 / 粒子 / 飘字
        for ex in self._explosions:
            k = ex["age"] / ex["ttl"]
            r = ex["r"] * (0.35 + 0.65 * k)
            grad = QRadialGradient(ex["x"], ex["y"], r)
            grad.setColorAt(0.0, _rgba(255, 255, 255, 220 * (1.0 - k)))
            grad.setColorAt(0.35, _rgba(255, 224, 120, 190 * (1.0 - k)))
            grad.setColorAt(0.75, _rgba(255, 150, 70, 90 * (1.0 - k)))
            grad.setColorAt(1.0, _rgba(255, 120, 60, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(grad))
            p.drawEllipse(QPointF(ex["x"], ex["y"]), r, r)
            ring_pen = QPen(_rgba(255, 240, 190, 220 * (1.0 - k)))
            ring_pen.setWidthF(3.2)
            p.setPen(ring_pen)
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(ex["x"], ex["y"]), r * 0.86, r * 0.86)
        for pt in self._parts:
            k = clamp(1.0 - pt["age"] / pt["ttl"], 0.0, 1.0)
            kind = pt.get("kind")
            if kind == "spark":
                p.setPen(Qt.NoPen)
                p.setBrush(_rgba(*pt["color"], 255 * k))
                p.drawEllipse(QPointF(pt["x"], pt["y"]), pt["size"] * k + 0.8, pt["size"] * k + 0.8)
            elif kind == "smoke":
                p.setPen(Qt.NoPen)
                p.setBrush(_rgba(*pt["color"], 110 * k))
                p.drawEllipse(QPointF(pt["x"], pt["y"]), pt["size"] * (1.6 - k * 0.6), pt["size"] * (1.6 - k * 0.6))
            elif kind == "crumb":
                p.setPen(Qt.NoPen)
                p.setBrush(_rgba(*pt["color"], 255 * k))
                p.drawRect(QRectF(pt["x"] - pt["size"] / 2, pt["y"] - pt["size"] / 2, pt["size"], pt["size"]))
            else:
                p.setFont(self._font(pt.get("size", 11), True))
                p.setPen(_rgba(*pt["color"], 255 * k))
                p.drawText(QRectF(pt["x"] - 16, pt["y"] - 16, 32, 32), Qt.AlignCenter, pt.get("text", "✦"))
        for pp in self._popups:
            k = clamp(1.0 - pp["age"] / pp["ttl"], 0.0, 1.0)
            p.setFont(self._font(19, True))
            p.setPen(_rgba(*pp["color"], 255 * min(1.0, k * 1.6)))
            p.drawText(QRectF(pp["x"] - 60, pp["y"] - 16, 120, 32), Qt.AlignCenter, pp["text"])

    def _draw_trajectory(self, p):
        pts = getattr(self, "_aim_trail", [])
        if len(pts) < 2:
            return
        # 一条白底深蓝虚线抛物线（无论在浅色还是深色桌面上都清楚）
        path = QPainterPath()
        path.moveTo(pts[0][0], pts[0][1])
        for x, y in pts[1:]:
            path.lineTo(x, y)
        outline = QPen(_rgba(255, 255, 255, 235))
        outline.setWidthF(6.0)
        outline.setStyle(Qt.DashLine)
        outline.setCapStyle(Qt.RoundCap)
        p.setPen(outline)
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        line = QPen(_rgba(24, 96, 214, 255))
        line.setWidthF(3.0)
        line.setStyle(Qt.DashLine)
        line.setCapStyle(Qt.RoundCap)
        p.setPen(line)
        p.drawPath(path)
        # 沿途小圆点 + 落点标记
        for i, (x, y) in enumerate(pts):
            if i % 2 == 0:
                p.setPen(QPen(_rgba(24, 96, 214, 220), 1.0))
                p.setBrush(_rgba(255, 255, 255, 245))
                p.drawEllipse(QPointF(x, y), 2.6, 2.6)
        ex, ey = pts[-1]
        p.setPen(QPen(_rgba(24, 96, 214, 240), 2.2))
        p.setBrush(_rgba(255, 178, 64, 235))
        p.drawEllipse(QPointF(ex, ey), 6.5, 6.5)
        p.setFont(self._font(12, True))
        for ox, oy, col in ((1.2, 0, (255, 255, 255, 235)), (-1.2, 0, (255, 255, 255, 235)),
                            (0, 1.2, (255, 255, 255, 235)), (0, -1.2, (255, 255, 255, 235)),
                            (0, 0, (22, 60, 122, 255))):
            p.setPen(_rgba(*col))
            p.drawText(QRectF(ex - 44 + ox, ey - 34 + oy, 88, 20), Qt.AlignCenter, "落点")

    def _draw_hud(self, p):
        # 顶部半透明条
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(16, 36, 66, 72))
        p.drawRoundedRect(QRectF(18, 12, VW - 36, 60), 16, 16)
        p.setFont(self._font(17, True))
        p.setPen(_rgba(255, 255, 255, 245))
        if self.mode == "sling":
            title = "愤怒的小鸟 · 弹弓弹肥鱼"
            ammo_txt = f"肥鱼 × {self.bombs_left}"
            icon_pm = self._pm["fish"]
        else:
            title = "弹弹堂 · 炸飞偷饭团怪"
            ammo_txt = f"token 炸弹 × {self.bombs_left}"
            icon_pm = self._pm["bomb"]
        p.drawText(QRectF(190, 12, VW - 380, 60), Qt.AlignCenter, title)
        # 剩余弹药
        p.setFont(self._font(15, True))
        p.drawText(QRectF(34, 16, 140, 28), Qt.AlignLeft | Qt.AlignVCenter, ammo_txt)
        for i in range(self.bombs_left):
            if not icon_pm.isNull():
                if self.mode == "sling":
                    asp = icon_pm.width() / float(icon_pm.height() or 1)
                    ih = 30.0
                    iw = ih * asp
                    if iw > 34.0:
                        iw, ih = 34.0, 34.0 / max(0.3, asp)
                    p.drawPixmap(QRectF(38 + i * 36, 41 + (30 - ih) / 2.0, iw, ih),
                                 icon_pm, QRectF(icon_pm.rect()))
                else:
                    p.drawPixmap(QRectF(38 + i * 28, 42, 24, 23), icon_pm, QRectF(icon_pm.rect()))
        # 得分 & 最高分
        p.setFont(self._font(15, True))
        p.drawText(QRectF(VW - 262, 16, 240, 32), Qt.AlignRight | Qt.AlignVCenter,
                   f"得分 {self.score}    最高 {self.best}")
        # 底部操作提示
        if self.mode == "sling":
            hint = "按住鼠标向后拖拽拉弹弓 → 松手把肥鱼弹出去   |   右键 / Esc 退出"
        else:
            hint = "按住鼠标向后拖拽瞄准 → 松手扔出 token 炸弹   |   右键 / Esc 退出"
        f = self._font(13, True)
        fm = QFontMetrics(f)
        tw = fm.horizontalAdvance(hint) + 34
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(16, 36, 66, 122))
        p.drawRoundedRect(QRectF(VW / 2 - tw / 2, VH - 34, tw, 26), 12, 12)
        p.setFont(f)
        p.setPen(_rgba(255, 255, 255, 235))
        p.drawText(QRectF(VW / 2 - tw / 2, VH - 34, tw, 26), Qt.AlignCenter, hint)
        if self.phase == "aim" and self.bombs_left <= 0:
            pass

    def _draw_result(self, p):
        info = self.result_info or {"win": False, "score": self.score, "stars": 0, "bonus": 0,
                                    "knocked": self.knocked_n, "recovered": self.recovered}
        cw, ch = 480.0, 318.0
        cx, cy = (VW - cw) / 2.0, (VH - ch) / 2.0
        card = QPainterPath()
        card.addRoundedRect(QRectF(cx, cy, cw, ch), 24, 24)
        p.setBrush(_rgba(250, 253, 255, 248))
        p.drawPath(card)
        pen = QPen(_rgba(120, 164, 228, 230))
        pen.setWidthF(2.2)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(card)
        # 标题
        p.setFont(self._font(26, True))
        p.setPen(_rgba(40, 66, 112, 255))
        if info["win"]:
            title = "偷饭团怪全被弹飞啦！" if self.mode == "sling" else "偷饭团怪全被炸飞啦！"
        else:
            title = "白米饭被偷光啦…"
        p.drawText(QRectF(cx, cy + 16, cw, 40), Qt.AlignCenter, title)
        # 星星
        p.setFont(self._font(34, True))
        for i in range(3):
            col = (255, 190, 54) if i < info["stars"] else (206, 216, 230)
            p.setPen(_rgba(*col, 255))
            p.drawText(QRectF(cx + cw / 2 - 78 + i * 56, cy + 58, 44, 44), Qt.AlignCenter, "★")
        # 详细
        p.setFont(self._font(15, True))
        p.setPen(_rgba(58, 84, 126, 255))
        detail = f"击倒偷饭团怪 {info['knocked']} 只 · 救回白米饭 {info['recovered']} 碗"
        p.drawText(QRectF(cx, cy + 110, cw, 26), Qt.AlignCenter, detail)
        bonus_txt = f"得分 {info['score']} 分    最高 {self.best} 分"
        p.setFont(self._font(18, True))
        p.setPen(_rgba(255, 140, 40, 255) if info["win"] else _rgba(90, 110, 145, 255))
        p.drawText(QRectF(cx, cy + 140, cw, 30), Qt.AlignCenter, bonus_txt)
        if info["win"] and info.get("bonus"):
            p.setFont(self._font(13, True))
            p.setPen(_rgba(72, 132, 220, 235))
            if self.mode == "sling":
                bonus_line = f"（剩余 {info['bonus'] // 2} 只肥鱼，奖励 +{info['bonus']} 分）"
            else:
                bonus_line = f"（剩余 {info['bonus'] // 2} 颗 token 炸弹，奖励 +{info['bonus']} 分）"
            p.drawText(QRectF(cx, cy + 170, cw, 22), Qt.AlignCenter, bonus_line)
        # 按钮
        self._btn_rects = {}
        by = cy + ch - 76.0
        for name, label, x in (("restart", "再来一局", cx + 62.0), ("exit", "不玩了", cx + 262.0)):
            rect = QRectF(x, by, 156.0, 44.0)
            self._btn_rects[name] = rect
            hover = self._hover_btn == name
            p.setPen(Qt.NoPen)
            p.setBrush(_rgba(86, 150, 230, 255) if hover else _rgba(114, 170, 240, 255))
            p.drawRoundedRect(rect, 14, 14)
            p.setFont(self._font(16, True))
            p.setPen(_rgba(255, 255, 255, 255))
            p.drawText(rect, Qt.AlignCenter, label)


# ---------------------------------------------------------------- 小游戏：打羽毛球
BD_NET_X = 780.0               # 球网位置（虚拟画板中线）
BD_GROUND = 548.0              # 地面基准
BD_NET_TOP = 378.0             # 球网顶端高度
BD_COURT_L = 120.0             # 场地左边界
BD_COURT_R = 1440.0            # 场地右边界
BD_G = 1100.0                  # 重力（虚拟像素/秒²）
BD_FISH_H = 150.0              # 场景中肥鱼设计高度（会按桌宠当前体型缩放）
BD_TARGET = 7                  # 先到 7 分获胜


class BadmintonOverlay(QWidget):
    """打羽毛球小游戏：肥鱼在左/右半场发球，过网后玩家用鼠标控制球拍点击把球打回去。"""

    HIT_RADIUS = 122.0
    FISH_SPEED = 330.0
    FISH_REACT = 0.17
    FISH_ERR = 105.0
    FISH_REACH = 68.0

    def __init__(self, pet):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.pet = pet
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, False)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setWindowTitle("打羽毛球")

        self.ground = BD_GROUND
        self._closing = False
        self._fonts = {}
        self._btn_rects = {}
        self._hover_btn = None
        self._wave_t = 0.0
        self._popups = []
        self._particles = []

        # 素材
        self._racket_pm = QPixmap(os.path.join(GAME_DIR, "racket.png"))
        self._shuttle_pm = QPixmap(os.path.join(GAME_DIR, "shuttle.png"))
        skin_pm = pet.skins[pet.skin]["pm"]
        self._fish_pm = skin_pm.get("idle") or QPixmap()
        self.racket_len = 146.0
        self.shuttle_size = 62.0

        self.best = int(getattr(pet, "best_badminton", 0) or 0)
        self.fish_side = "left"
        self.player_side = "right"
        self.fish_x = 380.0
        self.fish_target_x = 380.0
        self.fish_react = 0.0
        self.fish_swing = 0.0
        self.fish_swing_dur = 0.24
        self.racket_pos = (BD_NET_X + 330.0, BD_GROUND - 185.0)
        self.racket_mouse = self.racket_pos
        self.mouse_scene = None
        self.racket_swing = 0.0
        self.racket_swing_dur = 0.22
        self.racket_swing_dir = 1
        self.shuttle = None
        self.phase = "serve_wait"
        self.serve_t = 1.15
        self.point_t = 0.0
        self.point_msg = ""
        self.point_sub = ""
        self.point_winner = ""
        self.score_player = 0
        self.score_fish = 0
        self.longest_rally = 0
        self.rally_hits = 0
        self.result_info = None
        self._first_serve = True

        self.setCursor(Qt.BlankCursor)
        self._restart_match()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._on_frame)
        self._timer.start(16)

    # ---------------- 基础工具
    def _font(self, px, bold=False):
        key = (int(px), bool(bold))
        f = self._fonts.get(key)
        if f is None:
            f = QFont("Microsoft YaHei")
            f.setPixelSize(int(px))
            f.setBold(bool(bold))
            self._fonts[key] = f
        return f

    def _layout(self):
        W, H = max(1, self.width()), max(1, self.height())
        s = min((W - 48.0) / VW, (H - 48.0) / VH)
        s = max(0.4, s)
        bx = (W - VW * s) / 2.0
        by = (H - VH * s) / 2.0
        return bx, by, s

    def _scene_scale(self):
        _, _, s = self._layout()
        target = float(getattr(self.pet, "disp_h", BASE_H) or BASE_H)
        return clamp(target / (BD_FISH_H * max(0.2, s)), 0.55, 1.25)

    def _to_ui(self, pos):
        bx, by, s = self._layout()
        return (pos.x() - bx) / s, (pos.y() - by) / s

    def _to_scene(self, pos):
        bx, by, s = self._layout()
        vx = (pos.x() - bx) / s
        vy = (pos.y() - by) / s
        z = self._scene_scale()
        return 40.0 + (vx - 40.0) / z, self.ground + (vy - self.ground) / z

    def _fish_bounds(self):
        if self.fish_side == "left":
            return BD_COURT_L + 80.0, BD_NET_X - 105.0
        return BD_NET_X + 105.0, BD_COURT_R - 80.0

    def _player_bounds(self):
        if self.player_side == "right":
            return BD_NET_X + 70.0, BD_COURT_R - 6.0
        return BD_COURT_L + 6.0, BD_NET_X - 70.0

    def _racket_clamp(self, x, y):
        xmin, xmax = self._player_bounds()
        return clamp(x, xmin, xmax), clamp(y, BD_GROUND - 410.0, BD_GROUND - 96.0)

    def _add_popup(self, text, x, y, color=(240, 150, 40), size=20, ttl=0.65):
        # 同类飘字只留最新的一个，连续对打时不至于叠成一团
        self._popups = [q for q in self._popups if q["text"] != text]
        self._popups.append({"text": text, "x": x, "y": y, "color": color,
                             "size": size, "ttl": ttl, "age": 0.0})

    def _burst(self, x, y, colors=None):
        if colors is None:
            colors = [(255, 255, 255), (255, 226, 150), (170, 215, 255)]
        for _ in range(10):
            ang = random.uniform(0, math.tau)
            sp = random.uniform(70, 240)
            self._particles.append({
                "x": x, "y": y,
                "vx": math.cos(ang) * sp,
                "vy": math.sin(ang) * sp - 60,
                "age": 0.0, "ttl": random.uniform(0.35, 0.65),
                "size": random.uniform(3.0, 6.5),
                "rot": random.uniform(0, 360),
                "vr": random.uniform(-420, 420),
                "color": random.choice(colors),
            })

    # ---------------- 对局流程
    def _restart_match(self):
        self.score_player = 0
        self.score_fish = 0
        self.longest_rally = 0
        self.rally_hits = 0
        self.result_info = None
        self._popups = []
        self._particles = []
        self._btn_rects = {}
        self._hover_btn = None
        self.mouse_scene = None
        self._first_serve = True
        self.setCursor(Qt.BlankCursor)
        self._setup_serve()

    def _setup_serve(self):
        prev_side = getattr(self, "player_side", None)
        self.fish_side = random.choice(("left", "right"))
        self.player_side = "right" if self.fish_side == "left" else "left"
        if self.fish_side == "left":
            self.fish_x = random.uniform(200.0, 640.0)
        else:
            self.fish_x = random.uniform(BD_COURT_R - 640.0, BD_COURT_R - 200.0)
        self.fish_target_x = self.fish_x
        self.fish_react = 0.0
        self.fish_swing = 0.0
        self.shuttle = None
        self.serve_t = 1.15
        self.phase = "serve_wait"
        self.point_msg = ""
        self.point_sub = ""
        self.point_winner = ""
        self.rally_hits = 0
        lo, hi = self._player_bounds()
        center = ((lo + hi) / 2.0, BD_GROUND - 185.0)
        # 新一球开始时直接对齐当前鼠标位置，球拍不拖泥带水
        if self.mouse_scene is None:
            try:
                local = self.mapFromGlobal(QCursor.pos())
                if self.isVisible() and self.rect().contains(local):
                    self.mouse_scene = self._to_scene(local)
            except Exception:
                pass
        if self.mouse_scene is None:
            target = center
        else:
            target = self._racket_clamp(*self.mouse_scene)
        self.racket_mouse = target
        self.racket_pos = target
        self._first_serve = False

    def _make_shot(self, sh, tx, ty, t_min=0.95, t_max=2.6, clearance=44.0):
        x0, y0 = sh["x"], sh["y"]
        best_clear = None
        T = t_min
        while T <= t_max + 1e-6:
            vx = (tx - x0) / T
            vy = (ty - y0 - 0.5 * BD_G * T * T) / T
            if abs(vx) > 1e-3:
                tn = (BD_NET_X - x0) / vx
                if 0.02 < tn < T:
                    yn = y0 + vy * tn + 0.5 * BD_G * tn * tn
                    if yn <= BD_NET_TOP - clearance:
                        return vx, vy, T
                    if best_clear is None or yn < best_clear[0]:
                        best_clear = (yn, vx, vy, T)
            T += 0.05
        if best_clear is not None:
            return best_clear[1], best_clear[2], best_clear[3]
        vx = (tx - x0) / t_min
        vy = (ty - y0 - 0.5 * BD_G * t_min * t_min) / t_min
        return vx, vy, t_min

    def _predict_landing_x(self, sh):
        y = sh["y"]
        vy = sh["vy"]
        g = BD_G
        gy = BD_GROUND - 8.0
        disc = vy * vy + 2.0 * g * max(0.0, gy - y)
        t = (math.sqrt(disc) - vy) / g
        if t < 0:
            t = 0.0
        return sh["x"] + sh["vx"] * t

    def _do_serve(self):
        direction = 1.0 if self.fish_side == "left" else -1.0
        x0 = self.fish_x + direction * 38.0
        y0 = BD_GROUND - 126.0
        if self.player_side == "right":
            tx = random.uniform(BD_NET_X + 170.0, BD_COURT_R - 70.0)
        else:
            tx = random.uniform(BD_COURT_L + 70.0, BD_NET_X - 170.0)
        ty = BD_GROUND - 8.0
        sh = {"x": x0, "y": y0, "vx": 0.0, "vy": 0.0, "last": "fish",
              "trail": [], "rot": 0.0, "dead": False}
        vx, vy, _ = self._make_shot(sh, tx, ty, t_min=1.05, t_max=1.6, clearance=46.0)
        sh["vx"] = vx
        sh["vy"] = vy
        self.shuttle = sh
        self.phase = "rally"
        self.rally_hits = 0
        self.fish_swing = self.fish_swing_dur
        self._add_popup("肥鱼发球！", BD_NET_X, BD_NET_TOP - 105.0, (58, 116, 204), 22, 0.48)

    def _player_return(self, sh):
        lo, hi = self._fish_bounds()
        mid = (lo + hi) / 2.0
        fx = self.fish_x
        if fx < mid:
            tx = random.uniform(max(fx + 220.0, mid), hi - 10.0)
        else:
            tx = random.uniform(lo + 10.0, min(fx - 220.0, mid))
        # 击球点在球拍头左右偏移时，回球方向也跟着偏一点
        k = clamp((sh["x"] - self.racket_pos[0]) / 120.0, -1.0, 1.0)
        tx = clamp(tx + k * 45.0, lo - 20.0, hi + 30.0)
        ty = BD_GROUND - 8.0
        sh["last"] = "player"
        vx, vy, _ = self._make_shot(sh, tx, ty, t_min=0.92, t_max=2.4, clearance=44.0)
        sh["vx"] = vx
        sh["vy"] = vy
        sh["trail"] = []
        self.rally_hits += 1
        self.longest_rally = max(self.longest_rally, self.rally_hits)
        self.fish_react = self.FISH_REACT
        land = self._predict_landing_x(sh)
        self.fish_target_x = clamp(land + random.uniform(-self.FISH_ERR, self.FISH_ERR), lo, hi)
        self._add_popup("+1 拍", sh["x"], sh["y"] - 42.0, (245, 145, 40), 19, 0.6)
        self._burst(sh["x"], sh["y"])

    def _fish_return(self, sh):
        if self.player_side == "right":
            lo, hi = BD_NET_X + 120.0, BD_COURT_R - 60.0
        else:
            lo, hi = BD_COURT_L + 60.0, BD_NET_X - 120.0
        rx = self.racket_pos[0]
        mid = (lo + hi) / 2.0
        if rx < mid:
            tx = random.uniform(max(rx + 200.0, mid - 80.0), hi)
        else:
            tx = random.uniform(lo, min(rx - 200.0, mid + 80.0))
        tx = clamp(tx, lo, hi)
        ty = BD_GROUND - 8.0
        sh["last"] = "fish"
        vx, vy, _ = self._make_shot(sh, tx, ty, t_min=0.94, t_max=2.4, clearance=44.0)
        sh["vx"] = vx
        sh["vy"] = vy
        sh["trail"] = []
        self.rally_hits += 1
        self.longest_rally = max(self.longest_rally, self.rally_hits)
        self.fish_swing = self.fish_swing_dur
        self._add_popup("+1 拍", sh["x"], sh["y"] - 42.0, (70, 132, 220), 19, 0.6)
        self._burst(sh["x"], sh["y"])

    def _score_point(self, winner, reason):
        if self.phase != "rally":
            return
        self.phase = "point_wait"
        self.point_t = 1.05
        self.point_winner = winner
        self.point_msg = "你得分！" if winner == "player" else "肥鱼得分！"
        self.point_sub = reason
        if winner == "player":
            self.score_player += 1
        else:
            self.score_fish += 1
        if self.shuttle is not None:
            self.shuttle["dead"] = True
            self._burst(self.shuttle["x"], min(self.shuttle["y"], BD_GROUND - 20.0))
        self.racket_swing = 0.0

    def _step(self, dt):
        self._wave_t += dt
        if self.fish_swing > 0:
            self.fish_swing = max(0.0, self.fish_swing - dt)
        if self.racket_swing > 0:
            self.racket_swing = max(0.0, self.racket_swing - dt)

        # 球拍始终贴着鼠标（只做边界限制，不做滞后平滑）
        self.racket_pos = self._racket_clamp(*self.racket_mouse)

        # 飘字和粒子
        for pu in self._popups:
            pu["age"] += dt
            pu["y"] -= 38.0 * dt
        self._popups = [q for q in self._popups if q["age"] < q["ttl"]]
        for par in self._particles:
            par["age"] += dt
            par["vy"] += BD_G * 0.45 * dt
            par["x"] += par["vx"] * dt
            par["y"] += par["vy"] * dt
            par["rot"] += par["vr"] * dt
        self._particles = [q for q in self._particles if q["age"] < q["ttl"]]

        if self.phase == "serve_wait":
            self.serve_t -= dt
            if self.serve_t <= 0:
                self._do_serve()
        elif self.phase == "rally":
            self._step_rally(dt)
        elif self.phase == "point_wait":
            self.point_t -= dt
            if self.point_t <= 0:
                if self.score_player >= BD_TARGET or self.score_fish >= BD_TARGET:
                    self.phase = "result"
                    self.result_info = {
                        "win": self.score_player >= BD_TARGET,
                        "score": int(self.longest_rally),
                        "best": max(int(self.best), int(self.longest_rally)),
                        "mode": "badminton",
                        "player": int(self.score_player),
                        "fish": int(self.score_fish),
                    }
                    self.best = max(int(self.best), int(self.longest_rally))
                    self.setCursor(Qt.ArrowCursor)
                else:
                    self._setup_serve()

    def _step_rally(self, dt):
        sh = self.shuttle
        if sh is None:
            return
        # 肥鱼跑位
        if sh["last"] == "player":
            if self.fish_react > 0:
                self.fish_react -= dt
            else:
                sp = self.FISH_SPEED * dt
                d = self.fish_target_x - self.fish_x
                if abs(d) <= sp:
                    self.fish_x = self.fish_target_x
                else:
                    self.fish_x += sp if d > 0 else -sp
                lo, hi = self._fish_bounds()
                self.fish_x = clamp(self.fish_x, lo, hi)

        if sh.get("dead"):
            return

        prev_x, prev_y = sh["x"], sh["y"]
        sh["vy"] += BD_G * dt
        sh["x"] += sh["vx"] * dt
        sh["y"] += sh["vy"] * dt
        sh["rot"] = math.degrees(math.atan2(sh["vy"], sh["vx"])) - 137.0
        tr = sh["trail"]
        tr.append((sh["x"], sh["y"]))
        if len(tr) > 16:
            del tr[0]

        # 挂网判定
        if (prev_x < BD_NET_X <= sh["x"]) or (sh["x"] <= BD_NET_X < prev_x):
            if sh["y"] > BD_NET_TOP - 2.0:
                sh["dead"] = True
                sh["x"] = BD_NET_X + (22.0 if prev_x < BD_NET_X else -22.0)
                sh["y"] = min(sh["y"], BD_GROUND - 110.0)
                if sh["last"] == "fish":
                    self._score_point("player", "肥鱼的回球挂网啦")
                else:
                    self._score_point("fish", "你的回球挂网啦")
                return

        # 落地
        if sh["y"] >= BD_GROUND - 8.0:
            sh["y"] = BD_GROUND - 8.0
            sh["dead"] = True
            side = "left" if sh["x"] < BD_NET_X else "right"
            if side == self.player_side:
                self._score_point("fish", "羽毛球落在你的半场")
            else:
                self._score_point("player", "羽毛球落在肥鱼半场")
            return

        # 出界
        if sh["x"] < BD_COURT_L - 90.0 or sh["x"] > BD_COURT_R + 90.0 or sh["x"] < 10.0 or sh["x"] > VW - 10.0:
            sh["dead"] = True
            if sh["last"] == "player":
                self._score_point("fish", "出界啦")
            else:
                self._score_point("player", "肥鱼打出界啦")
            return

        # 肥鱼接球
        if sh["last"] == "player" and self.phase == "rally" and sh["vy"] > 0:
            if self.fish_side == "left":
                in_half = sh["x"] < BD_NET_X - 18.0
                direction = 1.0
            else:
                in_half = sh["x"] > BD_NET_X + 18.0
                direction = -1.0
            if in_half and (BD_GROUND - 172.0) <= sh["y"] <= (BD_GROUND - 40.0):
                if abs(sh["x"] - (self.fish_x + direction * 24.0)) <= self.FISH_REACH:
                    self._fish_return(sh)

    # ---------------- 输入
    def _try_player_hit(self):
        if self.phase != "rally" or self.shuttle is None:
            return False
        sh = self.shuttle
        if sh.get("dead") or sh["last"] != "fish":
            return False
        if self.player_side == "right":
            if sh["x"] < BD_NET_X - 24.0:
                return False
        else:
            if sh["x"] > BD_NET_X + 24.0:
                return False
        d = math.hypot(sh["x"] - self.racket_pos[0], sh["y"] - self.racket_pos[1])
        if d <= self.HIT_RADIUS:
            self._player_return(sh)
            return True
        return False

    def _swing(self):
        self.racket_swing = self.racket_swing_dur
        self.racket_swing_dir = 1 if self.racket_swing_dir <= 0 else -1

    def mousePressEvent(self, e):
        if e.button() == Qt.RightButton:
            self.close_game()
            return
        if self.phase == "result":
            if e.button() == Qt.LeftButton:
                ux, uy = self._to_ui(e.pos())
                for name, rect in self._btn_rects.items():
                    if rect.contains(QPointF(ux, uy)):
                        if name == "restart":
                            self._restart_match()
                            self.update()
                        elif name == "exit":
                            self.close_game()
                        return
            return
        if e.button() == Qt.LeftButton:
            # 点击瞬间先把球拍对齐到点击位置，避免快速移动鼠标时差一帧
            self.mouse_scene = self._to_scene(e.pos())
            self.racket_mouse = self._racket_clamp(*self.mouse_scene)
            self.racket_pos = self.racket_mouse
            self._swing()
            if not self._try_player_hit():
                sh = self.shuttle
                if sh is not None and not sh.get("dead") and sh["last"] == "fish" and self.phase == "rally":
                    on_my_side = (sh["x"] > BD_NET_X - 24.0) if self.player_side == "right" else (sh["x"] < BD_NET_X + 24.0)
                    if on_my_side:
                        self._add_popup("挥空了…", self.racket_pos[0], self.racket_pos[1] - 70.0,
                                        (120, 135, 160), 17, 0.5)
            self.update()

    def mouseMoveEvent(self, e):
        if self.phase == "result":
            ux, uy = self._to_ui(e.pos())
            hv = None
            for name, rect in self._btn_rects.items():
                if rect.contains(QPointF(ux, uy)):
                    hv = name
                    break
            if hv != self._hover_btn:
                self._hover_btn = hv
                self.setCursor(Qt.PointingHandCursor if hv else Qt.ArrowCursor)
            self.update()
            return
        self.mouse_scene = self._to_scene(e.pos())
        self.racket_mouse = self._racket_clamp(*self.mouse_scene)
        self.racket_pos = self.racket_mouse
        self.update()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close_game()
        elif self.phase == "result" and e.key() in (Qt.Key_R, Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self._restart_match()
            self.update()
        else:
            super().keyPressEvent(e)

    def _on_frame(self):
        if self._closing:
            return
        now = time.perf_counter()
        dt = now - getattr(self, "_last_frame", now)
        self._last_frame = now
        dt = clamp(dt, 0.0, 0.05)
        self._step(dt)
        self.update()

    def closeEvent(self, e):
        try:
            self._timer.stop()
        except Exception:
            pass
        self.unsetCursor()
        super().closeEvent(e)

    def close_game(self):
        if self._closing:
            return
        self._closing = True
        self._timer.stop()
        self.unsetCursor()
        pet = self.pet
        info = dict(self.result_info) if self.result_info else None
        best_val = max(int(self.best), int(self.longest_rally))
        if info is not None:
            info["best"] = best_val
        elif best_val > 0:
            info = {"aborted": True, "mode": "badminton", "best": best_val,
                    "score": int(self.longest_rally)}
        self.close()
        try:
            self.deleteLater()
        except Exception:
            pass
        if pet is not None:
            pet._on_badminton_closed(info)

    # ---------------- 绘制
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        # Windows 的分层透明窗口会把 alpha=0 的像素当成鼠标穿透；
        # 铺一层 alpha=1 的近乎全透明底，既能透出桌面，又能让整个屏幕都接收鼠标移动和点击
        p.fillRect(self.rect(), QColor(0, 0, 0, 1))
        bx, by, s = self._layout()
        p.save()
        p.translate(bx, by)
        p.scale(s, s)
        z = self._scene_scale()
        if self.phase == "result":
            self._draw_result(p)
        else:
            p.save()
            p.translate(40.0, self.ground)
            p.scale(z, z)
            p.translate(-40.0, -self.ground)
            self._draw_scene(p)
            p.restore()
            self._draw_hud(p)
        p.restore()
        p.end()

    def _draw_scene(self, p):
        # 场地地面线（半透明，无背景也能看清）
        p.setPen(QPen(_rgba(20, 38, 64, 78), 5.0))
        p.drawLine(QPointF(BD_COURT_L, BD_GROUND + 3.0), QPointF(BD_COURT_R, BD_GROUND + 3.0))
        p.setPen(QPen(_rgba(255, 255, 255, 168), 2.2))
        p.drawLine(QPointF(BD_COURT_L, BD_GROUND + 2.0), QPointF(BD_COURT_R, BD_GROUND + 2.0))
        # 边界小刻度
        p.setPen(QPen(_rgba(255, 255, 255, 205), 2.4))
        for tx in (BD_COURT_L, BD_COURT_R):
            p.drawLine(QPointF(tx, BD_GROUND - 9.0), QPointF(tx, BD_GROUND + 6.0))

        # 肥鱼影子
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(16, 28, 48, 46))
        p.drawEllipse(QPointF(self.fish_x, BD_GROUND + 3.0), 44.0, 8.0)

        self._draw_net(p)
        self._draw_fish(p)
        self._draw_shuttle(p)
        self._draw_particles(p)
        self._draw_racket(p)
        self._draw_popups(p)

    def _draw_net(self, p):
        nx = BD_NET_X
        top = BD_NET_TOP
        g = BD_GROUND
        half = 21.0
        # 地面影子
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(16, 28, 48, 42))
        p.drawEllipse(QPointF(nx, g + 3.0), 52.0, 7.0)
        # 网柱
        for px in (nx - half - 3.0, nx + half + 3.0):
            p.setPen(QPen(_rgba(48, 76, 116, 245), 2.0))
            p.setBrush(_rgba(190, 210, 236, 255))
            p.drawRoundedRect(QRectF(px - 3.8, top - 10.0, 7.6, (g - top) + 12.0), 3.4, 3.4)
            p.setPen(Qt.NoPen)
            p.setBrush(_rgba(58, 110, 190, 255))
            p.drawEllipse(QPointF(px, top - 10.0), 5.8, 5.8)
        # 网面
        p.setPen(QPen(_rgba(74, 104, 148, 205), 1.3))
        for i in range(1, 8):
            y = top + 6.0 + (g - top - 6.0) * i / 8.0
            p.drawLine(QPointF(nx - half + 2.0, y), QPointF(nx + half - 2.0, y))
        p.setPen(QPen(_rgba(74, 104, 148, 175), 1.3))
        for i in range(1, 6):
            x = nx - half + 2.0 * half * i / 6.0
            p.drawLine(QPointF(x, top + 5.0), QPointF(x, g - 2.0))
        # 白色网带
        p.setPen(QPen(_rgba(76, 108, 150, 215), 1.4))
        p.setBrush(_rgba(250, 252, 255, 250))
        p.drawRoundedRect(QRectF(nx - half - 5.0, top - 6.0, 2.0 * half + 10.0, 9.0), 4.0, 4.0)

    def _draw_fish(self, p):
        pm = self._fish_pm
        if pm.isNull():
            return
        direction = 1.0 if self.fish_side == "left" else -1.0
        lunge = 0.0
        tilt = 0.0
        if self.fish_swing > 0:
            prog = 1.0 - self.fish_swing / self.fish_swing_dur
            sw = math.sin(prog * math.pi)
            lunge = direction * sw * 14.0
            tilt = direction * sw * 6.0
        else:
            bob = math.sin(self._wave_t * 2.4) * 1.6
            tilt = bob * 0.15
        asp = pm.width() / float(pm.height() or 1)
        h = BD_FISH_H
        w = h * asp
        p.save()
        p.translate(self.fish_x + lunge, BD_GROUND + 3.0)
        p.rotate(tilt)
        # 朝球场中间方向
        p.scale(direction, 1.0)
        p.drawPixmap(QRectF(-w / 2.0, -h, w, h), pm, QRectF(pm.rect()))
        p.restore()
        # 挥拍击球的小弧线
        if self.fish_swing > 0:
            prog = 1.0 - self.fish_swing / self.fish_swing_dur
            sw = math.sin(prog * math.pi)
            cx = self.fish_x + direction * 46.0
            cy = BD_GROUND - 104.0
            p.setPen(QPen(_rgba(255, 255, 255, int(170 * sw)), 3.0))
            p.setBrush(Qt.NoBrush)
            rect = QRectF(cx - 44.0, cy - 44.0, 88.0, 88.0)
            start = 120 if direction > 0 else 60
            p.drawArc(rect, int(start * 16), int((70 if direction > 0 else -70) * 16))

    def _draw_shuttle(self, p):
        pm = self._shuttle_pm
        sh = self.shuttle
        if sh is None:
            if self.phase == "serve_wait":
                direction = 1.0 if self.fish_side == "left" else -1.0
                sx = self.fish_x + direction * 42.0
                sy = BD_GROUND - 126.0
                if not pm.isNull():
                    p.save()
                    p.translate(sx, sy)
                    p.rotate(20.0 if direction > 0 else -20.0)
                    p.drawPixmap(QRectF(-self.shuttle_size / 2.0, -self.shuttle_size / 2.0,
                                        self.shuttle_size, self.shuttle_size * pm.height() / float(pm.width())),
                                 pm, QRectF(pm.rect()))
                    p.restore()
            return
        if pm.isNull():
            return
        # 拖尾
        tr = sh.get("trail") or []
        n = len(tr)
        for i, pt in enumerate(tr):
            a = int(160 * (i + 1) / max(1, n))
            r = 1.4 + 3.2 * (i + 1) / max(1, n)
            p.setPen(Qt.NoPen)
            p.setBrush(_rgba(108, 172, 250, a))
            p.drawEllipse(QPointF(pt[0], pt[1]), r, r)
        # 地面小影子
        hgt = clamp(1.0 - (BD_GROUND - sh["y"]) / 430.0, 0.22, 1.0)
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(16, 28, 48, int(44 * hgt)))
        p.drawEllipse(QPointF(sh["x"], BD_GROUND + 3.0), 17.0 * hgt, 4.0 * hgt)
        sz = self.shuttle_size
        asp = pm.height() / float(pm.width() or 1)
        p.save()
        p.translate(sh["x"], sh["y"])
        p.rotate(sh.get("rot", 0.0))
        p.drawPixmap(QRectF(-sz / 2.0, -sz * asp / 2.0, sz, sz * asp), pm, QRectF(pm.rect()))
        p.restore()

    def _draw_racket(self, p):
        rx, ry = self.racket_pos
        # 可击球时的提示圈
        sh = self.shuttle
        hittable = False
        if self.phase == "rally" and sh is not None and not sh.get("dead") and sh["last"] == "fish":
            if self.player_side == "right":
                hittable = sh["x"] >= BD_NET_X - 24.0
            else:
                hittable = sh["x"] <= BD_NET_X + 24.0
        if hittable:
            d = math.hypot(sh["x"] - rx, sh["y"] - ry)
            if d <= self.HIT_RADIUS * 1.35:
                pulse = 0.5 + 0.5 * math.sin(self._wave_t * 10.0)
                p.setPen(QPen(_rgba(255, 255, 255, int(120 + 70 * pulse)), 2.6))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(QPointF(rx, ry), 34.0 + 4.0 * pulse, 34.0 + 4.0 * pulse)

        pm = self._racket_pm
        ang = 0.0
        sc = 1.0
        if self.racket_swing > 0:
            prog = 1.0 - self.racket_swing / self.racket_swing_dur
            ang = 28.0 * math.cos(prog * math.pi) * self.racket_swing_dir
            sc = 1.0 + 0.06 * math.sin(prog * math.pi)
        if pm.isNull():
            # 兜底画个简单球拍
            p.save()
            p.translate(rx, ry)
            p.rotate(ang + 45)
            pen = QPen(_rgba(70, 120, 190, 255), 5.0)
            p.setPen(pen)
            p.drawLine(QPointF(0, 30), QPointF(0, 95))
            p.setBrush(Qt.NoBrush)
            pen = QPen(_rgba(255, 255, 255, 255), 5.0)
            p.setPen(pen)
            p.drawEllipse(QPointF(0, 0), 32.0, 40.0)
            p.restore()
            return
        rw = self.racket_len
        rh = rw * pm.height() / float(pm.width() or 1)
        p.save()
        p.translate(rx, ry)
        p.rotate(ang)
        p.scale(sc, sc)
        # 拍头中心对准鼠标点（图片中拍头中心约在 (0.69w, 0.28h)）
        p.drawPixmap(QRectF(-rw * 0.69, -rh * 0.28, rw, rh), pm, QRectF(pm.rect()))
        p.restore()

    def _draw_particles(self, p):
        for par in self._particles:
            a = clamp(1.0 - par["age"] / par["ttl"], 0.0, 1.0)
            col = par["color"]
            p.save()
            p.translate(par["x"], par["y"])
            p.rotate(par["rot"])
            p.setPen(Qt.NoPen)
            p.setBrush(_rgba(col[0], col[1], col[2], int(235 * a)))
            p.drawEllipse(QRectF(-par["size"], -par["size"] * 0.45, par["size"] * 2.0, par["size"] * 0.9))
            p.restore()

    def _draw_popups(self, p):
        for pu in self._popups:
            a = clamp(1.0 - pu["age"] / pu["ttl"], 0.0, 1.0)
            col = pu["color"]
            p.setFont(self._font(pu["size"], True))
            p.setPen(_rgba(255, 255, 255, int(210 * a)))
            rect = QRectF(pu["x"] - 150.0, pu["y"] - 30.0 + 1.5, 300.0, 60.0)
            p.drawText(rect, Qt.AlignCenter, pu["text"])
            p.setPen(_rgba(col[0], col[1], col[2], int(245 * a)))
            rect = QRectF(pu["x"] - 150.0, pu["y"] - 30.0, 300.0, 60.0)
            p.drawText(rect, Qt.AlignCenter, pu["text"])

    def _draw_hud(self, p):
        # 顶部中央记分牌
        W, H = 540.0, 88.0
        cx = (VW - W) / 2.0
        cy = 12.0
        card = QPainterPath()
        card.addRoundedRect(QRectF(cx, cy, W, H), 22.0, 22.0)
        p.setPen(QPen(_rgba(128, 172, 230, 210), 1.8))
        p.setBrush(_rgba(252, 254, 255, 240))
        p.drawPath(card)
        p.setFont(self._font(28, True))
        p.setPen(_rgba(36, 70, 124, 255))
        p.drawText(QRectF(cx, cy + 6.0, W, 46.0), Qt.AlignCenter,
                   f"你  {self.score_player}  :  {self.score_fish}  肥鱼")
        if self.phase == "serve_wait":
            sub = "肥鱼准备发球…"
        elif self.phase == "point_wait":
            sub = "准备下一球…"
        else:
            sub = f"先到 {BD_TARGET} 分 · 最长对打 {self.longest_rally} 拍"
        p.setFont(self._font(14, True))
        p.setPen(_rgba(96, 122, 164, 255))
        p.drawText(QRectF(cx, cy + 52.0, W, 28.0), Qt.AlignCenter, sub)

        # 左上最高纪录
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(16, 36, 66, 138))
        p.drawRoundedRect(QRectF(20.0, 20.0, 186.0, 38.0), 15.0, 15.0)
        p.setFont(self._font(14, True))
        p.setPen(_rgba(255, 255, 255, 240))
        p.drawText(QRectF(20.0, 20.0, 186.0, 38.0), Qt.AlignCenter, f"最高纪录：{self.best} 拍")

        # 右上退出提示
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(16, 36, 66, 138))
        p.drawRoundedRect(QRectF(VW - 206.0, 20.0, 186.0, 38.0), 15.0, 15.0)
        p.setPen(_rgba(255, 255, 255, 240))
        p.drawText(QRectF(VW - 206.0, 20.0, 186.0, 38.0), Qt.AlignCenter, "右键 / Esc 退出")

        # 底部操作提示
        hint = "移动鼠标控制球拍 · 左键点击挥拍击球 · 把球打回肥鱼半场"
        f = self._font(14, True)
        fm = QFontMetrics(f)
        tw = fm.horizontalAdvance(hint) + 38.0
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(16, 36, 66, 140))
        p.drawRoundedRect(QRectF(VW / 2.0 - tw / 2.0, VH - 38.0, tw, 28.0), 14.0, 14.0)
        p.setFont(f)
        p.setPen(_rgba(255, 255, 255, 240))
        p.drawText(QRectF(VW / 2.0 - tw / 2.0, VH - 38.0, tw, 28.0), Qt.AlignCenter, hint)

        # 得分/失分提示
        if self.phase == "point_wait" and self.point_msg:
            col = (255, 138, 40) if self.point_winner == "player" else (66, 126, 214)
            p.setFont(self._font(38, True))
            fm1 = QFontMetrics(self._font(38, True))
            w1 = max(fm1.horizontalAdvance(self.point_msg) + 76.0, 320.0)
            card2 = QRectF(VW / 2.0 - w1 / 2.0, 112.0, w1, 104.0)
            p.setPen(QPen(_rgba(col[0], col[1], col[2], 90), 2.0))
            p.setBrush(_rgba(255, 255, 255, 236))
            p.drawRoundedRect(card2, 22.0, 22.0)
            p.setPen(_rgba(col[0], col[1], col[2], 255))
            p.drawText(QRectF(card2.x(), card2.y() + 8.0, card2.width(), 54.0), Qt.AlignCenter, self.point_msg)
            p.setFont(self._font(15, True))
            p.setPen(_rgba(86, 108, 146, 245))
            p.drawText(QRectF(card2.x(), card2.y() + 62.0, card2.width(), 28.0), Qt.AlignCenter, self.point_sub)

    def _draw_result(self, p):
        info = self.result_info or {
            "win": self.score_player >= BD_TARGET,
            "score": int(self.longest_rally),
            "best": max(int(self.best), int(self.longest_rally)),
            "player": int(self.score_player),
            "fish": int(self.score_fish),
        }
        cw, ch = 500.0, 336.0
        cx, cy = (VW - cw) / 2.0, (VH - ch) / 2.0
        card = QPainterPath()
        card.addRoundedRect(QRectF(cx, cy, cw, ch), 24.0, 24.0)
        p.setBrush(_rgba(250, 253, 255, 249))
        p.drawPath(card)
        pen = QPen(_rgba(120, 164, 228, 230))
        pen.setWidthF(2.2)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(card)

        p.setFont(self._font(28, True))
        p.setPen(_rgba(40, 66, 112, 255))
        title = "你赢啦！好球！" if info.get("win") else "肥鱼赢啦～"
        p.drawText(QRectF(cx, cy + 22.0, cw, 46.0), Qt.AlignCenter, title)

        # 羽毛球小图标 + 比分
        pm = self._shuttle_pm
        if not pm.isNull():
            sz = 58.0
            p.save()
            p.translate(cx + cw / 2.0 - 118.0, cy + 104.0)
            p.rotate(-20.0)
            p.drawPixmap(QRectF(-sz / 2.0, -sz * pm.height() / float(pm.width()) / 2.0,
                                sz, sz * pm.height() / float(pm.width())),
                         pm, QRectF(pm.rect()))
            p.restore()
        p.setFont(self._font(22, True))
        p.setPen(_rgba(58, 88, 134, 255))
        p.drawText(QRectF(cx + 40.0, cy + 82.0, cw - 80.0, 44.0), Qt.AlignCenter,
                   f"比分  你 {info.get('player', self.score_player)} : {info.get('fish', self.score_fish)} 肥鱼")

        p.setFont(self._font(17, True))
        p.setPen(_rgba(245, 140, 42, 255) if info.get("win") else _rgba(86, 112, 152, 255))
        p.drawText(QRectF(cx, cy + 138.0, cw, 30.0), Qt.AlignCenter,
                   f"最长对打 {info.get('score', 0)} 拍")
        p.setFont(self._font(15, True))
        p.setPen(_rgba(92, 118, 158, 240))
        p.drawText(QRectF(cx, cy + 172.0, cw, 26.0), Qt.AlignCenter,
                   f"最高纪录 {info.get('best', self.best)} 拍")
        p.setFont(self._font(13, True))
        p.setPen(_rgba(124, 144, 176, 230))
        p.drawText(QRectF(cx, cy + 204.0, cw, 24.0), Qt.AlignCenter,
                   "按 R / 回车 也可以再来一局")

        self._btn_rects = {}
        by = cy + ch - 78.0
        for name, label, x in (("restart", "再来一局", cx + 62.0), ("exit", "不玩了", cx + 268.0)):
            rect = QRectF(x, by, 170.0, 46.0)
            self._btn_rects[name] = rect
            hover = self._hover_btn == name
            p.setPen(Qt.NoPen)
            p.setBrush(_rgba(86, 150, 230, 255) if hover else _rgba(114, 170, 240, 255))
            p.drawRoundedRect(rect, 14.0, 14.0)
            p.setFont(self._font(16, True))
            p.setPen(_rgba(255, 255, 255, 255))
            p.drawText(rect, Qt.AlignCenter, label)


class MagicGameOverlay(QWidget):
    """魔法棒打靶（手眼协调）：肥鱼挥着魔法棒，屏幕随机冒出不同大小的魔法泡泡靶，左键点击击打。"""

    DUR = 30.0
    FISH_H = 150.0
    GROUND = 548.0
    CX = 780.0
    WAND_SCALE = 0.78
    WAND_TIP_LOCAL = 118.0
    TIERS = (
        {"name": "large", "r": 62.0, "pts": 1, "ttl": 2.6, "color": (92, 170, 255), "weight": 0.32},
        {"name": "mid", "r": 46.0, "pts": 2, "ttl": 2.0, "color": (186, 126, 255), "weight": 0.38},
        {"name": "small", "r": 32.0, "pts": 3, "ttl": 1.55, "color": (255, 166, 70), "weight": 0.30},
    )

    def __init__(self, pet):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.pet = pet
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, False)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setWindowTitle("魔法棒打靶")

        self._closing = False
        self._fonts = {}
        self._btn_rects = {}
        self._hover_btn = None
        self._wave_t = 0.0
        self.best = int(getattr(pet, "best_magic", 0) or 0)
        skin_pm = pet.skins[pet.skin]["pm"]
        self._fish_pm = skin_pm.get("idle") or QPixmap()
        self._z = 1.0
        self._particles = []
        self._popups = []
        self._bolts = []
        self._targets = []
        self._spark_acc = 0.0
        self._wand_pivot = (self.CX + 32.0, self.GROUND - 64.0)
        self._wand_rot = 24.0
        self.cast_t = 0.0
        self.cast_dur = 0.24
        self.cast_dir = 1

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._on_frame)
        self._timer.start(16)
        self._restart_game()

    # ---------------- 基础工具
    def _font(self, px, bold=False):
        key = (int(px), bool(bold))
        f = self._fonts.get(key)
        if f is None:
            f = QFont("Microsoft YaHei")
            f.setPixelSize(int(px))
            f.setBold(bool(bold))
            self._fonts[key] = f
        return f

    def _layout(self):
        W, H = max(1, self.width()), max(1, self.height())
        s = min((W - 48.0) / VW, (H - 48.0) / VH)
        s = max(0.4, s)
        bx = (W - VW * s) / 2.0
        by = (H - VH * s) / 2.0
        return bx, by, s

    def _scene_scale(self):
        _, _, s = self._layout()
        target = float(getattr(self.pet, "disp_h", BASE_H) or BASE_H)
        return clamp(target / (150.0 * max(0.2, s)), 0.58, 1.20)

    def _to_v(self, pos):
        bx, by, s = self._layout()
        return (pos.x() - bx) / s, (pos.y() - by) / s

    def _to_scene(self, pos):
        ux, uy = self._to_v(pos)
        z = max(0.2, self._scene_scale())
        return self.CX + (ux - self.CX) / z, self.GROUND + (uy - self.GROUND) / z

    @staticmethod
    def _star_path(cx, cy, outer, inner, points=5, rot=-90.0):
        path = QPainterPath()
        n = points * 2
        for i in range(n):
            ang = math.radians(rot + i * 360.0 / n)
            r = outer if i % 2 == 0 else inner
            x = cx + math.cos(ang) * r
            y = cy + math.sin(ang) * r
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
        path.closeSubpath()
        return path

    def _add_popup(self, text, x, y, color=(240, 150, 40), size=22, ttl=0.62):
        self._popups.append({"text": text, "x": x, "y": y, "color": color,
                             "size": size, "ttl": ttl, "age": 0.0})

    def _burst(self, x, y, color, n=12):
        for _ in range(n):
            ang = random.uniform(0, math.tau)
            sp = random.uniform(70, 250)
            c = random.choice([
                color,
                (255, 238, 170),
                (255, 255, 255),
                (255, 176, 214),
                (150, 214, 255),
            ])
            self._particles.append({
                "x": x, "y": y,
                "vx": math.cos(ang) * sp,
                "vy": math.sin(ang) * sp - 50.0,
                "age": 0.0, "ttl": random.uniform(0.38, 0.7),
                "size": random.uniform(4.5, 9.0),
                "rot": random.uniform(0, 360),
                "vr": random.uniform(-360, 360),
                "color": c,
                "grav": 230.0,
                "kind": "star",
            })

    # ---------------- 对局流程
    def _restart_game(self):
        self.score = 0
        self.hits = 0
        self.clicks = 0
        self.empty_clicks = 0
        self.missed = 0
        self.combo = 0
        self.best_combo = 0
        self.time_left = self.DUR
        self.spawn_acc = 0.32
        self.phase = "playing"
        self.result_info = None
        self._new_record = False
        self._targets = []
        self._popups = []
        self._particles = []
        self._bolts = []
        self.cast_t = 0.0
        self.cast_dir = 1
        self._hover_btn = None
        self._btn_rects = {}
        self._spark_acc = 0.0
        self.setCursor(Qt.CrossCursor)
        self._z = self._scene_scale()
        # 开局先摆两三个靶子，不要空屏
        for _ in range(3):
            self._spawn_target(initial=True)

    def _pick_spawn_pos(self, r):
        z = max(0.2, self._scene_scale())
        # 屏幕侧的安全区域换算回场景坐标，避免靶子跑到屏幕外或盖住顶部计分条
        pad_x = 96.0
        top_ui = 128.0
        xlo = max(40.0 + r * 0.6, self.CX + (pad_x + r * z - self.CX) / z)
        xhi = min(VW - 40.0 - r * 0.6, self.CX + (VW - pad_x - r * z - self.CX) / z)
        ylo = max(120.0 + r * 0.6, self.GROUND + (top_ui + r * z - self.GROUND) / z)
        yhi = min(self.GROUND - self.FISH_H - 6.0, self.GROUND - self.FISH_H - 8.0 / z - r)
        if xlo > xhi:
            xlo, xhi = 160.0, VW - 160.0
        if ylo > yhi:
            ylo, yhi = 180.0, max(200.0, self.GROUND - self.FISH_H - r)
        for _ in range(36):
            x = random.uniform(xlo, xhi)
            y = random.uniform(ylo, yhi)
            ok = True
            for o in self._targets:
                if math.hypot(x - o["x"], y - o["y"]) < r + o["r"] + 28.0:
                    ok = False
                    break
            if ok:
                return x, y
        return random.uniform(xlo, xhi), random.uniform(ylo, yhi)

    def _spawn_target(self, initial=False):
        tiers = self.TIERS
        tier = random.choices(tiers, weights=[t["weight"] for t in tiers], k=1)[0]
        r = tier["r"]
        x, y = self._pick_spawn_pos(r)
        self._targets.append({
            "x": x, "y": y, "r": r,
            "pts": tier["pts"], "ttl": tier["ttl"], "age": 0.0,
            "phase": random.uniform(0.0, math.tau),
            "color": tier["color"], "name": tier["name"],
            "born": (-0.06 if initial else 0.0),
        })

    def _wand_state(self):
        bob = math.sin(self._wave_t * 2.7) * 3.0
        bounce = 0.0
        swing = 0.0
        if self.cast_t > 0.0:
            prog = 1.0 - self.cast_t / max(0.001, self.cast_dur)
            s = math.sin(prog * math.pi)
            bounce = -9.0 * s
            swing = 34.0 * s * self.cast_dir
        rot = 24.0 + 11.0 * math.sin(self._wave_t * 3.2) + swing
        pivot = (self.CX + 32.0, self.GROUND - 64.0 + bob + bounce)
        return pivot, rot, bob, bounce

    def _wand_tip(self, pivot=None, rot=None):
        if pivot is None or rot is None:
            pivot, rot, _, _ = self._wand_state()
        rad = math.radians(rot)
        L = self.WAND_TIP_LOCAL * self.WAND_SCALE
        return pivot[0] + math.sin(rad) * L, pivot[1] - math.cos(rad) * L

    def _click_at_scene(self, sx, sy):
        if self.phase != "playing":
            return
        self.clicks += 1
        hit_i = None
        best_d = 1e9
        for i, tg in enumerate(self._targets):
            d = math.hypot(sx - tg["x"], sy - tg["y"])
            if d <= tg["r"] * 1.06 and d < best_d:
                best_d = d
                hit_i = i
        pivot, rot, _, _ = self._wand_state()
        self.cast_t = self.cast_dur
        self.cast_dir = 1 if sx >= pivot[0] else -1
        if hit_i is not None:
            tg = self._targets.pop(hit_i)
            self.hits += 1
            self.combo += 1
            self.best_combo = max(self.best_combo, self.combo)
            gain = tg["pts"]
            self.score += gain
            col = tg["color"]
            self._add_popup("+%d" % gain, tg["x"], tg["y"] - tg["r"] - 8.0,
                            (245, 138, 36) if gain >= 2 else (64, 126, 214), 28 if gain >= 3 else 23, 0.62)
            if self.combo >= 3:
                self._add_popup("连击 x%d" % self.combo, tg["x"], tg["y"] - tg["r"] - 40.0,
                                (255, 112, 158), 16, 0.6)
            self._burst(tg["x"], tg["y"], col, 12)
            tip = self._wand_tip(pivot, rot)
            self._bolts.append({"x0": tip[0], "y0": tip[1], "x1": tg["x"], "y1": tg["y"],
                                "age": 0.0, "ttl": 0.17, "color": col})
        else:
            self.empty_clicks += 1
            self.combo = 0
            self._add_popup("空挥…", sx, sy - 18.0, (120, 132, 156), 16, 0.45)
            tip = self._wand_tip(pivot, rot)
            self._add_popup("✦", tip[0] + random.uniform(-10, 10), tip[1] - 12.0,
                            (255, 214, 110), 18, 0.35)

    def _finish_game(self):
        self.phase = "result"
        new_rec = self.score > self.best
        self._new_record = new_rec
        if new_rec:
            self.best = int(self.score)
        acc = int(round(100.0 * self.hits / max(1, self.clicks)))
        self.result_info = {
            "mode": "magic",
            "score": int(self.score),
            "hits": int(self.hits),
            "clicks": int(self.clicks),
            "missed": int(self.missed),
            "max_combo": int(self.best_combo),
            "accuracy": acc,
            "best": int(self.best),
            "win": self.score >= 35,
            "new_record": bool(new_rec),
        }
        self._hover_btn = None
        self._btn_rects = {}
        self.setCursor(Qt.ArrowCursor)

    def _step(self, dt):
        self._wave_t += dt
        if self.phase == "playing":
            self.time_left = max(0.0, self.time_left - dt)
            prog = 1.0 - self.time_left / self.DUR
            interval = lerp(0.86, 0.50, prog)
            self.spawn_acc += dt
            guard = 0
            while (self.spawn_acc >= interval and guard < 3
                   and len(self._targets) < 6 and self.time_left > 0.25):
                self.spawn_acc -= interval
                guard += 1
                self._spawn_target()
            # 靶子老化 / 漏掉
            expired = []
            for tg in self._targets:
                tg["age"] += dt
                if tg["age"] >= tg["ttl"]:
                    expired.append(tg)
            if expired:
                self._targets = [tg for tg in self._targets if tg["age"] < tg["ttl"]]
                self.combo = 0
                for tg in expired:
                    self.missed += 1
                    self._add_popup("溜走了…", tg["x"], tg["y"] - tg["r"] - 6.0,
                                    (126, 142, 168), 15, 0.5)
            if self.time_left <= 0.0:
                self._finish_game()

        if self.cast_t > 0.0:
            self.cast_t = max(0.0, self.cast_t - dt)

        # 飘字
        for pu in self._popups:
            pu["age"] += dt
            pu["y"] -= 42.0 * dt
        self._popups = [q for q in self._popups if q["age"] < q["ttl"]]

        # 粒子
        for par in self._particles:
            par["age"] += dt
            par["vy"] += par.get("grav", 0.0) * dt
            par["x"] += par["vx"] * dt
            par["y"] += par["vy"] * dt
            par["rot"] += par["vr"] * dt
        self._particles = [q for q in self._particles if q["age"] < q["ttl"]]

        # 魔法光束
        for b in self._bolts:
            b["age"] += dt
        self._bolts = [b for b in self._bolts if b["age"] < b["ttl"]]

        # 魔法棒尖的星屑
        if self.phase == "playing":
            self._spark_acc += dt
            while self._spark_acc >= 0.045:
                self._spark_acc -= 0.045
                pivot, rot, _, _ = self._wand_state()
                tx, ty = self._wand_tip(pivot, rot)
                col = random.choice([(255, 224, 120), (255, 168, 208), (158, 216, 255), (255, 255, 255)])
                self._particles.append({
                    "x": tx + random.uniform(-9, 9), "y": ty + random.uniform(-9, 9),
                    "vx": random.uniform(-18, 18), "vy": random.uniform(-34, -8),
                    "age": 0.0, "ttl": random.uniform(0.4, 0.75),
                    "size": random.uniform(3.0, 6.2), "rot": random.uniform(0, 360),
                    "vr": random.uniform(-160, 160), "color": col,
                    "grav": 0.0, "kind": "spark",
                })

    def _on_frame(self):
        if self._closing:
            return
        now = time.perf_counter()
        dt = now - getattr(self, "_last_frame", now)
        self._last_frame = now
        dt = clamp(dt, 0.0, 0.05)
        self._step(dt)
        self.update()

    # ---------------- 输入
    def _hover_at(self, pos):
        ux, uy = self._to_v(pos)
        for name, rect in self._btn_rects.items():
            if rect.contains(QPointF(ux, uy)):
                return name
        return None

    def mousePressEvent(self, e):
        if e.button() == Qt.RightButton:
            self.close_game()
            return
        if self.phase == "result":
            if e.button() == Qt.LeftButton:
                hv = self._hover_at(e.pos())
                if hv == "restart":
                    self._restart_game()
                    self.update()
                elif hv == "exit":
                    self.close_game()
            return
        if e.button() == Qt.LeftButton:
            sx, sy = self._to_scene(e.pos())
            self._click_at_scene(sx, sy)
            self.update()

    def mouseMoveEvent(self, e):
        if self.phase == "result":
            hv = self._hover_at(e.pos())
            if hv != self._hover_btn:
                self._hover_btn = hv
                self.setCursor(Qt.PointingHandCursor if hv else Qt.ArrowCursor)
                self.update()
        else:
            self.setCursor(Qt.CrossCursor)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close_game()
        elif self.phase == "result" and e.key() in (Qt.Key_R, Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self._restart_game()
            self.update()
        else:
            super().keyPressEvent(e)

    def closeEvent(self, e):
        try:
            self._timer.stop()
        except Exception:
            pass
        self.unsetCursor()
        super().closeEvent(e)

    def close_game(self):
        if self._closing:
            return
        self._closing = True
        self._timer.stop()
        self.unsetCursor()
        pet = self.pet
        info = dict(self.result_info) if self.result_info else None
        best_val = max(int(self.best), int(self.score), int(getattr(pet, "best_magic", 0) or 0))
        if info is not None:
            info["best"] = best_val
        elif best_val > 0 or self.score > 0:
            info = {"aborted": True, "mode": "magic", "best": best_val, "score": int(self.score)}
        self.close()
        try:
            self.deleteLater()
        except Exception:
            pass
        if pet is not None:
            pet._on_magic_closed(info)

    # ---------------- 绘制
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        # 全屏 alpha=1 近透明底：Windows 分层窗口才能在整个屏幕范围接收鼠标点击
        p.fillRect(self.rect(), QColor(0, 0, 0, 1))
        bx, by, s = self._layout()
        p.save()
        p.translate(bx, by)
        p.scale(s, s)
        if self.phase == "result":
            self._draw_result(p)
        else:
            z = self._scene_scale()
            self._z = z
            p.save()
            p.translate(self.CX, self.GROUND)
            p.scale(z, z)
            p.translate(-self.CX, -self.GROUND)
            self._draw_scene(p)
            p.restore()
            self._draw_hud(p)
        p.restore()
        p.end()

    def _draw_scene(self, p):
        # 肥鱼脚下淡淡的影子
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(18, 30, 52, 46))
        p.drawEllipse(QPointF(self.CX, self.GROUND + 3.0), 58.0, 9.0)

        for tg in self._targets:
            self._draw_target(p, tg)

        pivot, rot, bob, bounce = self._wand_state()
        self._wand_pivot = pivot
        self._wand_rot = rot
        self._draw_fish(p, bob, bounce)
        self._draw_wand(p, pivot, rot)
        self._draw_bolts(p)
        self._draw_particles(p)
        self._draw_popups(p)

    def _draw_fish(self, p, bob, bounce):
        pm = self._fish_pm
        if pm.isNull():
            return
        h = self.FISH_H
        w = h * pm.width() / float(pm.height() or 1)
        tilt = math.sin(self._wave_t * 1.8) * 1.6
        if self.cast_t > 0.0:
            prog = 1.0 - self.cast_t / max(0.001, self.cast_dur)
            tilt += -4.0 * self.cast_dir * math.sin(prog * math.pi)
        p.save()
        p.translate(self.CX, self.GROUND + 2.0 + bob + bounce)
        p.rotate(tilt)
        p.drawPixmap(QRectF(-w / 2.0, -h, w, h), pm, QRectF(pm.rect()))
        p.restore()

    def _draw_wand(self, p, pivot, rot):
        p.save()
        p.translate(pivot[0], pivot[1])
        p.rotate(rot)
        p.scale(self.WAND_SCALE, self.WAND_SCALE)

        # 丝带尾巴（在握把后面）
        for sgn, col in ((-1.0, (255, 150, 198)), (1.0, (126, 198, 255))):
            path = QPainterPath()
            path.moveTo(0.0, -52.0)
            path.cubicTo(sgn * 13.0, -44.0, sgn * 10.0, -30.0, sgn * 21.0 + sgn * 4.0 * math.sin(self._wave_t * 5.0), -22.0)
            path.cubicTo(sgn * 31.0, -26.0, sgn * 30.0, -39.0, sgn * 17.0, -48.0)
            path.closeSubpath()
            p.setPen(QPen(_rgba(255, 255, 255, 205), 1.4))
            p.setBrush(_rgba(col[0], col[1], col[2], 236))
            p.drawPath(path)

        # 握把
        hg = QLinearGradient(-8.0, 0.0, 8.0, 0.0)
        hg.setColorAt(0.0, _rgba(255, 198, 222, 255))
        hg.setColorAt(0.45, _rgba(255, 139, 186, 255))
        hg.setColorAt(1.0, _rgba(216, 95, 156, 255))
        p.setPen(QPen(_rgba(126, 62, 112, 175), 1.4))
        p.setBrush(QBrush(hg))
        p.drawRoundedRect(QRectF(-7.8, -60.0, 15.6, 66.0), 7.8, 7.8)
        # 握把上的白色防滑条纹
        p.setPen(QPen(_rgba(255, 255, 255, 210), 2.8))
        for yy in (-46.0, -34.0, -22.0):
            p.drawLine(QPointF(-4.4, yy), QPointF(4.4, yy - 2.2))
        # 金色柄尾
        p.setPen(QPen(_rgba(150, 96, 30, 190), 1.4))
        p.setBrush(_rgba(255, 206, 96, 255))
        p.drawEllipse(QPointF(0.0, 8.0), 6.8, 6.8)

        # 细杆
        sg = QLinearGradient(-4.5, 0.0, 4.5, 0.0)
        sg.setColorAt(0.0, _rgba(255, 252, 236, 255))
        sg.setColorAt(0.5, _rgba(255, 224, 146, 255))
        sg.setColorAt(1.0, _rgba(240, 172, 66, 255))
        p.setPen(QPen(_rgba(170, 112, 38, 170), 1.2))
        p.setBrush(QBrush(sg))
        p.drawRoundedRect(QRectF(-4.2, -104.0, 8.4, 48.0), 4.2, 4.2)
        # 握把顶部金环
        p.setPen(QPen(_rgba(160, 104, 34, 180), 1.2))
        p.setBrush(_rgba(255, 214, 112, 255))
        p.drawRoundedRect(QRectF(-9.6, -64.0, 19.2, 8.0), 4.0, 4.0)

        # 星星光晕
        st = QRadialGradient(0.0, -120.0, 44.0)
        st.setColorAt(0.0, _rgba(255, 244, 176, 190))
        st.setColorAt(0.45, _rgba(255, 212, 108, 100))
        st.setColorAt(1.0, _rgba(255, 200, 80, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(st))
        p.drawEllipse(QPointF(0.0, -120.0), 44.0, 44.0)

        # 五角星
        star = self._star_path(0.0, -120.0, 25.0, 11.0, 5, -90.0)
        g = QLinearGradient(-18.0, -142.0, 16.0, -96.0)
        g.setColorAt(0.0, _rgba(255, 250, 196, 255))
        g.setColorAt(0.5, _rgba(255, 216, 92, 255))
        g.setColorAt(1.0, _rgba(246, 160, 44, 255))
        p.setPen(QPen(_rgba(255, 255, 255, 235), 2.2))
        p.setBrush(QBrush(g))
        p.drawPath(star)
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(255, 255, 255, 185))
        p.drawEllipse(QPointF(-6.5, -127.0), 3.4, 3.4)

        # 星星周围的小闪光
        for i in range(3):
            ang = self._wave_t * (1.6 + i * 0.3) + i * 2.1
            rr = 33.0 + i * 3.0
            sx = math.cos(ang) * rr
            sy = -120.0 + math.sin(ang) * rr * 0.7
            sz = 3.2 + 1.5 * math.sin(self._wave_t * 4.0 + i)
            p.setBrush(_rgba(255, 250, 210, 220))
            p.drawPath(self._star_path(sx, sy, sz, sz * 0.28, 4, 0.0))
        p.restore()

    def _draw_target(self, p, tg):
        r0 = tg["r"]
        age = max(0.0, tg["age"])
        rem = tg["ttl"] - tg["age"]
        if rem <= 0.0:
            return
        scale = 1.0
        if age < 0.18:
            k = age / 0.18
            scale = 0.55 + 0.45 * math.sin(k * math.pi * 0.5) + 0.08 * math.sin(k * math.pi)
        alpha = 1.0
        if rem < 0.30:
            alpha = clamp(rem / 0.30, 0.0, 1.0)
            # 快消失时轻轻抖一下提醒
            scale *= 1.0 + 0.035 * math.sin(self._wave_t * 26.0)
        rad = r0 * scale * (1.0 + 0.03 * math.sin(self._wave_t * 4.6 + tg["phase"]))
        col = tg["color"]
        cr, cg, cb = col
        p.save()
        p.setOpacity(clamp(alpha, 0.0, 1.0))
        p.translate(tg["x"], tg["y"])

        # 外圈光晕
        glow = QRadialGradient(0.0, 0.0, rad * 1.65)
        glow.setColorAt(0.0, _rgba(cr, cg, cb, 120))
        glow.setColorAt(0.55, _rgba(cr, cg, cb, 56))
        glow.setColorAt(1.0, _rgba(cr, cg, cb, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(glow))
        p.drawEllipse(QPointF(0.0, 0.0), rad * 1.65, rad * 1.65)

        # 外圈旋转的魔法刻度（靶子感）
        p.save()
        p.rotate(math.degrees(self._wave_t * 0.8) + tg["phase"] * 57.0)
        p.setPen(QPen(_rgba(cr, cg, cb, 190), max(2.4, rad * 0.065)))
        p.setBrush(Qt.NoBrush)
        for k in range(4):
            p.drawArc(QRectF(-rad * 1.11, -rad * 1.11, rad * 2.22, rad * 2.22),
                      int((k * 90 + 14) * 16), int(58 * 16))
        p.restore()

        # 泡泡主体
        body = QRadialGradient(-rad * 0.32, -rad * 0.38, rad * 0.12, 0.0, 0.0, rad * 1.06)
        body.setColorAt(0.0, _rgba(255, 255, 255, 246))
        body.setColorAt(0.42, _rgba(min(255, cr + 62), min(255, cg + 62), min(255, cb + 62), 236))
        body.setColorAt(0.84, _rgba(cr, cg, cb, 226))
        body.setColorAt(1.0, _rgba(max(0, cr - 34), max(0, cg - 34), max(0, cb - 34), 242))
        p.setPen(QPen(_rgba(255, 255, 255, 238), max(2.8, rad * 0.06)))
        p.setBrush(QBrush(body))
        p.drawEllipse(QPointF(0.0, 0.0), rad * 0.86, rad * 0.86)

        # 内圈与十字刻度
        p.setPen(QPen(_rgba(255, 255, 255, 188), max(1.5, rad * 0.032)))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(0.0, 0.0), rad * 0.61, rad * 0.61)
        for ang in (0.0, 90.0, 180.0, 270.0):
            a = math.radians(ang)
            p.drawLine(QPointF(math.cos(a) * rad * 0.64, math.sin(a) * rad * 0.64),
                       QPointF(math.cos(a) * rad * 0.83, math.sin(a) * rad * 0.83))

        # 中心星星
        star = self._star_path(0.0, 0.0, rad * 0.36, rad * 0.155, 5, -90.0)
        p.setPen(QPen(_rgba(255, 255, 255, 235), max(1.4, rad * 0.035)))
        p.setBrush(_rgba(255, 255, 255, 245))
        p.drawPath(star)

        # 左上高光
        p.setPen(QPen(_rgba(255, 255, 255, 225), max(2.0, rad * 0.055)))
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(-rad * 0.68, -rad * 0.68, rad * 1.36, rad * 1.36), 105 * 16, 70 * 16)
        p.restore()

    def _draw_bolts(self, p):
        for b in self._bolts:
            k = clamp(1.0 - b["age"] / max(0.001, b["ttl"]), 0.0, 1.0)
            col = b["color"]
            x0, y0, x1, y1 = b["x0"], b["y0"], b["x1"], b["y1"]
            mx = (x0 + x1) / 2.0
            my = (y0 + y1) / 2.0 - 26.0
            path = QPainterPath()
            path.moveTo(x0, y0)
            path.quadTo(mx, my, x1, y1)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(_rgba(col[0], col[1], col[2], int(120 * k)), 9.0))
            p.drawPath(path)
            p.setPen(QPen(_rgba(255, 255, 255, int(235 * k)), 3.2))
            p.drawPath(path)
            p.setPen(Qt.NoPen)
            p.setBrush(_rgba(255, 246, 190, int(235 * k)))
            p.drawPath(self._star_path(x1, y1, 10.0 * k + 4.0, 3.0 * k + 1.2, 4, 0.0))

    def _draw_particles(self, p):
        for par in self._particles:
            a = clamp(1.0 - par["age"] / max(0.001, par["ttl"]), 0.0, 1.0)
            col = par["color"]
            p.save()
            p.translate(par["x"], par["y"])
            p.rotate(par["rot"])
            p.setPen(Qt.NoPen)
            p.setBrush(_rgba(col[0], col[1], col[2], int(238 * a)))
            p.drawPath(self._star_path(0.0, 0.0, par["size"], par["size"] * 0.30, 4, 0.0))
            p.restore()

    def _draw_popups(self, p):
        for pu in self._popups:
            a = clamp(1.0 - pu["age"] / max(0.001, pu["ttl"]), 0.0, 1.0)
            col = pu["color"]
            p.setFont(self._font(pu["size"], True))
            rect = QRectF(pu["x"] - 150.0, pu["y"] - 26.0 + 1.6, 300.0, 52.0)
            p.setPen(_rgba(255, 255, 255, int(215 * a)))
            p.drawText(rect, Qt.AlignCenter, pu["text"])
            rect = QRectF(pu["x"] - 150.0, pu["y"] - 26.0, 300.0, 52.0)
            p.setPen(_rgba(col[0], col[1], col[2], int(248 * a)))
            p.drawText(rect, Qt.AlignCenter, pu["text"])

    def _draw_hud(self, p):
        # 顶部中央计分卡
        CW, CH = 720.0, 94.0
        cx = (VW - CW) / 2.0
        cy = 12.0
        card = QPainterPath()
        card.addRoundedRect(QRectF(cx, cy, CW, CH), 22.0, 22.0)
        p.setPen(QPen(_rgba(128, 172, 230, 210), 1.8))
        p.setBrush(_rgba(252, 254, 255, 242))
        p.drawPath(card)
        p.setFont(self._font(23, True))
        p.setPen(_rgba(36, 70, 124, 255))
        p.drawText(QRectF(cx, cy + 7.0, CW, 34.0), Qt.AlignCenter,
                   "魔法棒打靶    得分 %d    连击 x%d    剩余 %.1fs" % (self.score, self.combo, self.time_left))
        p.setFont(self._font(13, True))
        p.setPen(_rgba(92, 116, 156, 245))
        p.drawText(QRectF(cx, cy + 41.0, CW, 22.0), Qt.AlignCenter,
                   "小泡泡 +3 · 中泡泡 +2 · 大泡泡 +1    左键点击击打")
        # 时间进度条
        prog = clamp(self.time_left / self.DUR, 0.0, 1.0)
        bx, by_, bw, bh = cx + 22.0, cy + CH - 15.0, CW - 44.0, 5.0
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(222, 232, 247, 255))
        p.drawRoundedRect(QRectF(bx, by_, bw, bh), 2.5, 2.5)
        bar_col = (255, 120, 110) if prog < 0.2 else ((255, 190, 80) if prog < 0.45 else (120, 176, 240))
        p.setBrush(_rgba(*bar_col, 255))
        p.drawRoundedRect(QRectF(bx, by_, max(bh, bw * prog), bh), 2.5, 2.5)

        # 左上最高分
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(16, 36, 66, 138))
        p.drawRoundedRect(QRectF(20.0, 20.0, 188.0, 38.0), 15.0, 15.0)
        p.setFont(self._font(14, True))
        p.setPen(_rgba(255, 255, 255, 240))
        p.drawText(QRectF(20.0, 20.0, 188.0, 38.0), Qt.AlignCenter, "最高分：%d 分" % self.best)

        # 右上退出提示
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(16, 36, 66, 138))
        p.drawRoundedRect(QRectF(VW - 206.0, 20.0, 186.0, 38.0), 15.0, 15.0)
        p.setFont(self._font(14, True))
        p.setPen(_rgba(255, 255, 240, 240))
        p.drawText(QRectF(VW - 206.0, 20.0, 186.0, 38.0), Qt.AlignCenter, "右键 / Esc 退出")

    def _draw_result(self, p):
        info = self.result_info or {
            "score": int(self.score), "hits": int(self.hits), "clicks": int(self.clicks),
            "missed": int(self.missed), "max_combo": int(self.best_combo),
            "accuracy": int(round(100.0 * self.hits / max(1, self.clicks))),
            "best": int(self.best), "new_record": bool(self._new_record),
        }
        cw, ch = 520.0, 392.0
        cx, cy = (VW - cw) / 2.0, (VH - ch) / 2.0
        card = QPainterPath()
        card.addRoundedRect(QRectF(cx, cy, cw, ch), 26.0, 26.0)
        p.setBrush(_rgba(250, 253, 255, 250))
        p.drawPath(card)
        pen = QPen(_rgba(120, 164, 228, 230))
        pen.setWidthF(2.2)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(card)

        score = int(info.get("score", 0))
        if score >= 55:
            title = "手眼超神！哦鲸鲸～"
        elif score >= 35:
            title = "反应好快！真厉害～"
        elif score >= 18:
            title = "手感不错，再来一局～"
        else:
            title = "热身完毕，再练练～"

        # 标题两边点缀小星星
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(255, 206, 92, 235))
        p.drawPath(self._star_path(cx + 70.0, cy + 44.0, 12.0, 5.0, 5, -90.0))
        p.drawPath(self._star_path(cx + cw - 70.0, cy + 44.0, 12.0, 5.0, 5, -90.0))
        p.setFont(self._font(29, True))
        p.setPen(_rgba(40, 66, 112, 255))
        p.drawText(QRectF(cx, cy + 22.0, cw, 46.0), Qt.AlignCenter, title)

        p.setFont(self._font(48, True))
        p.setPen(_rgba(238, 132, 44, 255))
        p.drawText(QRectF(cx, cy + 70.0, cw, 60.0), Qt.AlignCenter, "%d 分" % score)
        p.setFont(self._font(15, True))
        p.setPen(_rgba(92, 118, 158, 240))
        best_txt = "最高纪录 %d 分" % int(info.get("best", self.best))
        if info.get("new_record"):
            best_txt += "  ·  新纪录！"
        p.drawText(QRectF(cx, cy + 132.0, cw, 26.0), Qt.AlignCenter, best_txt)

        p.setFont(self._font(18, True))
        p.setPen(_rgba(58, 88, 134, 255))
        p.drawText(QRectF(cx, cy + 170.0, cw, 30.0), Qt.AlignCenter,
                   "命中 %d 次 · 命中率 %d%%" % (int(info.get("hits", 0)), int(info.get("accuracy", 0))))
        p.drawText(QRectF(cx, cy + 204.0, cw, 30.0), Qt.AlignCenter,
                   "最高连击 x%d · 漏掉 %d 个" % (int(info.get("max_combo", 0)), int(info.get("missed", 0))))
        p.setFont(self._font(13, True))
        p.setPen(_rgba(124, 144, 176, 230))
        p.drawText(QRectF(cx, cy + 250.0, cw, 24.0), Qt.AlignCenter,
                   "按 R / 回车 也可以再来一局")

        self._btn_rects = {}
        by = cy + ch - 78.0
        for name, label, x in (("restart", "再来一局", cx + 68.0), ("exit", "不玩了", cx + 280.0)):
            rect = QRectF(x, by, 172.0, 48.0)
            self._btn_rects[name] = rect
            hover = self._hover_btn == name
            p.setPen(Qt.NoPen)
            p.setBrush(_rgba(86, 150, 230, 255) if hover else _rgba(114, 170, 240, 255))
            p.drawRoundedRect(rect, 15.0, 15.0)
            p.setFont(self._font(17, True))
            p.setPen(_rgba(255, 255, 255, 255))
            p.drawText(rect, Qt.AlignCenter, label)


class BreakoutOverlay(QWidget):
    """桌面弹球打砖块：鼠标左右移动控制底部浮板，肥鱼趴在板上用尾巴把球顶回去，打掉上方小方块得分。"""

    VW, VH = 1560.0, 600.0
    FIELD_L, FIELD_R, FIELD_TOP = 238.0, 1322.0, 112.0
    PADDLE_Y, PADDLE_W, PADDLE_H = 528.0, 204.0, 20.0
    BALL_R = 12.0
    COLS, ROWS = 9, 5
    BRICK_W, BRICK_H, BRICK_GAP, BRICK_TOP = 96.0, 26.0, 9.0, 130.0
    ROW_COLORS = (
        (255, 132, 158), (255, 180, 102), (250, 214, 104),
        (122, 214, 178), (108, 180, 255),
    )
    MIN_SPEED, MAX_SPEED = 400.0, 620.0

    def __init__(self, pet):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.pet = pet
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, False)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setWindowTitle("桌面弹球打砖块")

        self._closing = False
        self._fonts = {}
        self._btn_rects = {}
        self._hover_btn = None
        self._wave_t = 0.0
        self.best = int(getattr(pet, "best_breakout", 0) or 0)
        self._fish_aspect = 1.0
        lie_name = "lie_maid.png" if getattr(pet, "skin", "maid") == "maid" else "lie_sky.png"
        pm = QPixmap(os.path.join(ASSET_DIR, "game", lie_name))
        if pm.isNull():
            pm = pet.skins[pet.skin]["pm"].get("idle") or QPixmap()
        self._fish_pm = pm
        if not pm.isNull() and pm.height() > 0:
            self._fish_aspect = pm.width() / float(pm.height())

        self._particles = []
        self._popups = []
        self._trail = []
        self._bricks = []
        self._z = 1.0
        self.paddle_x = self.VW / 2.0
        self.ball = {"x": self.paddle_x, "y": self.PADDLE_Y - self.BALL_R, "vx": 0.0, "vy": 0.0, "stuck": True}
        self.serve_t = 0.65
        self.tail_t = 0.0
        self.tail_hit_x = self.paddle_x
        self.tail_side = 1
        self.hit_flash = 0.0
        self.shake = 0.0
        self.elapsed = 0.0

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._on_frame)
        self._timer.start(16)
        self._restart_game()

    # ---------------- 基础工具
    def _font(self, px, bold=False):
        key = (int(px), bool(bold))
        f = self._fonts.get(key)
        if f is None:
            f = QFont("Microsoft YaHei")
            f.setPixelSize(int(px))
            f.setBold(bool(bold))
            self._fonts[key] = f
        return f

    def _layout(self):
        W, H = max(1, self.width()), max(1, self.height())
        s = min((W - 48.0) / self.VW, (H - 48.0) / self.VH)
        s = max(0.4, s)
        bx = (W - self.VW * s) / 2.0
        by = (H - self.VH * s) / 2.0
        return bx, by, s

    def _to_v(self, pos):
        bx, by, s = self._layout()
        return (pos.x() - bx) / s, (pos.y() - by) / s

    def _scene_scale(self):
        _, _, s = self._layout()
        target = float(getattr(self.pet, "disp_h", BASE_H) or BASE_H)
        return clamp(target / (150.0 * max(0.2, s)), 0.60, 1.20)

    @staticmethod
    def _star_path(cx, cy, outer, inner, points=5, rot=-90.0):
        path = QPainterPath()
        n = points * 2
        for i in range(n):
            ang = math.radians(rot + i * 360.0 / n)
            r = outer if i % 2 == 0 else inner
            x = cx + math.cos(ang) * r
            y = cy + math.sin(ang) * r
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
        path.closeSubpath()
        return path

    def _add_popup(self, text, x, y, color=(240, 150, 40), size=20, ttl=0.55):
        self._popups.append({"text": text, "x": x, "y": y, "color": color,
                             "size": size, "ttl": ttl, "age": 0.0})

    def _burst(self, x, y, color, n=8, shards=True):
        for _ in range(n):
            ang = random.uniform(0, math.tau)
            sp = random.uniform(60, 240)
            c = color if random.random() < 0.65 else random.choice([
                (255, 238, 170), (255, 255, 255), (255, 176, 214), (150, 214, 255),
            ])
            self._particles.append({
                "x": x, "y": y,
                "vx": math.cos(ang) * sp,
                "vy": math.sin(ang) * sp - 60.0,
                "age": 0.0, "ttl": random.uniform(0.32, 0.62),
                "size": random.uniform(6.0, 11.0) if shards else random.uniform(4.0, 7.0),
                "rot": random.uniform(0, 360),
                "vr": random.uniform(-520, 520) if shards else random.uniform(-180, 180),
                "color": c, "grav": 520.0 if shards else 200.0,
                "kind": "shard" if shards else "dot",
            })

    # ---------------- 对局流程
    def _make_bricks(self):
        self._bricks = []
        total_w = self.COLS * self.BRICK_W + (self.COLS - 1) * self.BRICK_GAP
        start_x = (self.VW - total_w) / 2.0
        off = random.randrange(len(self.ROW_COLORS))
        palette = self.ROW_COLORS[off:] + self.ROW_COLORS[:off]
        for r in range(self.ROWS):
            col = palette[r % len(palette)]
            for c in range(self.COLS):
                self._bricks.append({
                    "x": start_x + c * (self.BRICK_W + self.BRICK_GAP),
                    "y": self.BRICK_TOP + r * (self.BRICK_H + self.BRICK_GAP),
                    "w": self.BRICK_W, "h": self.BRICK_H,
                    "row": r, "col": c, "color": col, "alive": True,
                })
        self.total_bricks = len(self._bricks)

    def _restart_game(self):
        self.score = 0
        self.broken = 0
        self.lives = 3
        self.elapsed = 0.0
        self.phase = "playing"
        self.result_info = None
        self._new_record = False
        self._particles = []
        self._popups = []
        self._trail = []
        self.tail_t = 0.0
        self.hit_flash = 0.0
        self.shake = 0.0
        self._hover_btn = None
        self._btn_rects = {}
        self.paddle_x = self.VW / 2.0
        self._make_bricks()
        self.ball = {"x": self.paddle_x, "y": self.PADDLE_Y - self.BALL_R - 1.0,
                     "vx": 0.0, "vy": 0.0, "stuck": True}
        self.serve_t = 0.65
        self._update_paddle_from_cursor()
        self.ball["x"] = self.paddle_x
        self.setCursor(Qt.BlankCursor)

    def _set_paddle_virtual(self, ux):
        self.paddle_x = clamp(ux, self.FIELD_L + self.PADDLE_W / 2.0 + 4.0,
                              self.FIELD_R - self.PADDLE_W / 2.0 - 4.0)

    def _update_paddle_from_cursor(self):
        try:
            lp = self.mapFromGlobal(QCursor.pos())
            ux, _ = self._to_v(QPointF(lp.x(), lp.y()))
            self._set_paddle_virtual(ux)
        except Exception:
            pass

    def _launch_ball(self):
        if self.phase != "playing" or not self.ball.get("stuck"):
            return
        b = self.ball
        b["stuck"] = False
        ang = math.radians(random.uniform(-32.0, 32.0))
        sp = 430.0
        b["vx"] = sp * math.sin(ang)
        b["vy"] = -sp * math.cos(ang)
        self._add_popup("发球！", self.paddle_x, self.PADDLE_Y - 96.0, (70, 132, 214), 18, 0.48)

    def _normalize_ball(self):
        b = self.ball
        sp = clamp(math.hypot(b["vx"], b["vy"]), self.MIN_SPEED, self.MAX_SPEED)
        if sp < 1e-3:
            return
        vx, vy = b["vx"] / sp, b["vy"] / sp
        if abs(vy) < 0.32:
            vy = 0.32 if vy >= 0 else -0.32
            vx = (1.0 if vx >= 0 else -1.0) * math.sqrt(max(0.0, 1.0 - vy * vy))
            n = math.hypot(vx, vy) or 1.0
            vx, vy = vx / n, vy / n
        b["vx"] = vx * sp
        b["vy"] = vy * sp

    def _find_brick_hit(self, x, y, r):
        for br in self._bricks:
            if not br["alive"]:
                continue
            cx = clamp(x, br["x"], br["x"] + br["w"])
            cy = clamp(y, br["y"], br["y"] + br["h"])
            dx = x - cx
            dy = y - cy
            if dx * dx + dy * dy <= r * r:
                return br
        return None

    def _break_brick(self, br, x, y):
        br["alive"] = False
        self.broken += 1
        self.score += 10
        cx = br["x"] + br["w"] / 2.0
        cy = br["y"] + br["h"] / 2.0
        self._add_popup("+10", cx, cy - 4.0, (245, 138, 36), 20, 0.5)
        self._burst(x, y, br["color"], 8, shards=True)
        self.hit_flash = 0.10

    def _on_tail_bounce(self, hit_x):
        self.tail_t = 0.26
        self.tail_hit_x = hit_x
        self.tail_side = 1 if hit_x >= self.paddle_x else -1
        self.hit_flash = 0.16
        self._add_popup("啪！", hit_x, self.PADDLE_Y - 32.0, (245, 150, 52), 18, 0.34)
        self._burst(hit_x, self.PADDLE_Y - 2.0, (255, 230, 150), 5, shards=False)

    def _lost_ball(self):
        if self.phase != "playing":
            return
        self.lives -= 1
        bx = self.ball["x"]
        self.shake = 6.0
        self._burst(bx, self.VH - 44.0, (150, 190, 255), 10, shards=False)
        if self.lives <= 0:
            self._add_popup("球掉光啦…", bx, self.VH - 86.0, (226, 88, 96), 24, 0.8)
            self._finish_game(False)
            return
        self._add_popup("球掉啦…还剩 %d 颗球" % self.lives, bx, self.VH - 86.0, (226, 88, 96), 22, 0.9)
        b = self.ball
        b["stuck"] = True
        b["vx"] = 0.0
        b["vy"] = 0.0
        b["x"] = self.paddle_x
        b["y"] = self.PADDLE_Y - self.BALL_R - 1.0
        self.serve_t = 0.85

    def _finish_game(self, win):
        if self.phase == "result":
            return
        bonus = 0
        if win:
            bonus = 100
            self.score += bonus
        new_rec = self.score > self.best
        self._new_record = new_rec
        if new_rec:
            self.best = int(self.score)
        self.result_info = {
            "mode": "breakout",
            "score": int(self.score),
            "broken": int(self.broken),
            "total": int(self.total_bricks),
            "lives": int(self.lives),
            "time": float(self.elapsed),
            "win": bool(win),
            "bonus": int(bonus),
            "best": int(self.best),
            "new_record": bool(new_rec),
        }
        self.phase = "result"
        self._hover_btn = None
        self._btn_rects = {}
        self.setCursor(Qt.ArrowCursor)

    def _physics(self, h):
        b = self.ball
        r = self.BALL_R
        nx = b["x"] + b["vx"] * h
        if nx - r < self.FIELD_L:
            nx = self.FIELD_L + r
            b["vx"] = abs(b["vx"])
            self.hit_flash = 0.06
        elif nx + r > self.FIELD_R:
            nx = self.FIELD_R - r
            b["vx"] = -abs(b["vx"])
            self.hit_flash = 0.06
        ny = b["y"] + b["vy"] * h
        if ny - r < self.FIELD_TOP:
            ny = self.FIELD_TOP + r
            b["vy"] = abs(b["vy"])
            self.hit_flash = 0.06
        b["x"] = nx
        b["y"] = ny

        br = self._find_brick_hit(nx, ny, r)
        if br is not None:
            bcx = br["x"] + br["w"] / 2.0
            bcy = br["y"] + br["h"] / 2.0
            ox = (br["w"] / 2.0 + r) - abs(nx - bcx)
            oy = (br["h"] / 2.0 + r) - abs(ny - bcy)
            if ox < oy:
                if nx < bcx:
                    b["x"] = br["x"] - r - 0.5
                else:
                    b["x"] = br["x"] + br["w"] + r + 0.5
                b["vx"] = -b["vx"]
            else:
                if ny < bcy:
                    b["y"] = br["y"] - r - 0.5
                else:
                    b["y"] = br["y"] + br["h"] + r + 0.5
                b["vy"] = -b["vy"]
            sp = min(self.MAX_SPEED, max(self.MIN_SPEED, math.hypot(b["vx"], b["vy"]) * 1.012))
            cur = math.hypot(b["vx"], b["vy"]) or 1.0
            b["vx"] = b["vx"] / cur * sp
            b["vy"] = b["vy"] / cur * sp
            self._break_brick(br, br["x"] + br["w"] / 2.0, br["y"] + br["h"] / 2.0)
            self._normalize_ball()
            if self.broken >= self.total_bricks:
                self._finish_game(True)
            return

        if b["vy"] > 0.0 and b["y"] + r >= self.PADDLE_Y and b["y"] - r <= self.PADDLE_Y + 30.0:
            if abs(b["x"] - self.paddle_x) <= self.PADDLE_W / 2.0 + r * 0.85:
                rel = clamp((b["x"] - self.paddle_x) / (self.PADDLE_W / 2.0), -1.0, 1.0)
                if abs(rel) < 0.06:
                    rel = random.uniform(-0.14, 0.14)
                sp = clamp(math.hypot(b["vx"], b["vy"]) * 1.015, self.MIN_SPEED, self.MAX_SPEED)
                ang = rel * math.radians(58.0)
                b["vx"] = sp * math.sin(ang)
                b["vy"] = -sp * math.cos(ang)
                b["y"] = self.PADDLE_Y - r - 0.5
                self._on_tail_bounce(b["x"])
                self._normalize_ball()
                return

        if b["y"] - r > self.VH + 10.0:
            self._lost_ball()

    def _step(self, dt):
        self._wave_t += dt
        if self.tail_t > 0.0:
            self.tail_t = max(0.0, self.tail_t - dt)
        if self.hit_flash > 0.0:
            self.hit_flash = max(0.0, self.hit_flash - dt)
        if self.shake > 0.0:
            self.shake = max(0.0, self.shake - 40.0 * dt)

        for pu in self._popups:
            pu["age"] += dt
            pu["y"] -= 40.0 * dt
        self._popups = [q for q in self._popups if q["age"] < q["ttl"]]

        for par in self._particles:
            par["age"] += dt
            par["vy"] += par.get("grav", 0.0) * dt
            par["x"] += par["vx"] * dt
            par["y"] += par["vy"] * dt
            par["rot"] += par["vr"] * dt
        self._particles = [q for q in self._particles if q["age"] < q["ttl"]]

        for tr in self._trail:
            tr["age"] += dt
        self._trail = [q for q in self._trail if q["age"] < 0.22]

        if self.phase != "playing":
            return
        self.elapsed += dt
        self._update_paddle_from_cursor()
        b = self.ball
        if b.get("stuck"):
            b["x"] = self.paddle_x
            b["y"] = self.PADDLE_Y - self.BALL_R - 1.0
            self.serve_t -= dt
            if self.serve_t <= 0.0:
                self._launch_ball()
            return
        steps = max(1, int(math.ceil(max(0.0, dt) / 0.006)))
        h = max(0.0, dt) / steps
        for _ in range(steps):
            if self.phase != "playing":
                break
            self._physics(h)
        if self.phase == "playing":
            self._trail.append({"x": b["x"], "y": b["y"], "age": 0.0})
            if len(self._trail) > 26:
                self._trail = self._trail[-26:]

    def _on_frame(self):
        if self._closing:
            return
        now = time.perf_counter()
        dt = now - getattr(self, "_last_frame", now)
        self._last_frame = now
        dt = clamp(dt, 0.0, 0.05)
        self._step(dt)
        self.update()

    # ---------------- 输入
    def _hover_at(self, pos):
        ux, uy = self._to_v(pos)
        for name, rect in self._btn_rects.items():
            if rect.contains(QPointF(ux, uy)):
                return name
        return None

    def mousePressEvent(self, e):
        if e.button() == Qt.RightButton:
            self.close_game()
            return
        if self.phase == "result":
            if e.button() == Qt.LeftButton:
                hv = self._hover_at(e.pos())
                if hv == "restart":
                    self._restart_game()
                    self.update()
                elif hv == "exit":
                    self.close_game()
            return
        if e.button() == Qt.LeftButton:
            if self.ball.get("stuck"):
                self._launch_ball()
            self.update()

    def mouseMoveEvent(self, e):
        if self.phase == "result":
            hv = self._hover_at(e.pos())
            if hv != self._hover_btn:
                self._hover_btn = hv
                self.setCursor(Qt.PointingHandCursor if hv else Qt.ArrowCursor)
                self.update()
        else:
            ux, _ = self._to_v(e.pos())
            self._set_paddle_virtual(ux)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close_game()
        elif self.phase == "result":
            if e.key() in (Qt.Key_R, Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
                self._restart_game()
                self.update()
        else:
            if e.key() == Qt.Key_Space and self.ball.get("stuck"):
                self._launch_ball()
            elif e.key() == Qt.Key_R:
                self._restart_game()
                self.update()
            else:
                super().keyPressEvent(e)

    def closeEvent(self, e):
        try:
            self._timer.stop()
        except Exception:
            pass
        self.unsetCursor()
        super().closeEvent(e)

    def close_game(self):
        if self._closing:
            return
        self._closing = True
        self._timer.stop()
        self.unsetCursor()
        pet = self.pet
        info = dict(self.result_info) if self.result_info else None
        best_val = max(int(self.best), int(self.score), int(getattr(pet, "best_breakout", 0) or 0))
        if info is not None:
            info["best"] = best_val
        elif best_val > 0 or self.score > 0:
            info = {"aborted": True, "mode": "breakout", "best": best_val, "score": int(self.score)}
        self.close()
        try:
            self.deleteLater()
        except Exception:
            pass
        if pet is not None:
            pet._on_breakout_closed(info)

    # ---------------- 绘制
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        p.fillRect(self.rect(), QColor(0, 0, 0, 1))
        bx, by, s = self._layout()
        p.save()
        p.translate(bx, by)
        p.scale(s, s)
        if self.phase == "result":
            self._draw_result(p)
        else:
            dx = dy = 0.0
            if self.shake > 0.3:
                dx = random.uniform(-1.0, 1.0) * self.shake * 0.5
                dy = random.uniform(-1.0, 1.0) * self.shake * 0.5
            p.save()
            p.translate(dx, dy)
            self._draw_scene(p)
            p.restore()
            self._draw_hud(p)
        p.restore()
        p.end()

    def _draw_scene(self, p):
        # 两侧/顶部玻璃护栏
        rail_w = 9.0
        rail_h = self.PADDLE_Y + 34.0 - (self.FIELD_TOP - 4.0)
        for x in (self.FIELD_L - rail_w, self.FIELD_R):
            g = QLinearGradient(x, 0.0, x + rail_w, 0.0)
            g.setColorAt(0.0, _rgba(132, 190, 255, 105))
            g.setColorAt(0.5, _rgba(88, 148, 236, 190))
            g.setColorAt(1.0, _rgba(132, 190, 255, 105))
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(g))
            p.drawRoundedRect(QRectF(x, self.FIELD_TOP - 4.0, rail_w, rail_h), 4.5, 4.5)
        tg = QLinearGradient(0.0, self.FIELD_TOP - 8.0, 0.0, self.FIELD_TOP + 1.0)
        tg.setColorAt(0.0, _rgba(132, 190, 255, 100))
        tg.setColorAt(0.5, _rgba(88, 148, 236, 185))
        tg.setColorAt(1.0, _rgba(132, 190, 255, 90))
        p.setBrush(QBrush(tg))
        p.drawRoundedRect(QRectF(self.FIELD_L - rail_w, self.FIELD_TOP - 8.0,
                                 self.FIELD_R - self.FIELD_L + rail_w * 2.0, rail_w), 4.5, 4.5)

        # 砖块
        for br in self._bricks:
            if not br["alive"]:
                continue
            x, y, w, h = br["x"], br["y"], br["w"], br["h"]
            cr, cg, cb = br["color"]
            g = QLinearGradient(x, y, x, y + h)
            g.setColorAt(0.0, _rgba(min(255, cr + 58), min(255, cg + 58), min(255, cb + 58), 252))
            g.setColorAt(0.45, _rgba(cr, cg, cb, 250))
            g.setColorAt(1.0, _rgba(max(0, cr - 28), max(0, cg - 28), max(0, cb - 28), 250))
            p.setPen(QPen(_rgba(255, 255, 255, 228), 1.8))
            p.setBrush(QBrush(g))
            p.drawRoundedRect(QRectF(x, y, w, h), 9.0, 9.0)
            p.setPen(QPen(_rgba(255, 255, 255, 135), 1.5))
            p.drawLine(QPointF(x + 12.0, y + 6.5), QPointF(x + w - 26.0, y + 6.5))
            p.setPen(Qt.NoPen)
            p.setBrush(_rgba(255, 255, 255, 175))
            p.drawEllipse(QPointF(x + w - 17.0, y + h / 2.0), 4.0, 4.0)

        # 浮板与肥鱼
        self._draw_paddle_and_fish(p)

        # 球拖尾 + 球
        for tr in self._trail:
            t = clamp(1.0 - tr["age"] / 0.22, 0.0, 1.0)
            p.setPen(Qt.NoPen)
            p.setBrush(_rgba(186, 224, 255, int(105 * t)))
            rr = self.BALL_R * (0.35 + 0.55 * t)
            p.drawEllipse(QPointF(tr["x"], tr["y"]), rr, rr)
        b = self.ball
        br_ = self.BALL_R
        glow = QRadialGradient(b["x"], b["y"], br_ * 3.0)
        glow.setColorAt(0.0, _rgba(255, 220, 130, 170))
        glow.setColorAt(0.55, _rgba(255, 184, 110, 62))
        glow.setColorAt(1.0, _rgba(255, 170, 90, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(glow))
        p.drawEllipse(QPointF(b["x"], b["y"]), br_ * 3.0, br_ * 3.0)
        body = QRadialGradient(b["x"] - br_ * 0.34, b["y"] - br_ * 0.38, br_ * 0.18,
                               b["x"], b["y"], br_ * 1.05)
        body.setColorAt(0.0, _rgba(255, 255, 255, 255))
        body.setColorAt(0.45, _rgba(255, 232, 170, 252))
        body.setColorAt(0.86, _rgba(255, 168, 96, 250))
        body.setColorAt(1.0, _rgba(236, 116, 80, 250))
        p.setPen(QPen(_rgba(255, 255, 255, 240), 2.2))
        p.setBrush(QBrush(body))
        p.drawEllipse(QPointF(b["x"], b["y"]), br_, br_)
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(255, 255, 255, 205))
        p.drawEllipse(QPointF(b["x"] - br_ * 0.32, b["y"] - br_ * 0.36), br_ * 0.26, br_ * 0.26)

        self._draw_particles(p)
        self._draw_popups(p)

    def _draw_paddle_and_fish(self, p):
        px = self.paddle_x
        W, H = self.PADDLE_W, self.PADDLE_H
        z = self._scene_scale()
        self._z = z
        # 浮板下方柔和阴影
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(20, 30, 55, 40))
        p.drawEllipse(QPointF(px, self.PADDLE_Y + 27.0), W * 0.46, 10.0)
        # 浮板
        g = QLinearGradient(0.0, self.PADDLE_Y, 0.0, self.PADDLE_Y + H)
        g.setColorAt(0.0, _rgba(255, 250, 236, 255))
        g.setColorAt(0.55, _rgba(247, 224, 186, 255))
        g.setColorAt(1.0, _rgba(230, 194, 146, 255))
        p.setPen(QPen(_rgba(156, 110, 70, 215), 2.0))
        p.setBrush(QBrush(g))
        p.drawRoundedRect(QRectF(px - W / 2.0, self.PADDLE_Y, W, H), 10.0, 10.0)
        p.setPen(QPen(_rgba(255, 255, 255, 190), 2.4))
        p.drawLine(QPointF(px - W / 2.0 + 24.0, self.PADDLE_Y + 5.4),
                   QPointF(px + W / 2.0 - 24.0, self.PADDLE_Y + 5.4))
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(255, 206, 92, 235))
        p.drawPath(self._star_path(px - W / 2.0 + 15.0, self.PADDLE_Y + 10.0, 5.0, 2.2, 5, -90.0))
        p.drawPath(self._star_path(px + W / 2.0 - 15.0, self.PADDLE_Y + 10.0, 5.0, 2.2, 5, -90.0))

        # 肥鱼趴在浮板上
        if not self._fish_pm.isNull():
            fh = 82.0 * z
            fw = fh * self._fish_aspect
            bob = math.sin(self._wave_t * 2.6) * 2.0
            tilt = 0.0
            if self.tail_t > 0.0:
                prog = 1.0 - self.tail_t / 0.26
                s = math.sin(prog * math.pi)
                bob -= 4.0 * s
                tilt = 6.5 * self.tail_side * s
            p.save()
            p.translate(px, self.PADDLE_Y + 5.0 + bob)
            p.rotate(tilt)
            p.drawPixmap(QRectF(-fw / 2.0, -fh, fw, fh), self._fish_pm, QRectF(self._fish_pm.rect()))
            p.restore()

        # 尾巴顶球的一道弧形光
        if self.tail_t > 0.0:
            prog = 1.0 - self.tail_t / 0.26
            a = clamp(math.sin(prog * math.pi), 0.0, 1.0)
            side = self.tail_side
            x0 = px + side * 20.0
            y0 = self.PADDLE_Y - 30.0
            x1 = self.tail_hit_x
            y1 = self.PADDLE_Y - 3.0
            path = QPainterPath()
            path.moveTo(x0, y0)
            path.quadTo((x0 + x1) / 2.0 + side * 26.0, y0 - 38.0, x1, y1)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(_rgba(255, 232, 160, int(185 * a)), 9.0, Qt.SolidLine, Qt.RoundCap))
            p.drawPath(path)
            p.setPen(QPen(_rgba(255, 255, 255, int(235 * a)), 3.6, Qt.SolidLine, Qt.RoundCap))
            p.drawPath(path)
            p.setPen(Qt.NoPen)
            p.setBrush(_rgba(255, 248, 200, int(240 * a)))
            p.drawPath(self._star_path(x1, y1 - 10.0, 11.0 * a + 3.0, 4.0 * a + 1.0, 4, 0.0))

    def _draw_particles(self, p):
        for par in self._particles:
            a = clamp(1.0 - par["age"] / max(0.001, par["ttl"]), 0.0, 1.0)
            col = par["color"]
            p.save()
            p.translate(par["x"], par["y"])
            p.rotate(par["rot"])
            p.setPen(Qt.NoPen)
            p.setBrush(_rgba(col[0], col[1], col[2], int(238 * a)))
            s = par["size"]
            if par.get("kind") == "shard":
                p.drawRoundedRect(QRectF(-s * 0.5, -s * 0.32, s, s * 0.64), 2.0, 2.0)
            else:
                p.drawEllipse(QPointF(0.0, 0.0), s * 0.5, s * 0.5)
            p.restore()

    def _draw_popups(self, p):
        for pu in self._popups:
            a = clamp(1.0 - pu["age"] / max(0.001, pu["ttl"]), 0.0, 1.0)
            col = pu["color"]
            p.setFont(self._font(pu["size"], True))
            r1 = QRectF(pu["x"] - 190.0, pu["y"] - 24.0 + 1.5, 380.0, 48.0)
            p.setPen(_rgba(255, 255, 255, int(215 * a)))
            p.drawText(r1, Qt.AlignCenter, pu["text"])
            r2 = QRectF(pu["x"] - 190.0, pu["y"] - 24.0, 380.0, 48.0)
            p.setPen(_rgba(col[0], col[1], col[2], int(248 * a)))
            p.drawText(r2, Qt.AlignCenter, pu["text"])

    def _draw_hud(self, p):
        CW, CH = 760.0, 88.0
        cx = (self.VW - CW) / 2.0
        cy = 12.0
        card = QPainterPath()
        card.addRoundedRect(QRectF(cx, cy, CW, CH), 22.0, 22.0)
        p.setPen(QPen(_rgba(128, 172, 230, 210), 1.8))
        p.setBrush(_rgba(252, 254, 255, 242))
        p.drawPath(card)
        hearts = "♥" * max(0, self.lives) + "♡" * max(0, 3 - self.lives)
        p.setFont(self._font(23, True))
        p.setPen(_rgba(36, 70, 124, 255))
        p.drawText(QRectF(cx, cy + 8.0, CW, 34.0), Qt.AlignCenter,
                   "桌面弹球打砖块    得分 %d    剩 %d 块    生命 %s" % (
                       self.score, max(0, self.total_bricks - self.broken), hearts))
        p.setFont(self._font(13, True))
        p.setPen(_rgba(92, 116, 156, 245))
        p.drawText(QRectF(cx, cy + 42.0, CW, 22.0), Qt.AlignCenter,
                   "移动鼠标控制挡板 · 肥鱼用尾巴把球顶回去 · 清空全部砖块再 +100 分")

        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(16, 36, 66, 138))
        p.drawRoundedRect(QRectF(20.0, 20.0, 196.0, 38.0), 15.0, 15.0)
        p.setFont(self._font(14, True))
        p.setPen(_rgba(255, 255, 255, 240))
        p.drawText(QRectF(20.0, 20.0, 196.0, 38.0), Qt.AlignCenter, "最高分：%d 分" % self.best)

        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(16, 36, 66, 138))
        p.drawRoundedRect(QRectF(self.VW - 206.0, 20.0, 186.0, 38.0), 15.0, 15.0)
        p.setFont(self._font(14, True))
        p.setPen(_rgba(255, 255, 240, 240))
        p.drawText(QRectF(self.VW - 206.0, 20.0, 186.0, 38.0), Qt.AlignCenter, "右键 / Esc 退出")

        hint = "左右移动鼠标控制挡板 · 左键提前发球 · 按 R 重开"
        f = self._font(14, True)
        fm = QFontMetrics(f)
        tw = fm.horizontalAdvance(hint) + 40.0
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(16, 36, 66, 140))
        p.drawRoundedRect(QRectF(self.VW / 2.0 - tw / 2.0, self.VH - 34.0, tw, 28.0), 14.0, 14.0)
        p.setFont(f)
        p.setPen(_rgba(255, 255, 255, 240))
        p.drawText(QRectF(self.VW / 2.0 - tw / 2.0, self.VH - 34.0, tw, 28.0), Qt.AlignCenter, hint)

    def _draw_result(self, p):
        info = self.result_info or {
            "score": int(self.score), "broken": int(self.broken), "total": int(self.total_bricks),
            "lives": int(self.lives), "time": float(self.elapsed), "win": False,
            "best": int(self.best), "new_record": bool(self._new_record),
        }
        cw, ch = 520.0, 392.0
        cx, cy = (self.VW - cw) / 2.0, (self.VH - ch) / 2.0
        card = QPainterPath()
        card.addRoundedRect(QRectF(cx, cy, cw, ch), 26.0, 26.0)
        p.setBrush(_rgba(250, 253, 255, 250))
        p.drawPath(card)
        pen = QPen(_rgba(120, 164, 228, 230))
        pen.setWidthF(2.2)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(card)

        win = bool(info.get("win"))
        title = "全清啦！尾巴好灵活～" if win else "球掉光啦～再来一局"
        p.setFont(self._font(28, True))
        p.setPen(_rgba(40, 66, 112, 255))
        p.drawText(QRectF(cx, cy + 22.0, cw, 46.0), Qt.AlignCenter, title)

        p.setFont(self._font(48, True))
        p.setPen(_rgba(238, 132, 44, 255))
        p.drawText(QRectF(cx, cy + 72.0, cw, 60.0), Qt.AlignCenter, "%d 分" % int(info.get("score", 0)))
        p.setFont(self._font(15, True))
        p.setPen(_rgba(92, 118, 158, 240))
        best_txt = "最高纪录 %d 分" % int(info.get("best", self.best))
        if info.get("new_record"):
            best_txt += "  ·  新纪录！"
        p.drawText(QRectF(cx, cy + 134.0, cw, 26.0), Qt.AlignCenter, best_txt)

        p.setFont(self._font(18, True))
        p.setPen(_rgba(58, 88, 134, 255))
        p.drawText(QRectF(cx, cy + 172.0, cw, 30.0), Qt.AlignCenter,
                   "打掉砖块 %d / %d · 用时 %.1fs" % (
                       int(info.get("broken", 0)), int(info.get("total", 45)), float(info.get("time", 0.0))))
        second = "清空奖励 +100 分 · 完美！" if win else "清空全部砖块还有 +100 分奖励"
        p.drawText(QRectF(cx, cy + 206.0, cw, 30.0), Qt.AlignCenter, second)
        p.setFont(self._font(13, True))
        p.setPen(_rgba(124, 144, 176, 230))
        p.drawText(QRectF(cx, cy + 250.0, cw, 24.0), Qt.AlignCenter,
                   "按 R / 回车 也可以再来一局")

        self._btn_rects = {}
        by = cy + ch - 78.0
        for name, label, x in (("restart", "再来一局", cx + 68.0), ("exit", "不玩了", cx + 280.0)):
            rect = QRectF(x, by, 172.0, 48.0)
            self._btn_rects[name] = rect
            hover = self._hover_btn == name
            p.setPen(Qt.NoPen)
            p.setBrush(_rgba(86, 150, 230, 255) if hover else _rgba(114, 170, 240, 255))
            p.drawRoundedRect(rect, 15.0, 15.0)
            p.setFont(self._font(17, True))
            p.setPen(_rgba(255, 255, 255, 255))
            p.drawText(rect, Qt.AlignCenter, label)


class WhackGameOverlay(QWidget):
    """打地鼠（肥鱼版）：肥鱼从 3×3 的草洞里探头，玩家移动鼠标挥小锤子、左键敲下去；金色肥鱼 +3。"""

    VW, VH = 1560.0, 600.0
    DUR = 30.0
    HOLE_XS = (360.0, 780.0, 1200.0)
    HOLE_YS = (256.0, 378.0, 500.0)
    HOLE_RX, HOLE_RY = 96.0, 28.0
    FISH_H = 118.0

    def __init__(self, pet):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.pet = pet
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, False)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setWindowTitle("打地鼠（肥鱼版）")

        self._closing = False
        self._fonts = {}
        self._btn_rects = {}
        self._hover_btn = None
        self._wave_t = 0.0
        self.best = int(getattr(pet, "best_whack", 0) or 0)
        self._pms = pet.skins[pet.skin]["pm"]
        self._angry_pm = self._pms.get("angry") or self._pms.get("idle") or QPixmap()
        self._pm_cache = {}
        self._normal_poses = [k for k in ("idle", "pat") if k in self._pms and not self._pms[k].isNull()]
        if not self._normal_poses:
            self._normal_poses = ["idle"]
        self._cursor_v = [self.VW / 2.0, 330.0]
        self._holes = []
        self._particles = []
        self._popups = []
        self._last_hole = None
        self.swing_dur = 0.17
        self.swing_t = 0.0
        self.impact_t = 0.0
        self.impact_pos = (self.VW / 2.0, 330.0)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._on_frame)
        self._timer.start(16)
        self._restart_game()

    # ---------------- 基础工具
    def _font(self, px, bold=False):
        key = (int(px), bool(bold))
        f = self._fonts.get(key)
        if f is None:
            f = QFont("Microsoft YaHei")
            f.setPixelSize(int(px))
            f.setBold(bool(bold))
            self._fonts[key] = f
        return f

    def _layout(self):
        W, H = max(1, self.width()), max(1, self.height())
        s = min((W - 48.0) / self.VW, (H - 48.0) / self.VH)
        s = max(0.4, s)
        bx = (W - self.VW * s) / 2.0
        by = (H - self.VH * s) / 2.0
        return bx, by, s

    def _to_v(self, pos):
        bx, by, s = self._layout()
        return (pos.x() - bx) / s, (pos.y() - by) / s

    def _scene_scale(self):
        _, _, s = self._layout()
        target = float(getattr(self.pet, "disp_h", BASE_H) or BASE_H)
        return clamp(target / (150.0 * max(0.2, s)), 0.62, 1.15)

    @staticmethod
    def _star_path(cx, cy, outer, inner, points=5, rot=-90.0):
        path = QPainterPath()
        n = points * 2
        for i in range(n):
            ang = math.radians(rot + i * 360.0 / n)
            r = outer if i % 2 == 0 else inner
            x = cx + math.cos(ang) * r
            y = cy + math.sin(ang) * r
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
            path.closeSubpath()
        return path

    def _add_popup(self, text, x, y, color=(240, 150, 40), size=22, ttl=0.6):
        self._popups.append({"text": text, "x": x, "y": y, "color": color,
                             "size": size, "ttl": ttl, "age": 0.0})

    def _burst(self, x, y, color, n=10, star=True):
        for _ in range(n):
            ang = random.uniform(0, math.tau)
            sp = random.uniform(70, 260)
            c = color if random.random() < 0.6 else random.choice([
                (255, 238, 170), (255, 255, 255), (255, 176, 214), (150, 214, 255),
            ])
            self._particles.append({
                "x": x, "y": y,
                "vx": math.cos(ang) * sp,
                "vy": math.sin(ang) * sp - 60.0,
                "age": 0.0, "ttl": random.uniform(0.34, 0.68),
                "size": random.uniform(5.0, 9.5),
                "rot": random.uniform(0, 360),
                "vr": random.uniform(-360, 360),
                "color": c, "grav": 260.0,
                "kind": "star" if star else "dust",
            })

    # ---------------- 对局流程
    def _make_holes(self):
        self._holes = []
        for y in self.HOLE_YS:
            for x in self.HOLE_XS:
                self._holes.append({"x": float(x), "y": float(y), "fish": None,
                                    "seed": random.random()})

    def _restart_game(self):
        self.score = 0
        self.hits = 0
        self.clicks = 0
        self.empty_clicks = 0
        self.missed = 0
        self.combo = 0
        self.best_combo = 0
        self.time_left = self.DUR
        self.spawn_acc = 0.0
        self.phase = "playing"
        self.result_info = None
        self._new_record = False
        self._pm_cache = {}
        self._last_hole = None
        self._particles = []
        self._popups = []
        self.swing_t = 0.0
        self.impact_t = 0.0
        self._hover_btn = None
        self._btn_rects = {}
        self._make_holes()
        self._update_cursor_from_global()
        self.setCursor(Qt.BlankCursor)
        self._spawn_fish(force_gold=False)

    def _update_cursor_from_global(self):
        try:
            lp = self.mapFromGlobal(QCursor.pos())
            ux, uy = self._to_v(QPointF(lp.x(), lp.y()))
            self._set_cursor_virtual(ux, uy)
        except Exception:
            pass

    def _set_cursor_virtual(self, ux, uy):
        self._cursor_v[0] = clamp(ux, 22.0, self.VW - 22.0)
        self._cursor_v[1] = clamp(uy, 88.0, self.VH - 22.0)

    def _fish_raw(self, f):
        if f.get("hit_t", 0.0) > 0.0 and not self._angry_pm.isNull():
            return self._angry_pm
        raw = self._pms.get(f.get("pose", "idle")) or self._pms.get("idle")
        return raw or QPixmap()

    def _fish_pix(self, f, fh):
        raw = self._fish_raw(f)
        if raw.isNull():
            return raw
        key = id(raw)
        k = (key, int(round(fh)))
        pm = self._pm_cache.get(k)
        if pm is None:
            pm = raw.scaledToHeight(int(round(fh)), Qt.SmoothTransformation)
            self._pm_cache[k] = pm
        return pm

    def _spawn_fish(self, force_gold=False):
        free = [h for h in self._holes if h["fish"] is None]
        if not free:
            return False
        cand = [h for h in free if h is not self._last_hole] or free
        hole = random.choice(cand)
        self._last_hole = hole
        prog = 1.0 - self.time_left / self.DUR
        gold = bool(force_gold) or (random.random() < (0.14 + 0.07 * clamp(prog, 0.0, 1.0)))
        if gold:
            stay = random.uniform(0.74, 0.98)
            pose = "pat" if "pat" in self._pms else "idle"
        else:
            stay = max(0.62, random.uniform(1.05, 1.55) - 0.22 * clamp(prog, 0.0, 1.0))
            pose = random.choice(self._normal_poses)
        hole["fish"] = {
            "t": 0.0, "up": 0.0, "state": "rise", "stay": stay,
            "hit": False, "gold": gold, "pose": pose, "hit_t": 0.0,
            "miss_counted": False, "phase": random.uniform(0.0, math.tau),
            "seed": random.random(),
        }
        # 从洞里冒出来的小尘土
        for _ in range(4):
            self._particles.append({
                "x": hole["x"] + random.uniform(-48, 48), "y": hole["y"] + random.uniform(-4, 8),
                "vx": random.uniform(-45, 45), "vy": random.uniform(-90, -30),
                "age": 0.0, "ttl": random.uniform(0.25, 0.42),
                "size": random.uniform(4.0, 7.0), "rot": 0.0, "vr": 0.0,
                "color": random.choice([(214, 186, 146), (236, 214, 178), (168, 140, 110)]),
                "grav": 180.0, "kind": "dust",
            })
        return True

    def _finish_game(self):
        if self.phase == "result":
            return
        self.phase = "result"
        new_rec = self.score > self.best
        self._new_record = new_rec
        if new_rec:
            self.best = int(self.score)
        acc = int(round(100.0 * self.hits / max(1, self.clicks)))
        self.result_info = {
            "mode": "whack",
            "score": int(self.score),
            "hits": int(self.hits),
            "clicks": int(self.clicks),
            "missed": int(self.missed),
            "max_combo": int(self.best_combo),
            "accuracy": acc,
            "best": int(self.best),
            "win": self.score >= 32,
            "new_record": bool(new_rec),
        }
        self._hover_btn = None
        self._btn_rects = {}
        self.setCursor(Qt.ArrowCursor)

    def _click_at_virtual(self, ux, uy):
        if self.phase != "playing":
            return
        self.clicks += 1
        self.swing_t = self.swing_dur
        self.impact_t = self.swing_dur
        self.impact_pos = (ux, uy)
        z = self._scene_scale()
        fh = self.FISH_H * z
        best = None
        best_d = 1e9
        for hole in self._holes:
            f = hole["fish"]
            if not f or f["hit"] or f["up"] < 0.32:
                continue
            pm = self._fish_pix(f, fh)
            if pm.isNull() or pm.height() <= 0:
                continue
            fw = fh * pm.width() / float(pm.height())
            bottom = hole["y"] + 6.0
            top = bottom - fh * f["up"]
            if abs(ux - hole["x"]) <= fw * 0.46 and (top - 8.0) <= uy <= (hole["y"] + 20.0):
                d = math.hypot(ux - hole["x"], uy - (top + (bottom - top) * 0.45))
                if d < best_d:
                    best_d = d
                    best = hole
        if best is not None:
            f = best["fish"]
            f["hit"] = True
            f["hit_t"] = 0.22
            f["state"] = "retreat"
            f["t"] = 0.0
            f["miss_counted"] = True
            pts = 3 if f["gold"] else 1
            self.score += pts
            self.hits += 1
            self.combo += 1
            self.best_combo = max(self.best_combo, self.combo)
            top = best["y"] + 6.0 - fh
            col = (255, 166, 28) if f["gold"] else (245, 138, 36)
            self._add_popup("+%d" % pts, best["x"], top - 4.0, col, 30 if f["gold"] else 24, 0.6)
            if f["gold"]:
                self._add_popup("金色肥鱼！", best["x"], top - 38.0, (255, 150, 32), 16, 0.6)
            if self.combo >= 3:
                self._add_popup("连击 x%d" % self.combo, best["x"], top - 60.0, (255, 112, 158), 16, 0.55)
            self._burst(best["x"], best["y"] - fh * 0.55,
                        (255, 210, 90) if f["gold"] else (255, 170, 190), 10)
            # 锤子敲中处的星形火花
            for _ in range(4):
                ang = random.uniform(0, math.tau)
                sp = random.uniform(90, 220)
                self._particles.append({
                    "x": ux, "y": uy, "vx": math.cos(ang) * sp, "vy": math.sin(ang) * sp - 40.0,
                    "age": 0.0, "ttl": random.uniform(0.22, 0.4),
                    "size": random.uniform(6.0, 10.0), "rot": random.uniform(0, 360),
                    "vr": random.uniform(-360, 360),
                    "color": random.choice([(255, 238, 170), (255, 255, 255), (255, 206, 92)]),
                    "grav": 180.0, "kind": "star",
                })
        else:
            self.empty_clicks += 1
            self.combo = 0
            self._add_popup("扑空啦…", ux, uy - 20.0, (120, 132, 156), 16, 0.45)
            for _ in range(2):
                self._particles.append({
                    "x": ux + random.uniform(-8, 8), "y": uy + 4.0,
                    "vx": random.uniform(-40, 40), "vy": random.uniform(-70, -30),
                    "age": 0.0, "ttl": 0.3, "size": random.uniform(4.0, 6.0),
                    "rot": 0.0, "vr": 0.0, "color": (196, 176, 150),
                    "grav": 180.0, "kind": "dust",
                })

    def _step(self, dt):
        self._wave_t += dt
        if self.swing_t > 0.0:
            self.swing_t = max(0.0, self.swing_t - dt)
        if self.impact_t > 0.0:
            self.impact_t = max(0.0, self.impact_t - dt)

        for pu in self._popups:
            pu["age"] += dt
            pu["y"] -= 40.0 * dt
        self._popups = [q for q in self._popups if q["age"] < q["ttl"]]

        for par in self._particles:
            par["age"] += dt
            par["vy"] += par.get("grav", 0.0) * dt
            par["x"] += par["vx"] * dt
            par["y"] += par["vy"] * dt
            par["rot"] += par["vr"] * dt
        self._particles = [q for q in self._particles if q["age"] < q["ttl"]]

        self._update_cursor_from_global()
        if self.phase != "playing":
            return

        self.time_left = max(0.0, self.time_left - dt)
        prog = 1.0 - self.time_left / self.DUR
        z = self._scene_scale()
        fh = self.FISH_H * z

        for hole in self._holes:
            f = hole["fish"]
            if not f:
                continue
            if f["hit_t"] > 0.0:
                f["hit_t"] = max(0.0, f["hit_t"] - dt)
            if f["state"] == "rise":
                f["t"] += dt
                k = clamp(f["t"] / 0.14, 0.0, 1.0)
                f["up"] = 1.0 - (1.0 - k) * (1.0 - k)
                if k >= 1.0:
                    f["state"] = "stay"
                    f["t"] = 0.0
                    f["up"] = 1.0
            elif f["state"] == "stay":
                f["t"] += dt
                f["up"] = 1.0
                if f["t"] >= f["stay"]:
                    f["state"] = "retreat"
                    f["t"] = 0.0
                    if not f["hit"] and not f["miss_counted"]:
                        f["miss_counted"] = True
                        self.missed += 1
                        self.combo = 0
                        self._add_popup("溜回洞里了…", hole["x"], hole["y"] - fh * 0.95,
                                        (126, 142, 168), 16, 0.55)
            else:
                f["t"] += dt
                k = clamp(f["t"] / 0.15, 0.0, 1.0)
                f["up"] = max(0.0, 1.0 - k * k)
                if k >= 1.0:
                    hole["fish"] = None

        if self.time_left > 0.0:
            interval = lerp(0.90, 0.55, clamp(prog, 0.0, 1.0))
            self.spawn_acc += dt
            guard = 0
            while (self.spawn_acc >= interval and guard < 3
                   and self.time_left > 0.2 and self.phase == "playing"):
                self.spawn_acc -= interval
                guard += 1
                max_active = 2 if prog < 0.5 else 3
                active = sum(1 for h in self._holes
                             if h["fish"] is not None and not h["fish"]["hit"])
                if active < max_active:
                    self._spawn_fish()
        if self.time_left <= 0.0:
            self._finish_game()

    def _on_frame(self):
        if self._closing:
            return
        now = time.perf_counter()
        dt = now - getattr(self, "_last_frame", now)
        self._last_frame = now
        dt = clamp(dt, 0.0, 0.05)
        self._step(dt)
        self.update()

    # ---------------- 输入
    def _hover_at(self, pos):
        ux, uy = self._to_v(pos)
        for name, rect in self._btn_rects.items():
            if rect.contains(QPointF(ux, uy)):
                return name
        return None

    def mousePressEvent(self, e):
        if e.button() == Qt.RightButton:
            self.close_game()
            return
        if self.phase == "result":
            if e.button() == Qt.LeftButton:
                hv = self._hover_at(e.pos())
                if hv == "restart":
                    self._restart_game()
                    self.update()
                elif hv == "exit":
                    self.close_game()
            return
        if e.button() == Qt.LeftButton:
            ux, uy = self._to_v(e.pos())
            self._set_cursor_virtual(ux, uy)
            self._click_at_virtual(ux, uy)
            self.update()

    def mouseMoveEvent(self, e):
        if self.phase == "result":
            hv = self._hover_at(e.pos())
            if hv != self._hover_btn:
                self._hover_btn = hv
                self.setCursor(Qt.PointingHandCursor if hv else Qt.ArrowCursor)
                self.update()
        else:
            ux, uy = self._to_v(e.pos())
            self._set_cursor_virtual(ux, uy)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close_game()
        elif self.phase == "result" and e.key() in (Qt.Key_R, Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self._restart_game()
            self.update()
        else:
            super().keyPressEvent(e)

    def closeEvent(self, e):
        try:
            self._timer.stop()
        except Exception:
            pass
        self.unsetCursor()
        super().closeEvent(e)

    def close_game(self):
        if self._closing:
            return
        self._closing = True
        self._timer.stop()
        self.unsetCursor()
        pet = self.pet
        info = dict(self.result_info) if self.result_info else None
        best_val = max(int(self.best), int(self.score), int(getattr(pet, "best_whack", 0) or 0))
        if info is not None:
            info["best"] = best_val
        elif best_val > 0 or self.score > 0:
            info = {"aborted": True, "mode": "whack", "best": best_val, "score": int(self.score)}
        self.close()
        try:
            self.deleteLater()
        except Exception:
            pass
        if pet is not None:
            pet._on_whack_closed(info)

    # ---------------- 绘制
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        p.fillRect(self.rect(), QColor(0, 0, 0, 1))
        bx, by, s = self._layout()
        p.save()
        p.translate(bx, by)
        p.scale(s, s)
        if self.phase == "result":
            self._draw_result(p)
        else:
            self._draw_scene(p)
            self._draw_hud(p)
            self._draw_hammer(p)
        p.restore()
        p.end()

    def _draw_scene(self, p):
        z = self._scene_scale()
        fh = self.FISH_H * z
        for hole in self._holes:
            self._draw_hole(p, hole, fh)
        self._draw_particles(p)
        self._draw_popups(p)

    def _draw_hole(self, p, hole, fh):
        hx, hy = hole["x"], hole["y"]
        rx, ry = self.HOLE_RX, self.HOLE_RY
        rnd = random.Random(int(hole["seed"] * 100000))

        # 草堆阴影
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(22, 52, 42, 54))
        p.drawEllipse(QPointF(hx, hy + 15.0), rx + 30.0, ry + 16.0)
        # 草堆
        mg = QLinearGradient(hx, hy - 42.0, hx, hy + 50.0)
        mg.setColorAt(0.0, _rgba(190, 234, 184, 255))
        mg.setColorAt(0.55, _rgba(142, 208, 154, 255))
        mg.setColorAt(1.0, _rgba(96, 170, 126, 255))
        p.setPen(QPen(_rgba(84, 146, 106, 225), 2.5))
        p.setBrush(QBrush(mg))
        p.drawEllipse(QPointF(hx, hy + 8.0), rx + 27.0, ry + 15.0)
        # 小草叶与小野花
        p.setPen(QPen(_rgba(72, 140, 96, 230), 2.2, Qt.SolidLine, Qt.RoundCap))
        for k in range(3):
            a = math.radians(rnd.uniform(198, 342))
            bx_ = hx + math.cos(a) * (rx + 18.0)
            by_ = hy + 8.0 + math.sin(a) * (ry + 8.0)
            p.drawLine(QPointF(bx_, by_), QPointF(bx_ + rnd.uniform(-6, 6), by_ - rnd.uniform(8, 14)))
        for k in range(2):
            fx = hx + rnd.uniform(-rx * 0.7, rx * 0.7)
            fy = hy + rnd.uniform(12.0, 26.0)
            p.setPen(Qt.NoPen)
            p.setBrush(_rgba(255, 250, 224, 235))
            p.drawEllipse(QPointF(fx, fy), 3.4, 3.4)
            p.setBrush(_rgba(255, 206, 92, 240))
            p.drawEllipse(QPointF(fx, fy), 1.6, 1.6)

        # 洞口（深色井口）
        hg = QRadialGradient(hx, hy + 4.0, rx * 0.86, hx, hy, rx * 0.94)
        hg.setColorAt(0.0, _rgba(38, 30, 34, 250))
        hg.setColorAt(0.72, _rgba(66, 54, 56, 248))
        hg.setColorAt(1.0, _rgba(104, 86, 78, 248))
        p.setPen(QPen(_rgba(172, 138, 100, 235), 3.2))
        p.setBrush(QBrush(hg))
        p.drawEllipse(QPointF(hx, hy), rx, ry)
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(28, 22, 26, 235))
        p.drawEllipse(QPointF(hx, hy + 3.0), rx * 0.82, ry * 0.78)

        # 洞里的肥鱼
        f = hole["fish"]
        if f is not None and f["up"] > 0.006:
            up = clamp(f["up"], 0.0, 1.0)
            pm = self._fish_pix(f, fh)
            if not pm.isNull() and pm.height() > 0:
                fw = fh * pm.width() / float(pm.height())
                bob = 0.0
                if f["state"] == "stay":
                    bob = 2.4 * math.sin(self._wave_t * 6.0 + f["phase"])
                bottom = hy + 6.0 + (1.0 - up) * (fh + 18.0) + bob
                top = bottom - fh
                clip = QRectF(hx - 260.0, hy - 400.0, 520.0, 406.0)  # 底边在 hy+6，下半身藏在洞里
                p.save()
                p.setClipRect(clip)
                if f["gold"]:
                    glow = QRadialGradient(hx, bottom - fh * 0.55, fh * 0.06, hx, bottom - fh * 0.55, fh * 0.68)
                    glow.setColorAt(0.0, _rgba(255, 232, 110, 230))
                    glow.setColorAt(0.5, _rgba(255, 198, 58, 175))
                    glow.setColorAt(1.0, _rgba(255, 176, 36, 0))
                    p.setPen(Qt.NoPen)
                    p.setBrush(QBrush(glow))
                    p.drawEllipse(QPointF(hx, bottom - fh * 0.55), fh * 0.76, fh * 0.76)
                    p.setBrush(Qt.NoBrush)
                    p.setPen(QPen(_rgba(255, 214, 88, 205), 3.2, Qt.SolidLine, Qt.RoundCap))
                    p.drawEllipse(QPointF(hx, bottom - fh * 0.55), fw * 0.56, fh * 0.55)
                    p.setPen(Qt.NoPen)
                p.drawPixmap(QRectF(hx - fw / 2.0, top, fw, fh), pm, QRectF(pm.rect()))
                if f["gold"]:
                    # 头顶小金冠星
                    sy = top + 9.0
                    p.setPen(QPen(_rgba(255, 255, 255, 235), 2.0))
                    p.setBrush(_rgba(255, 202, 70, 255))
                    p.drawPath(self._star_path(hx, sy, 13.0, 5.4, 5, -90.0))
                    for k in range(3):
                        ang = self._wave_t * 2.2 + k * math.tau / 3.0
                        sx = hx + math.cos(ang) * fw * 0.48
                        sy2 = top + fh * 0.28 + math.sin(ang) * fh * 0.10
                        p.setPen(Qt.NoPen)
                        p.setBrush(_rgba(255, 238, 160, 230))
                        p.drawPath(self._star_path(sx, sy2, 6.5, 2.6, 4, math.degrees(ang)))
                if f.get("hit_t", 0.0) > 0.0:
                    # 被敲到头：头顶转小星星
                    cy = top + 12.0
                    for k in range(3):
                        ang = self._wave_t * 9.0 + k * math.tau / 3.0
                        sx = hx + math.cos(ang) * fw * 0.34
                        sy2 = cy + math.sin(ang) * 12.0 - 6.0
                        p.setPen(Qt.NoPen)
                        p.setBrush(_rgba(255, 224, 96, 240))
                        p.drawPath(self._star_path(sx, sy2, 7.5, 3.0, 5, -90.0))
                p.restore()

        # 洞口前缘的高光弧（压在肥鱼前面，看起来是从洞里钻出来）
        p.setPen(QPen(_rgba(246, 226, 184, 215), 4.0, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(hx - rx, hy - ry, rx * 2.0, ry * 2.0), 180 * 16, 180 * 16)

    def _draw_particles(self, p):
        for par in self._particles:
            a = clamp(1.0 - par["age"] / max(0.001, par["ttl"]), 0.0, 1.0)
            col = par["color"]
            p.save()
            p.translate(par["x"], par["y"])
            p.rotate(par["rot"])
            p.setPen(Qt.NoPen)
            p.setBrush(_rgba(col[0], col[1], col[2], int(238 * a)))
            s = par["size"]
            if par.get("kind") == "star":
                p.drawPath(self._star_path(0.0, 0.0, s, s * 0.32, 4, 0.0))
            else:
                p.drawEllipse(QPointF(0.0, 0.0), s * 0.5, s * 0.5)
            p.restore()

    def _draw_popups(self, p):
        for pu in self._popups:
            a = clamp(1.0 - pu["age"] / max(0.001, pu["ttl"]), 0.0, 1.0)
            col = pu["color"]
            p.setFont(self._font(pu["size"], True))
            r1 = QRectF(pu["x"] - 190.0, pu["y"] - 24.0 + 1.5, 380.0, 48.0)
            p.setPen(_rgba(255, 255, 255, int(215 * a)))
            p.drawText(r1, Qt.AlignCenter, pu["text"])
            r2 = QRectF(pu["x"] - 190.0, pu["y"] - 24.0, 380.0, 48.0)
            p.setPen(_rgba(col[0], col[1], col[2], int(248 * a)))
            p.drawText(r2, Qt.AlignCenter, pu["text"])

    def _draw_hammer(self, p):
        cx, cy = self._cursor_v
        ang = -14.0

        # 敲击瞬间的星形火花
        if self.impact_t > 0.0:
            prog = 1.0 - self.impact_t / max(0.001, self.swing_dur)
            a = clamp(math.sin(prog * math.pi), 0.0, 1.0)
            ix, iy = self.impact_pos
            p.setPen(Qt.NoPen)
            p.setBrush(_rgba(255, 224, 112, int(190 * a)))
            p.drawPath(self._star_path(ix, iy, 40.0 * a + 10.0, 12.0 * a + 3.0, 8, 0.0))
            p.setBrush(_rgba(255, 255, 255, int(220 * a)))
            p.drawPath(self._star_path(ix, iy, 20.0 * a + 5.0, 6.0 * a + 1.5, 4, 0.0))

        p.save()
        p.translate(cx, cy)
        p.rotate(ang)
        # 挥锤：以握柄末端为固定支点，只让锤头向下压（握柄末端位置不动）
        if self.swing_t > 0.0:
            prog = 1.0 - self.swing_t / max(0.001, self.swing_dur)
            s = math.sin(prog * math.pi)
            p.translate(0.0, 104.0)
            p.rotate(-24.0 * s)
            p.translate(0.0, -104.0)

        # 柔和的投影
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(60, 96, 140, 34))
        p.drawRoundedRect(QRectF(-44.0, -16.0, 96.0, 42.0), 21.0, 21.0)

        # 木柄：从锤头正下方中央伸出，近端埋在锤头里面，像正常锤子一样居中连接
        p.save()
        p.translate(0.0, 8.0)
        p.rotate(90.0)
        hg = QLinearGradient(0.0, -8.5, 0.0, 8.5)
        hg.setColorAt(0.0, _rgba(255, 241, 214, 255))
        hg.setColorAt(0.45, _rgba(240, 196, 142, 255))
        hg.setColorAt(1.0, _rgba(198, 142, 90, 255))
        p.setPen(QPen(_rgba(150, 102, 64, 220), 2.0))
        p.setBrush(QBrush(hg))
        p.drawRoundedRect(QRectF(-26.0, -8.5, 124.0, 17.0), 8.5, 8.5)
        # 把手尾端的圆头
        p.setBrush(_rgba(246, 206, 156, 255))
        p.drawEllipse(QPointF(95.0, 0.0), 8.2, 8.2)
        # 天蓝色防滑握把
        gg = QLinearGradient(0.0, -9.6, 0.0, 9.6)
        gg.setColorAt(0.0, _rgba(206, 238, 255, 255))
        gg.setColorAt(0.5, _rgba(132, 196, 248, 255))
        gg.setColorAt(1.0, _rgba(92, 156, 226, 255))
        p.setPen(QPen(_rgba(78, 132, 198, 210), 1.8))
        p.setBrush(QBrush(gg))
        p.drawRoundedRect(QRectF(58.0, -9.6, 30.0, 19.2), 9.6, 9.6)
        # 握把上的小金星
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(255, 228, 140, 245))
        p.drawPath(self._star_path(73.0, 0.0, 6.4, 2.8, 5, -90.0))
        p.restore()

        # 奶油色软锤头（居中在鼠标位置）
        hw, hh = 100.0, 44.0
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(80, 104, 140, 38))
        p.drawRoundedRect(QRectF(-hw / 2.0 + 2.0, -hh / 2.0 + 5.0, hw, hh), hh / 2.0, hh / 2.0)
        body = QLinearGradient(0.0, -hh / 2.0, 0.0, hh / 2.0)
        body.setColorAt(0.0, _rgba(255, 253, 246, 255))
        body.setColorAt(0.48, _rgba(255, 238, 208, 255))
        body.setColorAt(1.0, _rgba(242, 196, 148, 255))
        p.setPen(QPen(_rgba(168, 118, 76, 225), 2.4))
        p.setBrush(QBrush(body))
        p.drawRoundedRect(QRectF(-hw / 2.0, -hh / 2.0, hw, hh), hh / 2.0, hh / 2.0)
        # 两侧珊瑚色护垫
        for side in (-1, 1):
            cap = QLinearGradient(0.0, -hh / 2.0, 0.0, hh / 2.0)
            cap.setColorAt(0.0, _rgba(255, 206, 184, 255))
            cap.setColorAt(0.55, _rgba(255, 162, 140, 255))
            cap.setColorAt(1.0, _rgba(232, 118, 104, 255))
            p.setPen(QPen(_rgba(190, 96, 84, 160), 1.6))
            p.setBrush(QBrush(cap))
            x0 = -hw / 2.0 + 5.0 if side < 0 else hw / 2.0 - 21.0
            p.drawRoundedRect(QRectF(x0, -hh / 2.0 + 5.0, 16.0, hh - 10.0), 8.0, 8.0)
        # 顶部高光
        p.setPen(QPen(_rgba(255, 255, 255, 165), 3.0, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(-24.0, -hh / 2.0 + 8.5), QPointF(18.0, -hh / 2.0 + 8.5))
        # 软萌小表情
        ex, ey = 0.0, -1.0
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(122, 82, 58, 255))
        p.drawEllipse(QPointF(ex - 12.0, ey), 2.7, 3.1)
        p.drawEllipse(QPointF(ex + 12.0, ey), 2.7, 3.1)
        p.setBrush(_rgba(255, 176, 168, 150))
        p.drawEllipse(QPointF(ex - 22.0, ey + 6.0), 5.2, 3.0)
        p.drawEllipse(QPointF(ex + 22.0, ey + 6.0), 5.2, 3.0)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(_rgba(150, 96, 66, 235), 2.0, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(QRectF(ex - 5.0, ey + 1.5, 10.0, 7.0), 200 * 16, 140 * 16)

        # 锤颈金色箍环：压在锤头底边正中和木柄交界处，把两者牢牢接起来
        p.save()
        p.translate(0.0, 8.0)
        p.rotate(90.0)
        cg = QLinearGradient(0.0, -11.5, 0.0, 11.5)
        cg.setColorAt(0.0, _rgba(255, 236, 168, 255))
        cg.setColorAt(0.5, _rgba(246, 194, 92, 255))
        cg.setColorAt(1.0, _rgba(206, 148, 56, 255))
        p.setPen(QPen(_rgba(166, 114, 46, 220), 1.8))
        p.setBrush(QBrush(cg))
        p.drawRoundedRect(QRectF(7.0, -11.5, 15.0, 23.0), 5.0, 5.0)
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(255, 244, 190, 235))
        p.drawEllipse(QPointF(14.5, 0.0), 2.6, 2.6)
        p.restore()
        p.restore()

        # 挥动时的小风弧
        if self.swing_t > 0.0:
            prog = 1.0 - self.swing_t / max(0.001, self.swing_dur)
            a = clamp(math.sin(prog * math.pi), 0.0, 1.0)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(_rgba(255, 255, 255, int(190 * a)), 3.2, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(QRectF(cx - 78.0, cy - 66.0, 156.0, 132.0), 205 * 16, 70 * 16)
            p.drawArc(QRectF(cx - 90.0, cy - 78.0, 180.0, 156.0), 210 * 16, 54 * 16)

    def _draw_hud(self, p):
        CW, CH = 780.0, 94.0
        cx = (self.VW - CW) / 2.0
        cy = 12.0
        card = QPainterPath()
        card.addRoundedRect(QRectF(cx, cy, CW, CH), 22.0, 22.0)
        p.setPen(QPen(_rgba(128, 172, 230, 210), 1.8))
        p.setBrush(_rgba(252, 254, 255, 242))
        p.drawPath(card)
        p.setFont(self._font(23, True))
        p.setPen(_rgba(36, 70, 124, 255))
        p.drawText(QRectF(cx, cy + 7.0, CW, 34.0), Qt.AlignCenter,
                   "打地鼠（肥鱼版）    得分 %d    连击 x%d    剩余 %.1fs" % (
                       self.score, self.combo, self.time_left))
        p.setFont(self._font(13, True))
        p.setPen(_rgba(92, 116, 156, 245))
        p.drawText(QRectF(cx, cy + 41.0, CW, 22.0), Qt.AlignCenter,
                   "左键敲探头的肥鱼 · 普通 +1 · 金色肥鱼 +3 · 别让她溜回洞里")
        prog = clamp(self.time_left / self.DUR, 0.0, 1.0)
        bx, by_, bw, bh = cx + 22.0, cy + CH - 15.0, CW - 44.0, 5.0
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(222, 232, 247, 255))
        p.drawRoundedRect(QRectF(bx, by_, bw, bh), 2.5, 2.5)
        bar_col = (255, 120, 110) if prog < 0.2 else ((255, 190, 80) if prog < 0.45 else (120, 176, 240))
        p.setBrush(_rgba(*bar_col, 255))
        p.drawRoundedRect(QRectF(bx, by_, max(bh, bw * prog), bh), 2.5, 2.5)

        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(16, 36, 66, 138))
        p.drawRoundedRect(QRectF(20.0, 20.0, 196.0, 38.0), 15.0, 15.0)
        p.setFont(self._font(14, True))
        p.setPen(_rgba(255, 255, 255, 240))
        p.drawText(QRectF(20.0, 20.0, 196.0, 38.0), Qt.AlignCenter, "最高分：%d 分" % self.best)

        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(16, 36, 66, 138))
        p.drawRoundedRect(QRectF(self.VW - 206.0, 20.0, 186.0, 38.0), 15.0, 15.0)
        p.setFont(self._font(14, True))
        p.setPen(_rgba(255, 255, 240, 240))
        p.drawText(QRectF(self.VW - 206.0, 20.0, 186.0, 38.0), Qt.AlignCenter, "右键 / Esc 退出")

        hint = "移动鼠标挥小锤子 · 左键敲下去 · 右键 / Esc 退出"
        f = self._font(14, True)
        fm = QFontMetrics(f)
        tw = fm.horizontalAdvance(hint) + 40.0
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(16, 36, 66, 140))
        p.drawRoundedRect(QRectF(self.VW / 2.0 - tw / 2.0, self.VH - 32.0, tw, 26.0), 13.0, 13.0)
        p.setFont(f)
        p.setPen(_rgba(255, 255, 255, 240))
        p.drawText(QRectF(self.VW / 2.0 - tw / 2.0, self.VH - 32.0, tw, 26.0), Qt.AlignCenter, hint)

    def _draw_result(self, p):
        info = self.result_info or {
            "score": int(self.score), "hits": int(self.hits), "clicks": int(self.clicks),
            "missed": int(self.missed), "max_combo": int(self.best_combo),
            "accuracy": int(round(100.0 * self.hits / max(1, self.clicks))),
            "best": int(self.best), "new_record": bool(self._new_record),
        }
        cw, ch = 520.0, 392.0
        cx, cy = (self.VW - cw) / 2.0, (self.VH - ch) / 2.0
        card = QPainterPath()
        card.addRoundedRect(QRectF(cx, cy, cw, ch), 26.0, 26.0)
        p.setBrush(_rgba(250, 253, 255, 250))
        p.drawPath(card)
        pen = QPen(_rgba(120, 164, 228, 230))
        pen.setWidthF(2.2)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(card)

        score = int(info.get("score", 0))
        if score >= 32:
            title = "地鼠克星！全中！"
        elif score >= 18:
            title = "反应真快！敲得准～"
        elif score >= 10:
            title = "手感不错，再来一局～"
        else:
            title = "诶嘿…我躲太快啦～"
        p.setFont(self._font(28, True))
        p.setPen(_rgba(40, 66, 112, 255))
        p.drawText(QRectF(cx, cy + 22.0, cw, 46.0), Qt.AlignCenter, title)

        p.setFont(self._font(48, True))
        p.setPen(_rgba(238, 132, 44, 255))
        p.drawText(QRectF(cx, cy + 72.0, cw, 60.0), Qt.AlignCenter, "%d 分" % score)
        p.setFont(self._font(15, True))
        p.setPen(_rgba(92, 118, 158, 240))
        best_txt = "最高纪录 %d 分" % int(info.get("best", self.best))
        if info.get("new_record"):
            best_txt += "  ·  新纪录！"
        p.drawText(QRectF(cx, cy + 134.0, cw, 26.0), Qt.AlignCenter, best_txt)

        p.setFont(self._font(18, True))
        p.setPen(_rgba(58, 88, 134, 255))
        p.drawText(QRectF(cx, cy + 172.0, cw, 30.0), Qt.AlignCenter,
                   "敲中 %d 只 · 命中率 %d%%" % (
                       int(info.get("hits", 0)), int(info.get("accuracy", 0))))
        p.drawText(QRectF(cx, cy + 206.0, cw, 30.0), Qt.AlignCenter,
                   "最高连击 x%d · 漏掉 %d 只" % (
                       int(info.get("max_combo", 0)), int(info.get("missed", 0))))
        p.setFont(self._font(13, True))
        p.setPen(_rgba(124, 144, 176, 230))
        p.drawText(QRectF(cx, cy + 250.0, cw, 24.0), Qt.AlignCenter,
                   "按 R / 回车 也可以再来一局")

        self._btn_rects = {}
        by = cy + ch - 78.0
        for name, label, x in (("restart", "再来一局", cx + 68.0), ("exit", "不玩了", cx + 280.0)):
            rect = QRectF(x, by, 172.0, 48.0)
            self._btn_rects[name] = rect
            hover = self._hover_btn == name
            p.setPen(Qt.NoPen)
            p.setBrush(_rgba(86, 150, 230, 255) if hover else _rgba(114, 170, 240, 255))
            p.drawRoundedRect(rect, 15.0, 15.0)
            p.setFont(self._font(17, True))
            p.setPen(_rgba(255, 255, 255, 255))
            p.drawText(rect, Qt.AlignCenter, label)


class FireworksOverlay(QWidget):
    """让肥鱼去放烟花：透明覆盖层；肥鱼在桌面上来回散步，停下来点亮小火箭，烟花升空炸开。点哪儿她就朝哪儿放。"""

    VW, VH = 1560.0, 600.0
    WATER_Y = 468.0
    FISH_X = 780.0
    FISH_BASE = 588.0
    PALETTES = (
        ((255, 92, 134), (255, 206, 96)),     # 玫瑰金
        ((78, 196, 255), (154, 130, 255)),    # 冰蓝紫
        ((90, 255, 178), (255, 236, 118)),    # 薄荷金
        ((255, 164, 78), (255, 104, 74)),     # 暖橙
        ((190, 124, 255), (255, 132, 214)),   # 紫罗兰
        ((255, 222, 128), (255, 250, 218)),   # 香槟金
    )
    BUBBLE_LINES = (
        "哇——好漂亮！", "哦鲸鲸～再放一朵！", "像星星掉下来啦～",
        "好亮呀，眼睛都睁不开啦～", "和你一起看烟花真开心！",
    )

    def __init__(self, pet):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.pet = pet
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, False)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setWindowTitle("让肥鱼去放烟花")
        self._closing = False
        self._fonts = {}
        self._wave_t = 0.0
        self.fired = 0
        self._burst_count = 0
        self._rockets = []
        self._sparks = []
        self._flashes = []
        self._rings = []
        self._puffs = []

        self._pms = pet.skins[pet.skin]["pm"]
        self._fish_pm = self._pms.get("idle") or self._pms.get("pat") or QPixmap()
        self._fish_pat = self._pms.get("pat") or self._fish_pm
        self._fish_scale = clamp(float(getattr(pet, "disp_h", 250.0) or 250.0) / 220.0, 0.62, 1.0)

        # 肥鱼自己的状态：在桌面上散步、走到地上的烟花旁边点燃
        self.fish_x = 640.0
        self._fish_dir = 1
        self._walking = False
        self._fish_walk_phase = 0.0
        self._fish_bounce = 0.0
        self._fish_vy = 0.0
        self._fish_tilt = 0.0
        self._fish_tilt_target = 0.0
        self._bubble = None
        self._ground_fw = []
        self._lighting = None
        self._goal_fw = None
        self._fuse_t = 0.0
        self._spawn_t = 0.8
        self._celebrate_t = 0.0
        self._hint_t = 4.8
        for _x in (455.0, 705.0, 1060.0):
            self._spawn_ground_fw(x=_x)

        rnd = random.Random(20261222)
        self._stars = []
        for _ in range(104):
            self._stars.append({
                "x": rnd.uniform(14.0, self.VW - 14.0),
                "y": rnd.uniform(14.0, self.WATER_Y - 36.0),
                "r": rnd.uniform(0.8, 2.3),
                "ph": rnd.uniform(0.0, math.tau),
                "sp": rnd.uniform(0.8, 2.4),
                "big": rnd.random() < 0.12,
            })
        self._fireflies = []
        for i in range(12):
            self._fireflies.append({
                "x": rnd.uniform(80.0, self.VW - 80.0),
                "y": rnd.uniform(505.0, 575.0),
                "ph": rnd.uniform(0.0, math.tau),
                "sp": rnd.uniform(0.5, 1.2),
                "r": rnd.uniform(2.2, 3.6),
            })
        self._shimmers = []
        for i in range(34):
            self._shimmers.append({
                "x": rnd.uniform(20.0, self.VW - 20.0),
                "y": rnd.uniform(self.WATER_Y + 10.0, self.VH - 24.0),
                "w": rnd.uniform(28.0, 130.0),
                "ph": rnd.uniform(0.0, math.tau),
                "a": rnd.uniform(10.0, 30.0),
            })

        self.setCursor(Qt.CrossCursor)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._on_frame)
        self._timer.start(16)
        self._last_frame = time.perf_counter()

    # ---------------- 基础工具
    def _font(self, px, bold=False):
        key = (int(px), bool(bold))
        f = self._fonts.get(key)
        if f is None:
            f = QFont("Microsoft YaHei")
            f.setPixelSize(int(px))
            f.setBold(bool(bold))
            self._fonts[key] = f
        return f

    def _layout(self):
        W, H = max(1, self.width()), max(1, self.height())
        s = min((W - 48.0) / self.VW, (H - 48.0) / self.VH)
        s = max(0.4, s)
        bx = (W - self.VW * s) / 2.0
        by = (H - self.VH * s) / 2.0
        return bx, by, s

    def _to_v(self, pos):
        bx, by, s = self._layout()
        return (pos.x() - bx) / s, (pos.y() - by) / s

    @staticmethod
    def _mix(a, b, t):
        return (
            int(clamp(a[0] * (1.0 - t) + b[0] * t, 0, 255)),
            int(clamp(a[1] * (1.0 - t) + b[1] * t, 0, 255)),
            int(clamp(a[2] * (1.0 - t) + b[2] * t, 0, 255)),
        )

    @staticmethod
    def _star_path(cx, cy, outer, inner, points=5, rot=-90.0):
        path = QPainterPath()
        n = points * 2
        for i in range(n):
            ang = math.radians(rot + i * 360.0 / n)
            r = outer if i % 2 == 0 else inner
            x = cx + math.cos(ang) * r
            y = cy + math.sin(ang) * r
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
        path.closeSubpath()
        return path

    def _add_spark(self, x, y, vx, vy, color, ttl, size,
                   grav=70.0, drag=1.3, trail=0.055, twinkle=0.0):
        if len(self._sparks) > 1700:
            return
        self._sparks.append({
            "x": float(x), "y": float(y), "vx": float(vx), "vy": float(vy),
            "age": 0.0, "ttl": float(ttl), "color": tuple(color),
            "size": float(size), "grav": float(grav), "drag": float(drag),
            "trail": float(trail) * 1.35, "tw": float(twinkle),
        })

    # ---------------- 放烟花流程
    def _launch(self, tx=None, ty=None, style=None, auto=False, sx=None):
        if tx is None:
            tx = random.uniform(240.0, self.VW - 240.0)
        if ty is None:
            ty = random.uniform(90.0, 320.0)
        tx = clamp(float(tx), 100.0, self.VW - 100.0)
        ty = clamp(float(ty), 72.0, 410.0)
        if sx is None:
            sx = tx + random.uniform(-80.0, 80.0)
        sx = clamp(float(sx), 60.0, self.VW - 60.0)
        sy = 588.0
        cx = sx + (tx - sx) * 0.42 + random.uniform(-34.0, 34.0)
        cy = (sy + ty) * 0.5 - random.uniform(34.0, 78.0)
        if style is None:
            style = random.choices(
                ["chrys", "ring", "willow", "double", "heart", "star"],
                weights=[34, 18, 16, 14, 9, 9], k=1)[0]
        pal = random.choice(self.PALETTES)
        if style == "heart":
            pal = ((255, 116, 146), (255, 208, 146))
        elif style == "star":
            pal = self.PALETTES[5]
        elif style == "willow":
            pal = random.choice([self.PALETTES[5], self.PALETTES[3], self.PALETTES[0]])
        self._rockets.append({
            "sx": sx, "sy": sy, "cx": cx, "cy": cy, "tx": tx, "ty": ty,
            "t": 0.0, "dur": random.uniform(0.72, 0.96),
            "style": style, "pal": pal, "auto": bool(auto),
        })
        self.fired += 1

    def _explode(self, x, y, style, pal):
        primary, secondary = pal
        self._burst_count += 1
        self._flashes.append({
            "x": x, "y": y, "age": 0.0, "ttl": 0.32,
            "color": self._mix(primary, (255, 255, 255), 0.45), "r": 155.0,
        })
        self._rings.append({
            "x": x, "y": y, "age": 0.0, "ttl": 0.46,
            "r0": 14.0, "r1": 148.0, "color": primary,
        })
        white = (255, 255, 255)
        if style == "chrys":
            for _ in range(112):
                ang = random.uniform(0.0, math.tau)
                sp = 132.0 + 205.0 * math.sqrt(random.random())
                r = random.random()
                c = primary if r < 0.58 else (secondary if r < 0.86 else white)
                self._add_spark(
                    x + math.cos(ang) * 5.0, y + math.sin(ang) * 5.0,
                    math.cos(ang) * sp, math.sin(ang) * sp,
                    c, random.uniform(1.35, 2.05), random.uniform(2.3, 3.3),
                    grav=70.0, drag=1.14, trail=0.062, twinkle=random.uniform(0.4, 1.0))
            for _ in range(28):
                ang = random.uniform(0.0, math.tau)
                sp = random.uniform(42.0, 104.0)
                self._add_spark(x, y, math.cos(ang) * sp, math.sin(ang) * sp,
                                secondary, random.uniform(0.95, 1.45), 2.0,
                                grav=60.0, drag=1.5, trail=0.05)
            for _ in range(22):
                ang = random.uniform(0.0, math.tau)
                sp = random.uniform(50.0, 180.0)
                self._add_spark(x, y, math.cos(ang) * sp, math.sin(ang) * sp,
                                white, random.uniform(0.5, 0.9), 1.5,
                                grav=50.0, drag=1.8, trail=0.03, twinkle=2.2)
        elif style == "ring":
            n = 70
            for i in range(n):
                ang = math.tau * i / n + random.uniform(-0.02, 0.02)
                sp = 282.0 + random.uniform(-8.0, 8.0)
                c = secondary if i % 4 == 0 else primary
                self._add_spark(x, y, math.cos(ang) * sp, math.sin(ang) * sp,
                                c, random.uniform(1.25, 1.55), 2.9,
                                grav=52.0, drag=1.13, trail=0.065, twinkle=random.uniform(0.3, 0.9))
            for i in range(24):
                ang = math.tau * i / 24 + 0.07
                sp = 112.0 + random.uniform(-6.0, 6.0)
                self._add_spark(x, y, math.cos(ang) * sp, math.sin(ang) * sp,
                                secondary, random.uniform(1.0, 1.35), 2.2,
                                grav=52.0, drag=1.3, trail=0.055)
        elif style == "double":
            for i in range(62):
                ang = math.tau * i / 62
                sp = 304.0 + random.uniform(-9.0, 9.0)
                self._add_spark(x, y, math.cos(ang) * sp, math.sin(ang) * sp,
                                primary, random.uniform(1.3, 1.6), 2.9,
                                grav=52.0, drag=1.12, trail=0.063, twinkle=0.6)
            for i in range(44):
                ang = math.tau * i / 44 + 0.05
                sp = 176.0 + random.uniform(-7.0, 7.0)
                self._add_spark(x, y, math.cos(ang) * sp, math.sin(ang) * sp,
                                secondary, random.uniform(1.1, 1.45), 2.6,
                                grav=52.0, drag=1.2, trail=0.06, twinkle=0.6)
            for _ in range(12):
                ang = random.uniform(0.0, math.tau)
                sp = random.uniform(320.0, 360.0)
                self._add_spark(x, y, math.cos(ang) * sp, math.sin(ang) * sp,
                                white, random.uniform(0.8, 1.1), 1.8,
                                grav=48.0, drag=1.45, trail=0.045)
        elif style == "willow":
            for _ in range(90):
                ang = random.uniform(0.0, math.tau)
                sp = random.uniform(172.0, 265.0)
                c = secondary if random.random() < 0.72 else primary
                self._add_spark(x, y, math.cos(ang) * sp, math.sin(ang) * sp,
                                c, random.uniform(1.95, 2.6), random.uniform(2.3, 3.1),
                                grav=138.0, drag=0.95, trail=0.09, twinkle=random.uniform(0.4, 0.9))
            for _ in range(20):
                ang = random.uniform(0.0, math.tau)
                sp = random.uniform(84.0, 150.0)
                self._add_spark(x, y, math.cos(ang) * sp, math.sin(ang) * sp,
                                (255, 255, 255), random.uniform(1.3, 1.85), 1.7,
                                grav=126.0, drag=1.05, trail=0.065)
        elif style == "heart":
            for i in range(68):
                t = math.tau * i / 68.0
                hx = (16.0 * math.sin(t) ** 3) / 16.0
                hy = -(13.0 * math.cos(t) - 5.0 * math.cos(2 * t)
                       - 2.0 * math.cos(3 * t) - math.cos(4 * t)) / 17.0
                sp = random.uniform(232.0, 258.0)
                self._add_spark(
                    x, y, hx * sp + random.uniform(-4.0, 4.0), hy * sp + random.uniform(-4.0, 4.0),
                    primary if i % 3 else secondary, random.uniform(1.45, 1.8), 3.0,
                    grav=46.0, drag=1.24, trail=0.062, twinkle=random.uniform(0.4, 0.9))
            for i in range(16):
                t = math.tau * i / 16.0
                hx = (16.0 * math.sin(t) ** 3) / 16.0
                hy = -(13.0 * math.cos(t) - 5.0 * math.cos(2 * t)
                       - 2.0 * math.cos(3 * t) - math.cos(4 * t)) / 17.0
                sp = random.uniform(92.0, 120.0)
                self._add_spark(x, y, hx * sp, hy * sp, secondary, 1.35, 2.2,
                                grav=44.0, drag=1.3, trail=0.055)
        else:  # star
            verts = []
            for k in range(10):
                ang = -math.pi / 2.0 + k * math.pi / 5.0
                r = 1.0 if k % 2 == 0 else 0.43
                verts.append((math.cos(ang) * r, math.sin(ang) * r))
            speed = 268.0
            for k in range(10):
                ax, ay = verts[k]
                bx_, by_ = verts[(k + 1) % 10]
                for j in range(7):
                    f = j / 7.0
                    px_ = ax + (bx_ - ax) * f
                    py_ = ay + (by_ - ay) * f
                    sp = speed * random.uniform(0.94, 1.04)
                    c = secondary if k % 2 == 0 else primary
                    self._add_spark(
                        x, y, px_ * sp + random.uniform(-3, 3), py_ * sp + random.uniform(-3, 3),
                        c, random.uniform(1.4, 1.75), 2.9,
                        grav=50.0, drag=1.22, trail=0.062, twinkle=random.uniform(0.4, 0.9))
            for _ in range(18):
                ang = random.uniform(0.0, math.tau)
                sp = random.uniform(62.0, 132.0)
                self._add_spark(x, y, math.cos(ang) * sp, math.sin(ang) * sp,
                                white, random.uniform(0.85, 1.25), 1.8,
                                grav=48.0, drag=1.55, trail=0.04)

        # 肥鱼看到烟花会开心地蹦一下、歪歪头
        self._fish_vy = min(self._fish_vy, -158.0 - random.uniform(0.0, 22.0))
        side = 1.0 if x >= self.FISH_X else -1.0
        self._fish_tilt_target = 6.5 * side
        if self._burst_count == 2 or (self._burst_count >= 4 and self._burst_count % 4 == 0):
            self._bubble = {"text": random.choice(self.BUBBLE_LINES), "age": 0.0, "ttl": 1.9}

    def _spawn_ground_fw(self, x=None, tx=None, ty=None, priority=False):
        """在地面放一枚等待点燃的烟花筒。"""
        if x is None:
            for _ in range(24):
                cand = random.uniform(260.0, self.VW - 260.0)
                if abs(cand - self.fish_x) > 90.0 and all(abs(cand - f["x"]) > 130.0 for f in self._ground_fw):
                    x = cand
                    break
            if x is None:
                x = random.uniform(260.0, self.VW - 260.0)
        x = clamp(float(x), 210.0, self.VW - 210.0)
        for _ in range(4):
            near = [f for f in self._ground_fw if abs(f["x"] - x) < 66.0]
            if not near:
                break
            x = clamp(x + (92.0 if x < self.VW / 2.0 else -92.0), 210.0, self.VW - 210.0)
        style = random.choices(
            ["chrys", "ring", "willow", "double", "heart", "star"],
            weights=[34, 18, 16, 14, 9, 9], k=1)[0]
        tx = clamp(x + random.uniform(-45.0, 45.0), 100.0, self.VW - 100.0) if tx is None else clamp(float(tx), 100.0, self.VW - 100.0)
        ty = random.uniform(78.0, 215.0) if ty is None else clamp(float(ty), 70.0, 290.0)
        fw = {"x": x, "tx": tx, "ty": ty, "style": style,
              "t": 0.0, "lit": False, "priority": bool(priority), "seed": random.random()}
        self._ground_fw.append(fw)
        # 地上最多保留 3 枚没点的
        waiting = [f for f in self._ground_fw if f is not self._lighting]
        if len(waiting) > 3:
            far = max(waiting, key=lambda f: abs(f["x"] - self.fish_x))
            try:
                self._ground_fw.remove(far)
            except ValueError:
                pass
        return fw

    def _spawn_click_fw(self, ux, uy):
        """左键点桌面：在她指定的横向位置放一枚地面烟花，肥鱼会优先走过去点。"""
        ux = clamp(float(ux), 230.0, self.VW - 230.0)
        uy = clamp(float(uy), 70.0, 290.0)
        return self._spawn_ground_fw(x=ux, tx=ux, ty=uy, priority=True)

    def _step(self, dt):
        self._wave_t += dt
        if self._hint_t > 0.0:
            self._hint_t = max(0.0, self._hint_t - dt)
        # 肥鱼的小跳与歪头回落
        self._fish_vy += 520.0 * dt
        self._fish_bounce += self._fish_vy * dt
        if self._fish_bounce > 0.0:
            self._fish_bounce = 0.0
            self._fish_vy = 0.0
        self._fish_tilt_target *= math.exp(-dt * 0.9)
        self._fish_tilt += (self._fish_tilt_target - self._fish_tilt) * min(1.0, dt * 10.0)
        if self._bubble is not None:
            self._bubble["age"] += dt
            if self._bubble["age"] >= self._bubble["ttl"]:
                self._bubble = None

        if self._celebrate_t > 0.0:
            self._celebrate_t = max(0.0, self._celebrate_t - dt)

        # 肥鱼走到地上的烟花旁边，停下点引线
        if self._lighting is None:
            if self._goal_fw is not None and self._goal_fw not in self._ground_fw:
                self._goal_fw = None
            pri = [f for f in self._ground_fw if f.get("priority")]
            if pri and (self._goal_fw is None or not self._goal_fw.get("priority")):
                self._goal_fw = min(pri, key=lambda f: abs(f["x"] - self.fish_x))
            elif self._goal_fw is None and self._ground_fw:
                self._goal_fw = min(self._ground_fw, key=lambda f: abs(f["x"] - self.fish_x))
            if self._goal_fw is not None:
                side = 1 if self.fish_x <= self._goal_fw["x"] else -1
                tx_stop = clamp(self._goal_fw["x"] - side * 68.0, 90.0, self.VW - 90.0)
                dx = tx_stop - self.fish_x
                if abs(dx) > 4.0 and self._celebrate_t <= 0.0:
                    step = 185.0 * dt
                    self.fish_x += clamp(dx, -step, step)
                    self._fish_dir = 1 if dx > 0 else -1
                    self._fish_tilt_target = 3.0 * self._fish_dir
                    self._fish_walk_phase += dt * 11.0
                    self._walking = True
                else:
                    self._walking = False
                    if self._celebrate_t <= 0.0 and abs(dx) <= 4.0:
                        fw = self._goal_fw
                        fw["lit"] = True
                        fw["t"] = 0.0
                        fw["priority"] = False
                        self._lighting = fw
                        self._goal_fw = None
                        self._fuse_t = 0.0
                        self._fish_dir = 1 if fw["x"] >= self.fish_x else -1
                        self._fish_tilt_target = 7.5 * self._fish_dir
            else:
                self._walking = False

        # 引线燃烧：火花从地上的烟花筒引线处冒出来，烧完就升空
        if self._lighting is not None:
            fw = self._lighting
            fw["t"] += dt
            self._fuse_t += dt
            self._walking = False
            self._fish_dir = 1 if fw["x"] >= self.fish_x else -1
            if random.random() < 0.9 and len(self._sparks) < 1000:
                fx = fw["x"] + 18.5
                fy = self.FISH_BASE + 2.0 - 1.6
                self._add_spark(
                    fx + random.uniform(-3.0, 3.0), fy + random.uniform(-2.0, 2.0),
                    random.uniform(-82.0, 82.0), random.uniform(-122.0, -34.0),
                    random.choice([(255, 236, 150), (255, 202, 96), (255, 250, 228)]),
                    random.uniform(0.26, 0.56), random.uniform(1.6, 2.4),
                    grav=70.0, drag=1.5, trail=0.025)
            if self._fuse_t >= 0.85:
                try:
                    self._ground_fw.remove(fw)
                except ValueError:
                    pass
                self._lighting = None
                self._launch(fw["tx"], fw["ty"], style=fw["style"], auto=True, sx=fw["x"])
                # 升空瞬间地面留下一小团发射烟雾
                for _k in range(3):
                    self._puffs.append({
                        "x": fw["x"] + random.uniform(-10.0, 10.0),
                        "y": self.FISH_BASE - random.uniform(4.0, 18.0),
                        "age": 0.0, "ttl": random.uniform(0.45, 0.72),
                        "r": random.uniform(6.0, 10.0), "grow": random.uniform(32.0, 50.0),
                        "vx": random.uniform(-24.0, 24.0), "vy": random.uniform(-26.0, -10.0),
                    })
                self._fish_vy = min(self._fish_vy, -126.0)
                self._fish_tilt_target = 8.0 * self._fish_dir
                self._bubble = {"text": random.choice(("看我的！", "咻——！", "飞吧～")),
                                "age": 0.0, "ttl": 1.05}
                self._celebrate_t = 0.42
                self._spawn_t = 0.35

        # 地上保持有三枚左右等肥鱼去点
        if len(self._ground_fw) < 3:
            self._spawn_t -= dt
            if self._spawn_t <= 0.0:
                self._spawn_t = random.uniform(0.6, 1.1)
                self._spawn_ground_fw()

        # 升空的火箭
        for r in list(self._rockets):
            r["t"] += dt
            p = clamp(r["t"] / max(0.001, r["dur"]), 0.0, 1.0)
            q = 1.0 - (1.0 - p) ** 1.75
            inv = 1.0 - q
            x = inv * inv * r["sx"] + 2.0 * inv * q * r["cx"] + q * q * r["tx"]
            y = inv * inv * r["sy"] + 2.0 * inv * q * r["cy"] + q * q * r["ty"]
            r["x"], r["y"] = x, y
            if random.random() < 0.9 and len(self._sparks) < 1100:
                self._add_spark(
                    x + random.uniform(-2.5, 2.5), y + random.uniform(-2.0, 3.0),
                    random.uniform(-18.0, 18.0), random.uniform(12.0, 48.0),
                    random.choice([(255, 226, 160), (255, 244, 214), r["pal"][0]]),
                    random.uniform(0.24, 0.46), random.uniform(1.7, 2.5),
                    grav=30.0, drag=1.7, trail=0.025, twinkle=0.0)
            if p >= 1.0:
                self._rockets.remove(r)
                self._explode(r["tx"], r["ty"], r["style"], r["pal"])

        for fl in self._flashes:
            fl["age"] += dt
        self._flashes = [f for f in self._flashes if f["age"] < f["ttl"]]
        for rg in self._rings:
            rg["age"] += dt
        self._rings = [r for r in self._rings if r["age"] < r["ttl"]]
        for pf in self._puffs:
            pf["age"] += dt
            pf["r"] += pf["grow"] * dt
            pf["x"] += pf["vx"] * dt
            pf["y"] += pf["vy"] * dt
        self._puffs = [pf for pf in self._puffs if pf["age"] < pf["ttl"]]

        for s in self._sparks:
            s["age"] += dt
            damp = math.exp(-s["drag"] * dt)
            s["vx"] *= damp
            s["vy"] = s["vy"] * damp + s["grav"] * dt
            s["x"] += s["vx"] * dt
            s["y"] += s["vy"] * dt
        self._sparks = [s for s in self._sparks if s["age"] < s["ttl"]]

    def _on_frame(self):
        if self._closing:
            return
        now = time.perf_counter()
        dt = now - getattr(self, "_last_frame", now)
        self._last_frame = now
        dt = clamp(dt, 0.0, 0.05)
        self._step(dt)
        self.update()

    # ---------------- 输入
    def mousePressEvent(self, e):
        if e.button() == Qt.RightButton:
            self.close_game()
            return
        if e.button() == Qt.LeftButton:
            ux, uy = self._to_v(e.pos())
            self._spawn_click_fw(ux, uy)
            self.update()

    def mouseMoveEvent(self, e):
        pass

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close_game()
        elif e.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            self._spawn_ground_fw(priority=True)
        else:
            super().keyPressEvent(e)

    def closeEvent(self, e):
        try:
            self._timer.stop()
        except Exception:
            pass
        self.unsetCursor()
        super().closeEvent(e)

    def close_game(self):
        if self._closing:
            return
        self._closing = True
        self._timer.stop()
        self.unsetCursor()
        pet = self.pet
        info = {"mode": "fireworks", "count": int(self.fired), "aborted": False}
        self.close()
        try:
            self.deleteLater()
        except Exception:
            pass
        if pet is not None:
            pet._on_fireworks_closed(info)

    # ---------------- 绘制
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        p.fillRect(self.rect(), QColor(0, 0, 0, 1))
        bx, by, s = self._layout()
        p.save()
        p.translate(bx, by)
        p.scale(s, s)
        self._draw_scene(p)
        self._draw_hud(p)
        p.restore()
        p.end()

    def _card_path(self):
        path = QPainterPath()
        path.addRoundedRect(QRectF(0.0, 0.0, self.VW, self.VH), 26.0, 26.0)
        return path

    def _draw_scene(self, p):
        # 透明覆盖层：只画地上的烟花筒、肥鱼和烟花，桌面原样透出来
        for fw in self._ground_fw:
            if fw is not self._lighting:
                self._draw_ground_fw(p, fw)
        if self._lighting is not None:
            self._draw_ground_fw(p, self._lighting)
        self._draw_puffs(p)
        self._draw_fish_actor(p)
        if self._lighting is not None:
            self._draw_ground_fw_spark(p, self._lighting)
        self._draw_flashes(p)
        self._draw_rings(p)
        self._draw_sparks(p)
        self._draw_rockets(p)
        self._draw_bubble(p)

    def _draw_ground_fw(self, p, fw):
        x = fw["x"]
        base = self.FISH_BASE + 2.0
        lit = bool(fw.get("lit"))
        prog = clamp(fw.get("t", 0.0) / 0.85, 0.0, 1.0) if lit else 0.0
        # 地上的小影子
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(4, 8, 20, 84))
        p.drawEllipse(QPointF(x, base + 1.0), 17.0, 4.8)
        # 点燃时烟花筒会轻轻发抖
        jitter = math.sin(self._wave_t * 52.0 + fw.get("seed", 0.0) * 21.0) * (1.5 * prog) if lit else 0.0
        p.save()
        p.translate(x + jitter, base)
        # 红色筒身
        bg = QLinearGradient(-9.5, 0.0, 9.5, 0.0)
        bg.setColorAt(0.0, _rgba(255, 122, 126, 255))
        bg.setColorAt(0.45, _rgba(236, 64, 82, 255))
        bg.setColorAt(1.0, _rgba(176, 38, 62, 255))
        p.setPen(QPen(_rgba(118, 28, 48, 220), 1.8))
        p.setBrush(QBrush(bg))
        p.drawRoundedRect(QRectF(-9.5, -34.0, 19.0, 32.0), 4.0, 4.0)
        # 金色箍边
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(255, 220, 132, 246))
        p.drawRoundedRect(QRectF(-10.6, -25.0, 21.2, 5.4), 2.6, 2.6)
        p.drawRoundedRect(QRectF(-10.0, -13.0, 20.0, 4.4), 2.2, 2.2)
        # 奶油金锥顶
        cg = QLinearGradient(-9.0, -52.0, 9.0, -33.0)
        cg.setColorAt(0.0, _rgba(255, 248, 214, 255))
        cg.setColorAt(0.55, _rgba(255, 214, 118, 255))
        cg.setColorAt(1.0, _rgba(224, 156, 62, 255))
        p.setPen(QPen(_rgba(168, 108, 40, 215), 1.6))
        p.setBrush(QBrush(cg))
        cap = QPainterPath()
        cap.moveTo(-10.5, -33.0)
        cap.quadTo(-4.0, -50.0, 0.0, -52.0)
        cap.quadTo(4.0, -50.0, 10.5, -33.0)
        cap.closeSubpath()
        p.drawPath(cap)
        # 筒身上的小金星
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(255, 248, 210, 242))
        p.drawPath(self._star_path(0.0, -19.6, 5.4, 2.3, 5, -90.0))
        # 引线在烟花筒底部，贴着地面伸出来
        p.setPen(QPen(_rgba(158, 102, 52, 245), 2.4, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        fuse = QPainterPath()
        fuse.moveTo(7.0, -4.2)
        fuse.cubicTo(11.5, -1.2, 15.0, -4.0, 18.5, -1.6)
        p.drawPath(fuse)

        p.restore()

    def _draw_ground_fw_spark(self, p, fw):
        """底部引线火花单独画在鱼和烟花筒上面，避免被挡住。"""
        if not fw.get("lit"):
            return
        x = fw["x"]
        base = self.FISH_BASE + 2.0
        prog = clamp(fw.get("t", 0.0) / 0.85, 0.0, 1.0)
        jitter = math.sin(self._wave_t * 52.0 + fw.get("seed", 0.0) * 21.0) * (1.5 * prog)
        tip_x, tip_y = x + jitter + 18.5, base - 1.6
        fl = 0.78 + 0.22 * math.sin(self._wave_t * 40.0)
        grow = 1.0 + 0.45 * prog
        p.setPen(Qt.NoPen)
        glow = QRadialGradient(tip_x, tip_y, 44.0 * grow, tip_x, tip_y, 2.0)
        glow.setColorAt(0.0, _rgba(255, 252, 226, 235))
        glow.setColorAt(0.30, _rgba(255, 198, 92, int(175 * fl)))
        glow.setColorAt(0.68, _rgba(255, 146, 44, int(72 * fl)))
        glow.setColorAt(1.0, _rgba(255, 130, 36, 0))
        p.setBrush(QBrush(glow))
        p.drawEllipse(QPointF(tip_x, tip_y), 44.0 * grow, 44.0 * grow)
        # 旋转的火星花瓣
        ang = self._wave_t * 250.0
        p.setBrush(_rgba(255, 210, 98, 250))
        p.drawPath(self._star_path(tip_x, tip_y, 15.0 * grow, 5.2 * grow, 6, ang))
        p.setBrush(_rgba(255, 246, 188, 252))
        p.drawPath(self._star_path(tip_x, tip_y, 9.0 * grow, 3.6 * grow, 5, ang * 1.4))
        p.setBrush(_rgba(255, 255, 255, 252))
        p.drawEllipse(QPointF(tip_x, tip_y), 3.8, 3.8)

    def _draw_puffs(self, p):
        for pf in self._puffs:
            a = clamp(pf["age"] / max(0.001, pf["ttl"]), 0.0, 1.0)
            alpha = int(92.0 * (1.0 - a) ** 1.6)
            if alpha <= 0:
                continue
            cx, cy = pf["x"], pf["y"] - 14.0 * a
            rad = pf["r"] + 10.0
            g = QRadialGradient(cx, cy, rad, cx, cy, 0.0)
            g.setColorAt(0.0, _rgba(238, 240, 246, alpha))
            g.setColorAt(0.6, _rgba(214, 218, 232, int(alpha * 0.55)))
            g.setColorAt(1.0, _rgba(200, 206, 224, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(g))
            p.drawEllipse(QPointF(cx, cy), rad, rad * 0.72)

    def _draw_fish_actor(self, p):
        if self._fish_pm.isNull():
            return
        fh = 148.0 * self._fish_scale
        fw = fh * self._fish_pm.width() / float(max(1, self._fish_pm.height()))
        walk_bob = abs(math.sin(self._fish_walk_phase)) * 3.2 if self._walking else 0.0
        fy = self.FISH_BASE + self._fish_bounce - walk_bob
        # 脚下淡淡的小影子
        sh_scale = clamp(1.0 + self._fish_bounce / 70.0, 0.55, 1.0)
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(4, 8, 20, int(96 * sh_scale)))
        p.drawEllipse(QPointF(self.fish_x, self.FISH_BASE + 4.0), fw * 0.34 * sh_scale, 8.0)
        # 肥鱼本体（蹦跳/开心时换成摸头立绘；点引线时也换成认真又开心的小表情）
        pm = self._fish_pat if (not self._fish_pat.isNull() and
                                (self._fish_bounce < -2.0 or self._lighting is not None)) else self._fish_pm
        p.save()
        p.translate(self.fish_x, fy)
        p.rotate(self._fish_tilt)
        if self._lighting is not None:
            # 点底部引线时微微屈膝俯身
            p.scale(float(self._fish_dir) * 1.03, 0.955)
        else:
            p.scale(float(self._fish_dir), 1.0)
        p.drawPixmap(QRectF(-fw / 2.0, -fh, fw, fh), pm, QRectF(pm.rect()))
        p.restore()

        # 烟花亮起时，肥鱼身边飘一点小星光
        if self._flashes:
            for fl in self._flashes:
                a = clamp(1.0 - fl["age"] / max(0.001, fl["ttl"]), 0.0, 1.0)
                c = fl["color"]
                for k in range(2):
                    ang = self._wave_t * 2.6 + k * math.pi + 0.6
                    sx = self.fish_x + math.cos(ang) * (fw * 0.48 + 6.0)
                    sy = fy - fh * 0.58 + math.sin(ang) * fh * 0.22
                    p.setPen(Qt.NoPen)
                    p.setBrush(_rgba(c[0], c[1], c[2], int(155 * a)))
                    p.drawPath(self._star_path(sx, sy, 6.2, 2.4, 4, math.degrees(ang)))

    def _draw_stars_and_moon(self, p):
        p.setPen(Qt.NoPen)
        for st in self._stars:
            tw = 0.62 + 0.38 * math.sin(self._wave_t * st["sp"] + st["ph"])
            a = int((92.0 + 108.0 * tw) * (0.7 + 0.3 * st["r"] / 2.3))
            if st["big"]:
                # 十字小星芒
                s = st["r"] * 3.0
                p.setPen(QPen(_rgba(238, 244, 255, int(a * 0.72)), 1.2))
                p.drawLine(QPointF(st["x"] - s, st["y"]), QPointF(st["x"] + s, st["y"]))
                p.drawLine(QPointF(st["x"], st["y"] - s * 0.82), QPointF(st["x"], st["y"] + s * 0.82))
                p.setPen(Qt.NoPen)
                p.setBrush(_rgba(248, 250, 255, a))
                p.drawEllipse(QPointF(st["x"], st["y"]), st["r"] + 0.6, st["r"] + 0.6)
            else:
                p.setBrush(_rgba(236, 242, 255, a))
                p.drawEllipse(QPointF(st["x"], st["y"]), st["r"], st["r"])

        # 弯月
        mx, my, mr = 1332.0, 96.0, 34.0
        glow = QRadialGradient(mx, my, mr * 0.3, mx, my, mr * 3.2)
        glow.setColorAt(0.0, _rgba(255, 246, 208, 90))
        glow.setColorAt(0.5, _rgba(210, 220, 255, 34))
        glow.setColorAt(1.0, _rgba(160, 190, 255, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(glow))
        p.drawEllipse(QPointF(mx, my), mr * 3.2, mr * 3.2)
        moon = QPainterPath()
        moon.addEllipse(QPointF(mx, my), mr, mr)
        cut = QPainterPath()
        cut.addEllipse(QPointF(mx + 15.0, my - 9.0), mr * 0.94, mr * 0.94)
        crescent = moon.subtracted(cut)
        mg = QLinearGradient(mx - mr, my - mr, mx + mr, my + mr)
        mg.setColorAt(0.0, _rgba(255, 252, 232, 255))
        mg.setColorAt(0.55, _rgba(255, 238, 190, 255))
        mg.setColorAt(1.0, _rgba(236, 202, 142, 255))
        p.setBrush(QBrush(mg))
        p.drawPath(crescent)

    def _draw_hills_and_water(self, p, card):
        # 远处的山
        far = QPainterPath()
        far.moveTo(0.0, self.WATER_Y + 4.0)
        far.cubicTo(150.0, 432.0, 270.0, 452.0, 420.0, 446.0)
        far.cubicTo(590.0, 438.0, 700.0, 424.0, 860.0, 444.0)
        far.cubicTo(1010.0, 462.0, 1150.0, 428.0, 1300.0, 442.0)
        far.cubicTo(1410.0, 452.0, 1500.0, 446.0, self.VW, 452.0)
        far.lineTo(self.VW, self.WATER_Y + 12.0)
        far.closeSubpath()
        fg = QLinearGradient(0.0, 420.0, 0.0, self.WATER_Y)
        fg.setColorAt(0.0, _rgba(30, 32, 78, 230))
        fg.setColorAt(1.0, _rgba(22, 26, 66, 245))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(fg))
        p.drawPath(far)

        near = QPainterPath()
        near.moveTo(0.0, self.WATER_Y + 8.0)
        near.cubicTo(180.0, 456.0, 310.0, 462.0, 470.0, 458.0)
        near.cubicTo(640.0, 452.0, 760.0, 462.0, 930.0, 458.0)
        near.cubicTo(1100.0, 452.0, 1280.0, 458.0, self.VW, 460.0)
        near.lineTo(self.VW, self.WATER_Y + 16.0)
        near.closeSubpath()
        ng = QLinearGradient(0.0, 448.0, 0.0, self.WATER_Y + 8.0)
        ng.setColorAt(0.0, _rgba(16, 20, 52, 250))
        ng.setColorAt(1.0, _rgba(11, 15, 40, 252))
        p.setBrush(QBrush(ng))
        p.drawPath(near)

        # 水面
        wg = QLinearGradient(0.0, self.WATER_Y, 0.0, self.VH)
        wg.setColorAt(0.0, _rgba(24, 34, 84, 250))
        wg.setColorAt(0.45, _rgba(15, 24, 62, 250))
        wg.setColorAt(1.0, _rgba(7, 12, 34, 252))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(wg))
        p.drawRect(QRectF(0.0, self.WATER_Y, self.VW, self.VH - self.WATER_Y))
        # 月光倒影
        for i in range(9):
            yy = self.WATER_Y + 8.0 + i * 11.0
            ww = 34.0 + i * 8.0 + math.sin(self._wave_t * 1.8 + i) * 5.0
            p.setBrush(_rgba(228, 228, 214, max(8, 44 - i * 4)))
            p.drawEllipse(QPointF(1332.0 + math.sin(self._wave_t * 1.4 + i * 0.9) * 7.0, yy), ww, 3.0)
        # 水面波纹高光
        for sh in self._shimmers:
            wob = math.sin(self._wave_t * 1.4 + sh["ph"]) * 10.0
            p.setPen(Qt.NoPen)
            p.setBrush(_rgba(156, 190, 255, int(sh["a"])))
            p.drawRoundedRect(QRectF(sh["x"] + wob - sh["w"] / 2.0, sh["y"], sh["w"], 2.0), 1.0, 1.0)

    def _draw_water_reflection(self, p):
        # 每簇烟花在水面拉出一条彩色倒影（抽稀绘制，保证流畅）
        p.setPen(Qt.NoPen)
        for i, s in enumerate(self._sparks):
            if i % 3 != 1 or s["y"] >= self.WATER_Y:
                continue
            life = clamp(1.0 - s["age"] / max(0.001, s["ttl"]), 0.0, 1.0)
            if life <= 0.05:
                continue
            depth = self.WATER_Y - s["y"]
            ry = self.WATER_Y + 6.0 + depth * 0.16
            if ry > self.VH - 6.0:
                continue
            c = s["color"]
            rx = min(22.0, 6.0 + depth * 0.038)
            wob = math.sin(self._wave_t * 2.4 + s["x"] * 0.022 + depth * 0.03) * 2.8
            p.setBrush(_rgba(c[0], c[1], c[2], int(24.0 * life)))
            p.drawEllipse(QPointF(s["x"] + wob, ry), rx, 1.6 + depth * 0.004)
        p.setBrush(Qt.NoBrush)
        for rg in self._rings:
            prog = clamp(rg["age"] / max(0.001, rg["ttl"]), 0.0, 1.0)
            rr = rg["r0"] + (rg["r1"] - rg["r0"]) * prog
            a = (1.0 - prog) * 80.0
            c = rg["color"]
            if rg["y"] < self.WATER_Y + 30.0:
                p.setPen(QPen(_rgba(c[0], c[1], c[2], int(a * 0.26)), 3.2))
                p.drawEllipse(QPointF(rg["x"], self.WATER_Y + 22.0), rr * 0.72, rr * 0.14)

    def _draw_flashes(self, p):
        for fl in self._flashes:
            prog = clamp(fl["age"] / max(0.001, fl["ttl"]), 0.0, 1.0)
            a = (1.0 - prog) ** 2
            r = fl["r"] * (0.55 + 0.65 * prog)
            c = fl["color"]
            g = QRadialGradient(fl["x"], fl["y"], r, fl["x"], fl["y"], r * 0.06)
            g.setColorAt(0.0, _rgba(255, 255, 255, int(120 * a)))
            g.setColorAt(0.16, _rgba(c[0], c[1], c[2], int(58 * a)))
            g.setColorAt(0.48, _rgba(c[0], c[1], c[2], int(20 * a)))
            g.setColorAt(1.0, _rgba(c[0], c[1], c[2], 0))
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(g))
            p.drawEllipse(QPointF(fl["x"], fl["y"]), r, r)

    def _draw_rings(self, p):
        for rg in self._rings:
            prog = clamp(rg["age"] / max(0.001, rg["ttl"]), 0.0, 1.0)
            rr = rg["r0"] + (rg["r1"] - rg["r0"]) * (1.0 - (1.0 - prog) ** 2)
            a = (1.0 - prog) ** 1.4
            c = rg["color"]
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(_rgba(c[0], c[1], c[2], int(120 * a)), 3.4 * (1.0 - prog) + 0.8))
            p.drawEllipse(QPointF(rg["x"], rg["y"]), rr, rr)

    def _draw_sparks(self, p):
        for s in self._sparks:
            life = clamp(1.0 - s["age"] / max(0.001, s["ttl"]), 0.0, 1.0)
            if life <= 0.0:
                continue
            a = life ** 1.25
            if s["tw"] > 0.0:
                a *= 0.70 + 0.30 * math.sin(self._wave_t * 22.0 * s["tw"] + s["tw"] * 17.0)
            c = s["color"]
            x, y = s["x"], s["y"]
            x0 = x - s["vx"] * s["trail"]
            y0 = y - s["vy"] * s["trail"]
            p.setPen(QPen(_rgba(c[0], c[1], c[2], int(58 * a)),
                          s["size"] * 3.6, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x0, y0), QPointF(x, y))
            p.setPen(QPen(_rgba(c[0], c[1], c[2], int(188 * a)),
                          s["size"] * 1.55, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x0, y0), QPointF(x, y))
            p.setPen(QPen(_rgba(min(255, c[0] + 48), min(255, c[1] + 48), min(255, c[2] + 48), int(250 * a)),
                          s["size"] * 0.95, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x0 * 0.45 + x * 0.55, y0 * 0.45 + y * 0.55), QPointF(x, y))
            p.setPen(Qt.NoPen)
            p.setBrush(_rgba(255, 255, 255, int(205 * a)))
            p.drawEllipse(QPointF(x, y), s["size"] * 0.55, s["size"] * 0.55)

    def _draw_rockets(self, p):
        for r in self._rockets:
            if "x" not in r:
                continue
            x, y = r["x"], r["y"]
            # 火箭尾焰
            glow = QRadialGradient(x, y, 24.0, x, y, 3.0)
            glow.setColorAt(0.0, _rgba(255, 244, 206, 210))
            glow.setColorAt(0.45, _rgba(255, 190, 110, 96))
            glow.setColorAt(1.0, _rgba(255, 160, 80, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(glow))
            p.drawEllipse(QPointF(x, y), 24.0, 24.0)
            p.setPen(QPen(_rgba(255, 174, 96, 96), 8.0, Qt.SolidLine, Qt.RoundCap))
            sway = math.sin(self._wave_t * 28.0) * 1.6
            p.drawLine(QPointF(x, y + 5.0), QPointF(x + sway, y + 44.0))
            p.setPen(QPen(_rgba(255, 226, 158, 214), 3.0, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x, y), QPointF(x - sway * 0.5, y + 36.0))
            p.setPen(Qt.NoPen)
            p.setBrush(_rgba(255, 252, 236, 250))
            p.drawEllipse(QPointF(x, y), 3.4, 5.2)

    def _draw_bank_and_fish(self, p):
        # 前景岸边草坡
        bank = QPainterPath()
        bank.moveTo(0.0, self.VH)
        bank.lineTo(0.0, 574.0)
        bank.cubicTo(210.0, 552.0, 500.0, 562.0, self.FISH_X, 566.0)
        bank.cubicTo(1050.0, 561.0, 1330.0, 552.0, self.VW, 574.0)
        bank.lineTo(self.VW, self.VH)
        bank.closeSubpath()
        bg = QLinearGradient(0.0, 550.0, 0.0, self.VH)
        bg.setColorAt(0.0, _rgba(20, 46, 56, 252))
        bg.setColorAt(0.45, _rgba(12, 28, 42, 252))
        bg.setColorAt(1.0, _rgba(6, 14, 26, 255))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(bg))
        p.drawPath(bank)
        # 草坡边缘的冷色微光
        p.setPen(QPen(_rgba(86, 150, 156, 110), 2.2))
        p.setBrush(Qt.NoBrush)
        rim = QPainterPath()
        rim.moveTo(0.0, 574.0)
        rim.cubicTo(210.0, 552.0, 500.0, 562.0, self.FISH_X, 566.0)
        rim.cubicTo(1050.0, 561.0, 1330.0, 552.0, self.VW, 574.0)
        p.drawPath(rim)

        # 小萤火虫
        for ff in self._fireflies:
            x = ff["x"] + math.sin(self._wave_t * ff["sp"] + ff["ph"]) * 26.0
            y = ff["y"] + math.cos(self._wave_t * ff["sp"] * 0.8 + ff["ph"] * 1.3) * 9.0
            a = 0.55 + 0.45 * math.sin(self._wave_t * 2.2 * ff["sp"] + ff["ph"])
            g = QRadialGradient(x, y, ff["r"] * 0.2, x, y, ff["r"] * 4.6)
            g.setColorAt(0.0, _rgba(255, 246, 178, int(190 * a)))
            g.setColorAt(0.45, _rgba(255, 206, 110, int(70 * a)))
            g.setColorAt(1.0, _rgba(255, 190, 80, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(g))
            p.drawEllipse(QPointF(x, y), ff["r"] * 4.6, ff["r"] * 4.6)
            p.setBrush(_rgba(255, 252, 210, int(235 * a)))
            p.drawEllipse(QPointF(x, y), ff["r"] * 0.8, ff["r"] * 0.8)

        if self._fish_pm.isNull():
            return
        fh = 120.0 * self._fish_scale
        fw = fh * self._fish_pm.width() / float(max(1, self._fish_pm.height()))
        fy = self.FISH_BASE + self._fish_bounce
        # 脚下的柔和影子
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(2, 6, 14, 128))
        p.drawEllipse(QPointF(self.FISH_X, self.FISH_BASE + 3.0), fw * 0.34, 9.0)
        p.save()
        p.translate(self.FISH_X, fy)
        p.rotate(self._fish_tilt)
        p.drawPixmap(QRectF(-fw / 2.0, -fh, fw, fh), self._fish_pm, QRectF(self._fish_pm.rect()))
        p.restore()

        # 挡在脚前的小草
        p.setPen(QPen(_rgba(18, 44, 50, 240), 2.6, Qt.SolidLine, Qt.RoundCap))
        for i, dx in enumerate((-fw * 0.36, -fw * 0.18, fw * 0.16, fw * 0.34)):
            bx_ = self.FISH_X + dx
            sway = math.sin(self._wave_t * 1.8 + i * 1.1) * 3.0
            p.drawLine(QPointF(bx_, self.FISH_BASE + 4.0),
                       QPointF(bx_ + sway, self.FISH_BASE - 10.0 - (i % 2) * 5.0))
        # 烟花亮起时，肥鱼身边飘一点小星光
        if self._flashes:
            for fl in self._flashes:
                a = clamp(1.0 - fl["age"] / max(0.001, fl["ttl"]), 0.0, 1.0)
                c = fl["color"]
                for k in range(3):
                    ang = self._wave_t * 2.6 + k * math.tau / 3.0
                    sx = self.FISH_X + math.cos(ang) * (fw * 0.46 + 8.0)
                    sy = fy - fh * 0.56 + math.sin(ang) * fh * 0.2
                    p.setPen(Qt.NoPen)
                    p.setBrush(_rgba(c[0], c[1], c[2], int(150 * a)))
                    p.drawPath(self._star_path(sx, sy, 6.5, 2.6, 4, math.degrees(ang)))

    def _draw_bubble(self, p):
        if self._bubble is None:
            return
        b = self._bubble
        prog = clamp(b["age"] / max(0.001, b["ttl"]), 0.0, 1.0)
        a = min(1.0, prog / 0.12) * min(1.0, (1.0 - prog) / 0.18)
        if a <= 0.0:
            return
        text = b["text"]
        f = self._font(16, True)
        p.setFont(f)
        fm = QFontMetrics(f)
        tw = fm.horizontalAdvance(text)
        bw = tw + 32.0
        bh = 36.0
        fh = 148.0 * self._fish_scale
        bx = clamp(self.fish_x + 46.0, 20.0, self.VW - bw - 20.0)
        by = self.FISH_BASE + self._fish_bounce - fh - 46.0 - 5.0 * prog
        rect = QRectF(bx, by, bw, bh)
        p.setPen(QPen(_rgba(255, 232, 190, int(160 * a)), 1.6))
        p.setBrush(_rgba(16, 24, 54, int(206 * a)))
        p.drawRoundedRect(rect, 15.0, 15.0)
        tail = QPainterPath()
        if self._fish_dir >= 0:
            tail.moveTo(bx + 6.0, by + bh - 11.0)
            tail.lineTo(bx - 13.0, by + bh - 2.0)
            tail.lineTo(bx + 14.0, by + bh - 6.0)
        else:
            tail.moveTo(bx + bw - 6.0, by + bh - 11.0)
            tail.lineTo(bx + bw + 13.0, by + bh - 2.0)
            tail.lineTo(bx + bw - 14.0, by + bh - 6.0)
        tail.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(16, 24, 54, int(206 * a)))
        p.drawPath(tail)
        p.setPen(_rgba(255, 246, 228, int(248 * a)))
        p.drawText(rect, Qt.AlignCenter, text)

    def _draw_hud(self, p):
        # 只留几秒很轻的操作提示，淡出后桌面上就只剩烟花
        if self._hint_t <= 0.0:
            return
        ha = min(1.0, self._hint_t / 0.7)
        txt = "肥鱼自己走过去点烟花 · 左键点桌面放一枚 · 右键 / Esc 退出"
        f = self._font(14, True)
        p.setFont(f)
        fm = QFontMetrics(f)
        tw = fm.horizontalAdvance(txt)
        bx = self.VW / 2.0 - tw / 2.0 - 18.0
        by = 14.0
        bw = tw + 36.0
        p.setPen(QPen(_rgba(255, 255, 255, int(60 * ha)), 1.2))
        p.setBrush(_rgba(12, 18, 40, int(118 * ha)))
        p.drawRoundedRect(QRectF(bx, by, bw, 32.0), 16.0, 16.0)
        p.setPen(_rgba(255, 255, 255, int(238 * ha)))
        p.drawText(QRectF(bx, by, bw, 32.0), Qt.AlignCenter, txt)


class CoinFlipOverlay(QWidget):
    """肥鱼抛硬币：透明覆盖层，点一下肥鱼把硬币抛起来，落下后亮出「正 / 反」。"""
    VW, VH = 1560, 600
    FISH_BASE = 588.0
    TOSS_DUR = 1.28

    def __init__(self, pet):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.pet = pet
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, False)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setWindowTitle("肥鱼抛硬币")
        self._closing = False
        self._fonts = {}
        self._t = 0.0
        self.count = 0
        self.heads = 0
        self.tails = 0
        self.state = "ready"          # ready / tossing / result
        self.outcome = None           # "正" / "反"
        self.toss_t = 0.0
        self._turns = 4.0
        self.toss_side = 1
        self.result_t = 0.0
        self._sparkles = []

        self._pms = pet.skins[pet.skin]["pm"]
        self._fish_pm = self._pms.get("idle") or self._pms.get("pat") or QPixmap()
        self._fish_pat = self._pms.get("pat") or self._fish_pm
        self._scale = clamp(float(getattr(pet, "disp_h", 250.0) or 250.0) / 220.0, 0.62, 1.0)
        self.fish_x = self.VW / 2.0 - 40.0
        self._apex = (self.VW / 2.0 + 10.0, 105.0)

        self.setCursor(Qt.PointingHandCursor)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._on_frame)
        self._timer.start(16)
        self._last_frame = time.perf_counter()

    # ---------------- 基础工具
    def _font(self, px, bold=False):
        key = (int(px), bool(bold))
        f = self._fonts.get(key)
        if f is None:
            f = QFont("Microsoft YaHei")
            f.setPixelSize(int(px))
            f.setBold(bool(bold))
            self._fonts[key] = f
        return f

    def _layout(self):
        W, H = max(1, self.width()), max(1, self.height())
        s = min((W - 48.0) / self.VW, (H - 48.0) / self.VH)
        s = max(0.4, s)
        bx = (W - self.VW * s) / 2.0
        by = (H - self.VH * s) / 2.0
        return bx, by, s

    @staticmethod
    def _star_path(cx, cy, outer, inner, points=5, rot=-90.0):
        path = QPainterPath()
        n = points * 2
        for i in range(n):
            ang = math.radians(rot + i * 360.0 / n)
            r = outer if i % 2 == 0 else inner
            x = cx + math.cos(ang) * r
            y = cy + math.sin(ang) * r
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
        path.closeSubpath()
        return path

    def _coin_center(self):
        s = self._scale
        if self.state == "ready":
            y = self.FISH_BASE - 88.0 * s + math.sin(self._t * 2.2) * 4.0
            return self.fish_x + 84.0 * s, y
        if self.state == "tossing":
            p = clamp(self.toss_t / self.TOSS_DUR, 0.0, 1.0)
            x0, y0 = self.fish_x + 46.0 * s, self.FISH_BASE - 84.0 * s
            x1, y1 = self.fish_x + 96.0 * s, self.FISH_BASE - 108.0 * s
            xp, yp = self._apex
            h = max(20.0, (y0 + y1) * 0.5 - yp)
            x = x0 + (x1 - x0) * p + 16.0 * s * self.toss_side * math.sin(math.pi * p)
            y = y0 + (y1 - y0) * p - 4.0 * h * p * (1.0 - p)
            return x, y
        y = self.FISH_BASE - 108.0 * s + math.sin(self._t * 2.4) * 2.0
        return self.fish_x + 96.0 * s, y

    def _start_toss(self):
        if self.state == "tossing":
            return
        self.outcome = random.choice(("正", "反"))
        self.state = "tossing"
        self.toss_t = 0.0
        self.result_t = 0.0
        self.toss_side = random.choice((-1, 1))
        self._turns = random.uniform(3.7, 4.6)
        self._apex = (self.VW / 2.0 - 10.0 + self.toss_side * 14.0, random.uniform(92.0, 132.0))
        if self.outcome == "正":
            self.heads += 1
        else:
            self.tails += 1
        self.count += 1
        self._sparkles = []

    # ---------------- 逻辑
    def _step(self, dt):
        self._t += dt
        if self.state == "tossing":
            self.toss_t += dt
            if self.toss_t >= self.TOSS_DUR:
                self.state = "result"
                self.result_t = 0.0
                self._spawn_result_sparkles()
        elif self.state == "result":
            self.result_t += dt
            # 结果展示时偶尔飘一点小星光
            if self.result_t < 1.6 and random.random() < 0.12 and len(self._sparkles) < 40:
                cx, cy = self._coin_center()
                ang = random.uniform(0.0, math.tau)
                rr = random.uniform(38.0, 58.0) * self._scale
                col = (255, 222, 132) if self.outcome == "正" else (168, 214, 255)
                self._sparkles.append({
                    "x": cx + math.cos(ang) * rr, "y": cy + math.sin(ang) * rr,
                    "vx": math.cos(ang) * 14.0, "vy": math.sin(ang) * 14.0 - 22.0,
                    "age": 0.0, "ttl": random.uniform(0.45, 0.8),
                    "size": random.uniform(2.6, 4.6), "color": col,
                    "rot": random.uniform(0.0, 360.0), "vr": random.uniform(-160.0, 160.0),
                    "kind": "star",
                })
        for sp in self._sparkles:
            sp["age"] += dt
            sp["x"] += sp["vx"] * dt
            sp["y"] += sp["vy"] * dt
            sp["vy"] += 46.0 * dt
            sp["vx"] *= math.exp(-1.5 * dt)
            sp["rot"] += sp["vr"] * dt
        self._sparkles = [sp for sp in self._sparkles if sp["age"] < sp["ttl"]]

    def _spawn_result_sparkles(self):
        cx, cy = self._coin_center()
        col = (255, 224, 136) if self.outcome == "正" else (170, 216, 255)
        for _ in range(13):
            ang = random.uniform(0.0, math.tau)
            sp = random.uniform(90.0, 210.0)
            self._sparkles.append({
                "x": cx, "y": cy,
                "vx": math.cos(ang) * sp, "vy": math.sin(ang) * sp - 44.0,
                "age": 0.0, "ttl": random.uniform(0.5, 0.95),
                "size": random.uniform(3.4, 6.2),
                "color": random.choice((col, (255, 248, 220))) if self.outcome == "正" else random.choice((col, (236, 246, 255))),
                "rot": random.uniform(0.0, 360.0), "vr": random.uniform(-240.0, 240.0),
                "kind": "star",
            })
        for _ in range(3):
            ang = random.uniform(-math.pi * 0.9, -math.pi * 0.1)
            sp = random.uniform(48.0, 95.0)
            self._sparkles.append({
                "x": cx + random.uniform(-16, 16), "y": cy - 6.0,
                "vx": math.cos(ang) * sp, "vy": math.sin(ang) * sp,
                "age": 0.0, "ttl": random.uniform(0.7, 1.05),
                "size": random.uniform(12.0, 16.0), "color": (255, 152, 178),
                "rot": 0.0, "vr": 0.0, "kind": "heart",
            })

    def _on_frame(self):
        if self._closing:
            return
        now = time.perf_counter()
        dt = now - getattr(self, "_last_frame", now)
        self._last_frame = now
        dt = clamp(dt, 0.0, 0.05)
        self._step(dt)
        self.update()

    # ---------------- 输入
    def mousePressEvent(self, e):
        if e.button() == Qt.RightButton:
            self.close_game()
            return
        if e.button() == Qt.LeftButton:
            self._start_toss()
            self.update()

    def mouseMoveEvent(self, e):
        pass

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close_game()
        elif e.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            self._start_toss()
        else:
            super().keyPressEvent(e)

    def closeEvent(self, e):
        try:
            self._timer.stop()
        except Exception:
            pass
        self.unsetCursor()
        super().closeEvent(e)

    def close_game(self):
        if self._closing:
            return
        self._closing = True
        self._timer.stop()
        self.unsetCursor()
        pet = self.pet
        info = {"mode": "coin", "count": int(self.count), "last": self.outcome, "aborted": False,
                "heads": int(self.heads), "tails": int(self.tails)}
        self.close()
        try:
            self.deleteLater()
        except Exception:
            pass
        if pet is not None:
            pet._on_coin_closed(info)

    # ---------------- 绘制
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        p.fillRect(self.rect(), QColor(0, 0, 0, 1))
        bx, by, s = self._layout()
        p.save()
        p.translate(bx, by)
        p.scale(s, s)
        self._draw_scene(p)
        self._draw_hud(p)
        p.restore()
        p.end()

    def _draw_scene(self, p):
        s = self._scale
        cx, cy = self._coin_center()
        # 肥鱼的脚下阴影
        fh = 148.0 * s
        fw = fh * (self._fish_pm.width() / float(max(1, self._fish_pm.height()))) if not self._fish_pm.isNull() else 90.0
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(4, 8, 20, 58))
        p.drawEllipse(QPointF(self.fish_x, self.FISH_BASE + 4.0), fw * 0.31, 6.5)
        # 硬币在地上的投影（飞得越高越淡越小）
        ground = self.FISH_BASE + 3.0
        lift = clamp((ground - cy) / 430.0, 0.0, 1.0)
        R = 35.0 * s
        p.setBrush(_rgba(4, 8, 20, int(48.0 * (1.0 - 0.72 * lift))))
        rr = R * (1.0 - 0.30 * lift)
        p.drawEllipse(QPointF(cx, ground), rr, rr * 0.30)
        # 背后的星光
        self._draw_sparkles(p, back=True)
        self._draw_fish(p)
        # 硬币
        if self.state == "tossing":
            pp = clamp(self.toss_t / self.TOSS_DUR, 0.0, 1.0)
            ang = pp * math.tau * self._turns
            c = math.cos(ang)
            sx = max(0.10, abs(c))
            face = "正" if c >= 0.0 else "反"
            if pp >= 0.992:
                sx, face = 1.0, self.outcome
            glow = 0.25 + 0.25 * math.sin(pp * math.pi)
        elif self.state == "ready":
            ang = self._t * 1.7
            c = math.cos(ang)
            sx = max(0.16, abs(c))
            face = "正" if c >= 0.0 else "反"
            glow = 0.20
        else:
            ang = 0.0
            sx, face = 1.0, self.outcome
            pop = math.sin(math.pi * clamp(self.result_t / 0.26, 0.0, 1.0))
            glow = 0.55 + 0.20 * math.sin(self._t * 4.2) + 0.55 * pop
        self._draw_coin(p, cx, cy, sx, face, ang, glow)
        self._draw_sparkles(p, back=False)
        self._draw_result_card(p)

    def _draw_fish(self, p):
        if self._fish_pm.isNull():
            return
        s = self._scale
        fh = 148.0 * s
        pm = self._fish_pat if (self.state == "result" and not self._fish_pat.isNull()) else self._fish_pm
        fw = fh * pm.width() / float(max(1, pm.height()))
        bob = math.sin(self._t * 2.2) * 1.6
        dy = 0.0
        rot = 0.0
        sx = sy = 1.0
        if self.state == "tossing":
            pp = clamp(self.toss_t / 0.50, 0.0, 1.0)
            hop = math.sin(math.pi * pp)
            dy = -hop * 28.0 * s
            if pp < 0.24:
                q = math.sin(math.pi * pp / 0.24)
                sy, sx = 1.0 - 0.055 * q, 1.0 + 0.045 * q
            else:
                sy, sx = 1.0 + 0.035 * hop, 1.0 - 0.025 * hop
            rot = -6.0 * self.toss_side * hop
        elif self.state == "result":
            hop = math.sin(math.pi * clamp(self.result_t / 0.42, 0.0, 1.0))
            dy = -hop * 13.0 * s
        fy = self.FISH_BASE + dy + bob
        p.save()
        p.translate(self.fish_x, fy)
        p.rotate(rot)
        p.scale(sx, sy)
        p.drawPixmap(QRectF(-fw / 2.0, -fh, fw, fh), pm, QRectF(pm.rect()))
        p.restore()

    def _draw_coin(self, p, cx, cy, sx, face, angle, glow=0.0):
        s = self._scale
        R = 35.0 * s
        if face == "正":
            rim, light, inner, deep, ink = (255, 204, 96), (255, 244, 196), (250, 220, 140), (176, 102, 28), (118, 64, 12)
        else:
            rim, light, inner, deep, ink = (128, 184, 240), (226, 244, 255), (184, 222, 252), (56, 104, 184), (24, 58, 130)
        # 外发光
        if glow > 0.01:
            gg = QRadialGradient(cx, cy, R * 2.6, cx, cy, R * 0.25)
            gg.setColorAt(0.0, _rgba(rim[0], rim[1], rim[2], int(90 * glow)))
            gg.setColorAt(0.55, _rgba(rim[0], rim[1], rim[2], int(34 * glow)))
            gg.setColorAt(1.0, _rgba(rim[0], rim[1], rim[2], 0))
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(gg))
            p.drawEllipse(QPointF(cx, cy), R * 2.6, R * 2.6)
        # 硬币侧边厚度
        absx = abs(sx)
        if absx < 0.88:
            ew = (1.0 - absx) * 8.0 * s + 2.0 * s
            p.setPen(Qt.NoPen)
            p.setBrush(_rgba(deep[0], deep[1], deep[2], 238))
            p.drawRoundedRect(QRectF(cx - ew * 0.5, cy - R * 0.93, ew, R * 1.86), 3.0 * s, 3.0 * s)
            p.setPen(QPen(_rgba(light[0], light[1], light[2], 120), 1.2))
            p.drawLine(QPointF(cx - ew * 0.16, cy - R * 0.80), QPointF(cx - ew * 0.16, cy + R * 0.80))
        # 正/反面币面（横向压扁模拟旋转）
        p.save()
        p.translate(cx, cy)
        p.scale(max(0.10, absx), 1.0)
        grad = QRadialGradient(-R * 0.28, -R * 0.32, R * 1.55)
        grad.setColorAt(0.0, _rgba(light[0], light[1], light[2], 255))
        grad.setColorAt(0.58, _rgba(inner[0], inner[1], inner[2], 255))
        grad.setColorAt(1.0, _rgba(rim[0], rim[1], rim[2], 255))
        p.setPen(QPen(_rgba(deep[0], deep[1], deep[2], 236), 2.6 * s))
        p.setBrush(QBrush(grad))
        p.drawEllipse(QPointF(0.0, 0.0), R, R)
        p.setPen(QPen(_rgba(light[0], light[1], light[2], 190), 2.0 * s))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(0.0, 0.0), R * 0.80, R * 0.80)
        # 一圈小星点
        p.setPen(Qt.NoPen)
        for k in range(8):
            a = k * math.tau / 8.0 + 0.35
            p.setBrush(_rgba(deep[0], deep[1], deep[2], 125))
            p.drawPath(self._star_path(math.cos(a) * R * 0.71, math.sin(a) * R * 0.71,
                                       R * 0.105, R * 0.042, 4, math.degrees(a)))
        # 正 / 反 大字
        f = self._font(int(R * 1.04), True)
        p.setFont(f)
        p.setPen(_rgba(deep[0], deep[1], deep[2], 105))
        p.drawText(QRectF(-R + 1.6, -R + 3.0, R * 2.0, R * 2.0), Qt.AlignCenter, face)
        p.setPen(_rgba(ink[0], ink[1], ink[2], 252))
        p.drawText(QRectF(-R, -R, R * 2.0, R * 2.0), Qt.AlignCenter, face)
        # 高光弧
        p.setPen(QPen(_rgba(255, 255, 255, 150), 2.8 * s, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(QRectF(-R * 0.83, -R * 0.83, R * 1.66, R * 1.66), 112 * 16, 62 * 16)
        p.restore()

    def _draw_sparkles(self, p, back=False):
        for sp in self._sparkles:
            a = clamp(1.0 - sp["age"] / max(0.001, sp["ttl"]), 0.0, 1.0)
            if a <= 0.0:
                continue
            c = sp["color"]
            if sp["kind"] == "heart":
                f = self._font(int(sp["size"] * 1.45), True)
                p.setFont(f)
                p.setPen(_rgba(c[0], c[1], c[2], int(225 * a)))
                p.drawText(QRectF(sp["x"] - 16, sp["y"] - 16, 32, 32), Qt.AlignCenter, "♥")
                continue
            sz = sp["size"] * (0.7 + 0.5 * a)
            p.setPen(Qt.NoPen)
            p.setBrush(_rgba(c[0], c[1], c[2], int(58 * a)))
            p.drawEllipse(QPointF(sp["x"], sp["y"]), sz * 1.8, sz * 1.8)
            p.setBrush(_rgba(c[0], c[1], c[2], int(245 * a)))
            p.drawPath(self._star_path(sp["x"], sp["y"], sz * 2.1, sz * 0.72, 4, sp["rot"]))
            p.setBrush(_rgba(255, 255, 255, int(235 * a)))
            p.drawEllipse(QPointF(sp["x"], sp["y"]), sz * 0.45, sz * 0.45)

    def _draw_result_card(self, p):
        if self.state != "result" or not self.outcome:
            return
        rp = clamp(self.result_t / 0.28, 0.0, 1.0)
        ease = 1.0 - (1.0 - rp) ** 3
        sc = 0.82 + 0.18 * ease + 0.055 * math.sin(math.pi * rp) * (1.0 - rp)
        alpha = ease
        if self.outcome == "正":
            accent = (255, 220, 130)
        else:
            accent = (166, 214, 255)
        cw, ch = 436.0, 148.0
        cx, cy = self.VW / 2.0, 166.0
        p.save()
        p.translate(cx, cy)
        p.scale(sc, sc)
        p.setOpacity(alpha)
        card = QRectF(-cw / 2.0, -ch / 2.0, cw, ch)
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(6, 10, 24, 118))
        p.drawRoundedRect(card.translated(0.0, 7.0), 26.0, 26.0)
        g = QLinearGradient(0.0, -ch / 2.0, 0.0, ch / 2.0)
        g.setColorAt(0.0, _rgba(30, 42, 80, 238))
        g.setColorAt(1.0, _rgba(12, 18, 42, 238))
        p.setPen(QPen(_rgba(accent[0], accent[1], accent[2], 205), 2.4))
        p.setBrush(QBrush(g))
        p.drawRoundedRect(card, 26.0, 26.0)
        # 卡片两角的小星星
        p.setPen(Qt.NoPen)
        p.setBrush(_rgba(accent[0], accent[1], accent[2], 225))
        p.drawPath(self._star_path(-cw / 2.0 + 42.0, 0.0, 13.0, 4.8, 4, 0.0))
        p.drawPath(self._star_path(cw / 2.0 - 42.0, 0.0, 13.0, 4.8, 4, 0.0))
        # 主结果：正中 / 反面
        f = self._font(80, True)
        p.setFont(f)
        p.setPen(_rgba(8, 12, 28, 150))
        p.drawText(QRectF(-cw / 2.0, -ch / 2.0 + 11.0, cw, 94.0), Qt.AlignCenter, f"{self.outcome} 面")
        p.setPen(_rgba(accent[0], accent[1], accent[2], 252))
        p.drawText(QRectF(-cw / 2.0, -ch / 2.0 + 8.0, cw, 94.0), Qt.AlignCenter, f"{self.outcome} 面")
        f2 = self._font(17, True)
        p.setFont(f2)
        p.setPen(_rgba(232, 240, 255, 224))
        p.drawText(QRectF(-cw / 2.0, ch / 2.0 - 44.0, cw, 30.0), Qt.AlignCenter, "听硬币的，就这么定啦～")
        p.restore()

    def _draw_hud(self, p):
        if self.state == "tossing":
            txt = "硬币飞起来啦…"
        elif self.state == "result":
            txt = "再抛一次：左键 / 空格 · 右键 / Esc 退出"
        else:
            txt = "肥鱼抛硬币 · 左键 / 空格 抛一次 · 右键 / Esc 退出"
        f = self._font(14, True)
        p.setFont(f)
        fm = QFontMetrics(f)
        tw = fm.horizontalAdvance(txt)
        bx = self.VW / 2.0 - tw / 2.0 - 18.0
        by = 16.0
        bw = tw + 36.0
        p.setPen(QPen(_rgba(255, 255, 255, 64), 1.2))
        p.setBrush(_rgba(12, 18, 40, 128))
        p.drawRoundedRect(QRectF(bx, by, bw, 32.0), 16.0, 16.0)
        p.setPen(_rgba(255, 255, 255, 240))
        p.drawText(QRectF(bx, by, bw, 32.0), Qt.AlignCenter, txt)


def _rgba(r, g, b, a):
    from PyQt5.QtGui import QColor
    return QColor(int(clamp(r, 0, 255)), int(clamp(g, 0, 255)), int(clamp(b, 0, 255)), int(clamp(a, 0, 255)))


# ---------------------------------------------------------------- 自动更新（GitHub Releases）
class UpdateError(Exception):
    """带用户可读中文原因的更新异常。"""
    pass


def _ver_tuple(v):
    s = str(v or "").strip().lstrip("vV").split("-")[0]
    parts = []
    for sec in s.split("."):
        num = ""
        for ch in sec:
            if ch.isdigit():
                num += ch
            else:
                break
        parts.append(int(num) if num else 0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


def is_newer_version(latest, current):
    return _ver_tuple(latest) > _ver_tuple(current)


def _normalize_proxy(val):
    val = str(val or "").strip()
    if not val:
        return ""
    if "://" not in val:
        val = "http://" + val
    return val


def _get_proxies():
    """只认真实的 http/https 代理：环境变量优先，其次 Windows 系统代理（注册表），避免被无关 *_PROXY 变量干扰。"""
    env_val = (os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY")
               or os.environ.get("http_proxy") or os.environ.get("HTTP_PROXY"))
    if env_val:
        val = _normalize_proxy(env_val)
        return {"http": val, "https": val}
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Internet Settings") as k:
                enable, _ = winreg.QueryValueEx(k, "ProxyEnable")
                if int(enable):
                    server, _ = winreg.QueryValueEx(k, "ProxyServer")
                    server = str(server or "").strip()
                    if "=" in server:
                        m = {}
                        for part in server.split(";"):
                            if "=" in part:
                                kk, vv = part.split("=", 1)
                                m[kk.strip().lower()] = vv.strip()
                        val = m.get("https") or m.get("http")
                        if val:
                            val = _normalize_proxy(val)
                            return {"http": val, "https": val}
                    elif server:
                        val = _normalize_proxy(server)
                        return {"http": val, "https": val}
        except Exception:
            pass
    try:
        p = urllib.request.getproxies() or {}
    except Exception:
        p = {}
    val = p.get("https") or p.get("http")
    if val:
        val = _normalize_proxy(val)
        return {"http": val, "https": val}
    return {}


def _urlopen_once(req, timeout, proxies):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler(proxies or {}))
    return opener.open(req, timeout=timeout)


def friendly_network_error(exc, proxy=None):
    if isinstance(exc, UpdateError):
        return str(exc)
    if isinstance(exc, urllib.error.HTTPError):
        code = int(getattr(exc, "code", 0) or 0)
        if code == 404:
            return "GitHub 上没有找到发行版本（还没有发布 Release，或仓库地址不对）"
        if code in (401, 403, 429):
            return f"GitHub API 访问受限（HTTP {code}），可能请求太频繁，请稍后再试"
        if code >= 500:
            return f"GitHub 服务器暂时不可用（HTTP {code}），请稍后再试"
        return f"更新服务器返回错误：HTTP {code}"
    reason = getattr(exc, "reason", exc)
    text = str(reason) if reason is not None else str(exc)
    low = text.lower()
    if isinstance(reason, ssl.SSLError) or "certificate" in low or "ssl" in low:
        return "HTTPS 证书校验失败，请检查系统时间或网络代理设置"
    if isinstance(reason, socket.gaierror) or "getaddrinfo" in low or "name or service not known" in low:
        return "DNS 解析失败，请检查网络连接"
    if isinstance(reason, ConnectionRefusedError) or "connection refused" in low or "拒绝" in text:
        if proxy:
            return f"无法连接到本地代理 {proxy}，请确认代理软件已开启，或关闭系统代理后重试"
        return "目标服务器拒绝连接，请检查网络或防火墙设置"
    if isinstance(reason, (TimeoutError, socket.timeout)) or "timed out" in low or "timeout" in low:
        if proxy:
            return f"通过代理 {proxy} 连接 GitHub 超时，请检查代理节点是否可用，或稍后重试"
        return "连接 GitHub 超时，当前网络可能无法直连 GitHub，请开启代理后再试"
    if isinstance(reason, ConnectionResetError) or "reset" in low or "remote end closed" in low:
        return "连接被重置，当前网络可能无法直连 GitHub，请开启代理后再试"
    if "network is unreachable" in low or "no route to host" in low:
        return "网络不可达，请检查网络连接"
    if "tunnel connection failed" in low or "proxy" in low:
        return f"代理连接失败：{text}"
    return f"网络请求失败：{text}"


def friendly_update_error(exc):
    if isinstance(exc, UpdateError):
        return str(exc)
    if isinstance(exc, (urllib.error.HTTPError, urllib.error.URLError, socket.timeout, TimeoutError,
                        ssl.SSLError, ConnectionError, socket.gaierror)):
        return friendly_network_error(exc)
    if isinstance(exc, zipfile.BadZipFile):
        return "下载的压缩包损坏，解压失败，请重试"
    if isinstance(exc, PermissionError):
        return "没有文件写入权限，请把程序文件夹移到桌面等可写位置后重试"
    if isinstance(exc, OSError):
        if getattr(exc, "errno", None) == 28:
            return "磁盘空间不足，请清理临时目录所在磁盘后再试"
        return f"文件读写失败：{exc}"
    if isinstance(exc, (ValueError, RuntimeError)):
        return str(exc)
    return f"更新出错：{exc}"


def open_url_with_fallback(req, timeout=15):
    """优先使用系统/环境代理访问 GitHub；代理不通时自动尝试直连，并给出明确原因。"""
    proxies = _get_proxies()
    if not proxies:
        try:
            return _urlopen_once(req, timeout, {})
        except Exception as e:
            raise UpdateError(friendly_network_error(e))
    proxy_val = proxies.get("https") or proxies.get("http")
    try:
        return _urlopen_once(req, timeout, proxies)
    except urllib.error.HTTPError:
        raise
    except Exception as e1:
        try:
            return _urlopen_once(req, timeout, {})
        except Exception as e2:
            r1 = getattr(e1, "reason", e1)
            msg2 = friendly_network_error(e2)
            if isinstance(r1, (ConnectionRefusedError, TimeoutError, socket.timeout)) or \
                    "refused" in str(r1).lower() or "timed out" in str(r1).lower() or "timeout" in str(r1).lower():
                if isinstance(r1, ConnectionRefusedError) or "refused" in str(r1).lower():
                    raise UpdateError(f"无法连接到本地代理 {proxy_val}，请确认代理软件已开启；直连 GitHub 也失败了：{msg2}")
                raise UpdateError(f"通过代理 {proxy_val} 连接 GitHub 超时；直连也失败了：{msg2}")
            raise UpdateError(f"通过代理 {proxy_val} 连接失败；直连也失败了：{msg2}")


def check_for_update(current=None, timeout=15):
    current = current or APP_VERSION
    req = urllib.request.Request(RELEASES_API_URL, headers={
        "User-Agent": UPDATE_USER_AGENT,
        "Accept": "application/vnd.github+json",
    })
    resp = open_url_with_fallback(req, timeout=timeout)
    try:
        raw = resp.read()
    finally:
        try:
            resp.close()
        except Exception:
            pass
    try:
        data = json.loads(raw.decode("utf-8"))
    except Exception:
        raise UpdateError("更新服务器返回了无法识别的内容")
    tag = str(data.get("tag_name") or "").strip()
    latest = tag[1:] if tag.lower().startswith("v") else tag
    if not latest:
        raise UpdateError("Release 信息里缺少版本号")
    assets = data.get("assets") or []
    zip_assets = [a for a in assets if str(a.get("name", "")).lower().endswith(".zip")]
    asset = None
    for a in zip_assets:
        nm = str(a.get("name", "")).lower()
        if "portable" in nm or "windows" in nm or "免" in str(a.get("name", "")):
            asset = a
            break
    if asset is None and zip_assets:
        asset = zip_assets[0]
    asset_info = None
    if asset is not None:
        asset_info = {
            "name": str(asset.get("name") or "update.zip"),
            "url": asset.get("browser_download_url") or asset.get("url"),
            "size": int(asset.get("size") or 0),
        }
    return {
        "ok": True,
        "latest": latest,
        "tag": tag,
        "current": current,
        "has_update": is_newer_version(latest, current),
        "notes": str(data.get("body") or ""),
        "html_url": str(data.get("html_url") or RELEASES_PAGE_URL),
        "asset": asset_info,
        "size": int(asset.get("size") or 0) if asset is not None else 0,
    }


def find_update_root(extract_dir):
    for root, dirs, files in os.walk(extract_dir):
        if "大肥鱼桌宠.exe" in files and "_internal" in dirs:
            return root
    return None


def prepare_restart_script(exe, args, cwd, pid, bat_path):
    """生成重启脚本：等旧进程退出后，再启动一个新的桌宠进程（避免抢单实例锁）。"""
    def esc(p):
        return os.path.abspath(str(p)).replace("%", "%%")

    target = '"%s"' % esc(exe)
    for a in args or ():
        target += ' "%s"' % esc(a)
    cmdline = 'start "" /D "%s" %s' % (esc(cwd), target)
    script = (
        "@echo off\r\n"
        "chcp 65001 >nul\r\n"
        "setlocal EnableExtensions\r\n"
        ":wait\r\n"
        f'tasklist /FI "PID eq {int(pid)}" /FO CSV /NH 2>nul | findstr /C:"\\"{int(pid)}\\"" >nul\r\n'
        "if not errorlevel 1 (\r\n"
        "  ping -n 1 127.0.0.1 >nul\r\n"
        "  goto wait\r\n"
        ")\r\n"
        "ping -n 1 127.0.0.1 >nul\r\n"
        f"{cmdline}\r\n"
        "exit /b 0\r\n"
    )
    with open(bat_path, "w", encoding="utf-8", newline="") as f:
        f.write(script)
    return bat_path


def prepare_update_script(new_root, install_dir, pid, tmp_dir):
    log_path = os.path.join(tmp_dir, "update.log")

    def esc(p):
        return os.path.abspath(p).replace("%", "%%")

    bat_path = os.path.join(tmp_dir, "apply_update.bat")
    script = (
        "@echo off\r\n"
        "chcp 65001 >nul\r\n"
        "setlocal EnableExtensions\r\n"
        f'set "SRC={esc(new_root)}"\r\n'
        f'set "DST={esc(install_dir)}"\r\n'
        f'set "LOG={esc(log_path)}"\r\n'
        ":wait\r\n"
        f'tasklist /FI "PID eq {pid}" /NH 2>nul | find /I "{pid}" >nul\r\n'
        "if not errorlevel 1 (\r\n"
        "  ping -n 2 127.0.0.1 >nul\r\n"
        "  goto wait\r\n"
        ")\r\n"
        "ping -n 2 127.0.0.1 >nul\r\n"
        'robocopy "%SRC%" "%DST%" /E /IS /IT /R:5 /W:1 /NFL /NDL /NJH /NJS > "%LOG%" 2>&1\r\n'
        "if errorlevel 8 (\r\n"
        '  echo UPDATE_FAILED code=%ERRORLEVEL% >> "%LOG%"\r\n'
        '  start "" "%DST%\\大肥鱼桌宠.exe"\r\n'
        "  exit /b 1\r\n"
        ")\r\n"
        'start "" "%DST%\\大肥鱼桌宠.exe"\r\n'
        "exit /b 0\r\n"
    )
    with open(bat_path, "w", encoding="utf-8", newline="") as f:
        f.write(script)
    return bat_path


def cleanup_update_temp(max_age_days=3):
    base = tempfile.gettempdir()
    now = time.time()
    try:
        names = os.listdir(base)
    except Exception:
        return
    for nm in names:
        if not nm.startswith("ohjingjing_update_"):
            continue
        path = os.path.join(base, nm)
        try:
            if os.path.isdir(path) and now - os.path.getmtime(path) > max_age_days * 86400:
                shutil.rmtree(path, ignore_errors=True)
        except Exception:
            pass


class ReminderCard(QWidget):
    """健康提醒小卡片：显示在屏幕右上角，不抢键盘焦点；支持完成 / 10 分钟后再提醒。"""

    def __init__(self, pet, kind):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                         | Qt.WindowDoesNotAcceptFocus)
        self.pet = pet
        self.kind = kind
        self._done = False
        self._count_left = 0
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        self.setWindowTitle("大肥鱼健康提醒")
        self.setFixedWidth(404)
        self.setStyleSheet(
            "QFrame#card { background-color: #ffffff; border: 2px solid #cfe3ff; border-radius: 20px; }"
            "QLabel#title { font-family: 'Microsoft YaHei'; font-size: 18px; font-weight: bold; color: #17325a; }"
            "QLabel#sub { font-family: 'Microsoft YaHei'; font-size: 11px; color: #7a92b3; }"
            "QLabel#msg { font-family: 'Microsoft YaHei'; font-size: 13px; color: #2c4263; }"
            "QLabel#count { font-family: 'Microsoft YaHei'; font-size: 34px; font-weight: bold; color: #2f6de0; }"
            "QPushButton#primary { font-family: 'Microsoft YaHei'; font-size: 13px; font-weight: bold; color: #ffffff; "
            "background: #3f7df0; border: none; border-radius: 10px; padding: 8px 12px; }"
            "QPushButton#primary:hover { background: #2f6de0; }"
            "QPushButton#primary:disabled { background: #a9c4ef; }"
            "QPushButton#secondary { font-family: 'Microsoft YaHei'; font-size: 13px; color: #37527a; "
            "background: #f4f8ff; border: 1px solid #c9daf3; border-radius: 10px; padding: 8px 10px; }"
            "QPushButton#secondary:hover { background: #e6f0ff; }"
            "QPushButton#secondary:disabled { color: #a5b4c9; background: #f5f7fb; }"
            "QPushButton#closebtn { font-family: 'Microsoft YaHei'; font-size: 16px; color: #8da0bd; "
            "background: transparent; border: none; padding: 0px; }"
            "QPushButton#closebtn:hover { color: #3f7df0; }"
        )
        spec = REMINDER_SPECS.get(kind, REMINDER_SPECS["water"])
        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)
        card = QFrame(self)
        card.setObjectName("card")
        outer.addWidget(card)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 14, 12, 14)
        lay.setSpacing(8)

        head = QHBoxLayout()
        head.setSpacing(10)
        ic = QLabel(card)
        try:
            pm = pet._skin_pix("pat")
            ic.setPixmap(pm.scaled(58, 58, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        except Exception:
            pass
        ic.setFixedSize(60, 60)
        ic.setAlignment(Qt.AlignCenter)
        head.addWidget(ic)
        tcol = QVBoxLayout()
        tcol.setSpacing(1)
        self.lbl_title = QLabel(spec["title"], card)
        self.lbl_title.setObjectName("title")
        self.lbl_sub = QLabel(spec["sub"], card)
        self.lbl_sub.setObjectName("sub")
        tcol.addWidget(self.lbl_title)
        tcol.addWidget(self.lbl_sub)
        head.addLayout(tcol, 1)
        self.btn_close = QPushButton("×", card)
        self.btn_close.setObjectName("closebtn")
        self.btn_close.setFixedSize(24, 24)
        self.btn_close.setCursor(Qt.PointingHandCursor)
        self.btn_close.setToolTip("关闭")
        self.btn_close.clicked.connect(self.close)
        head.addWidget(self.btn_close, 0, Qt.AlignTop)
        lay.addLayout(head)

        msg_text = spec["msg"]
        if kind == "stand":
            mins = int(getattr(pet, "_stats_streak", 0.0) // 60)
            if mins >= 1:
                msg_text = f"已经连续专注 {mins} 分钟啦！起来伸个懒腰、走两步，让身体放松一下吧。"
        self.lbl_msg = QLabel(msg_text, card)
        self.lbl_msg.setObjectName("msg")
        self.lbl_msg.setWordWrap(True)
        lay.addWidget(self.lbl_msg)

        self.lbl_count = QLabel("20", card)
        self.lbl_count.setObjectName("count")
        self.lbl_count.setAlignment(Qt.AlignCenter)
        self.lbl_count.setVisible(False)
        lay.addWidget(self.lbl_count)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.btn_primary = QPushButton(spec["primary"], card)
        self.btn_primary.setObjectName("primary")
        self.btn_primary.setCursor(Qt.PointingHandCursor)
        self.btn_primary.clicked.connect(self._on_primary)
        self.btn_secondary = QPushButton(spec["secondary"], card)
        self.btn_secondary.setObjectName("secondary")
        self.btn_secondary.setCursor(Qt.PointingHandCursor)
        self.btn_secondary.clicked.connect(lambda: self._finish("snooze"))
        row.addWidget(self.btn_primary, 1)
        row.addWidget(self.btn_secondary, 0)
        lay.addLayout(row)

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._on_countdown)

    def _on_primary(self):
        if self.kind != "eye":
            self._finish("done")
            return
        if self._count_left > 0:
            return
        self._count_left = 20
        self.lbl_count.setText("20")
        self.lbl_count.setVisible(True)
        self.lbl_msg.setText("看向窗外远处，慢慢呼吸，让眼睛放松下来～")
        self.btn_primary.setEnabled(False)
        self.btn_primary.setText("远眺中… 20 秒")
        self.btn_secondary.setEnabled(False)
        self._timer.start()

    def _on_countdown(self):
        self._count_left -= 1
        if self._count_left > 0:
            self.lbl_count.setText(str(self._count_left))
            self.btn_primary.setText(f"远眺中… {self._count_left} 秒")
            return
        self.lbl_count.setText("✓")
        self._timer.stop()
        self._finish("done")

    def _finish(self, action):
        if self._done:
            return
        self._done = True
        try:
            self._timer.stop()
        except Exception:
            pass
        pet = self.pet
        kind = self.kind
        self.close()
        try:
            pet._on_reminder_event(kind, action)
        except Exception:
            pass

    def close_silent(self):
        self._done = True
        try:
            self._timer.stop()
        except Exception:
            pass
        self.close()

    def closeEvent(self, e):
        if not self._done:
            self._done = True
            try:
                self._timer.stop()
            except Exception:
                pass
            pet = self.pet
            kind = self.kind
            QTimer.singleShot(0, lambda: pet._on_reminder_event(kind, "closed"))
        super().closeEvent(e)


class ReminderSettingsDialog(QDialog):
    """健康提醒设置：久坐 / 喝水 / 护眼 的开关与间隔分钟，以及提醒时段规则。"""

    def __init__(self, pet, reminders, schedule=None):
        super().__init__(None, Qt.Dialog | Qt.WindowStaysOnTopHint | Qt.WindowTitleHint | Qt.WindowCloseButtonHint)
        self.pet = pet
        self.values = None
        self.schedule_values = None
        self.setWindowTitle("健康提醒设置")
        self.setFixedWidth(500)
        self.setStyleSheet(
            "QDialog { background-color: #ffffff; }"
            "QLabel { color: #24344f; font-family: 'Microsoft YaHei'; }"
            "QLabel#dlgtitle { font-size: 19px; font-weight: bold; color: #14284a; }"
            "QLabel#dlgsub { font-size: 12px; color: #5d7597; }"
            "QLabel#itemdesc { font-size: 12px; color: #7a90ad; }"
            "QLabel#seclbl { font-size: 13px; font-weight: bold; color: #17325a; }"
            "QFrame#item { background: #f7faff; border: 1px solid #e0ecfb; border-radius: 12px; }"
            "QCheckBox { font-family: 'Microsoft YaHei'; font-size: 14px; font-weight: bold; color: #203654; spacing: 8px; }"
            "QCheckBox#daychk { font-size: 12px; font-weight: normal; color: #2b3a55; spacing: 3px; }"
            "QCheckBox#periodchk { font-size: 13px; font-weight: bold; color: #203654; spacing: 6px; }"
            "QSpinBox, QTimeEdit { font-family: 'Microsoft YaHei'; font-size: 13px; color: #24344f; background: #ffffff; "
            "border: 1px solid #c5d7ef; border-radius: 7px; padding: 4px 8px; }"
            "QSpinBox:disabled, QTimeEdit:disabled { color: #9aa9bd; background: #f1f4f9; }"
            "QLineEdit { font-family: 'Microsoft YaHei'; font-size: 12px; color: #24344f; background: #ffffff; "
            "border: 1px solid #c5d7ef; border-radius: 7px; padding: 4px 8px; }"
            "QLineEdit:disabled { color: #9aa9bd; background: #f1f4f9; }"
            "QPushButton { font-family: 'Microsoft YaHei'; font-size: 13px; padding: 7px 16px; "
            "border-radius: 8px; border: 1px solid #c5d5ea; background: #f4f8ff; color: #2b3a55; }"
            "QPushButton:hover { background: #e3efff; }"
            "QPushButton#savebtn { background: #3f7df0; color: #ffffff; border: 1px solid #3f7df0; font-weight: bold; }"
            "QPushButton#savebtn:hover { background: #2f6de0; }"
        )
        cfg = normalize_reminders(reminders)
        sch = normalize_schedule(schedule if schedule is not None else getattr(pet, "reminder_schedule", None))
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 18)
        lay.setSpacing(10)
        title = QLabel("健康提醒", self)
        title.setObjectName("dlgtitle")
        lay.addWidget(title)
        sub = QLabel("大肥鱼会在你专注时弹出桌面小卡片，提醒你照顾自己。\n只在本机计时，不联网；提醒出现时可选择完成，或 10 分钟后再提醒。", self)
        sub.setObjectName("dlgsub")
        sub.setWordWrap(True)
        lay.addWidget(sub)

        info = [
            ("stand", "久坐提醒", "连续专注一阵后，提醒起来走动、活动身体"),
            ("water", "喝水提醒", "到点提醒喝一杯水，点「喝过了」会记入今日杯数"),
            ("eye", "护眼提醒", "每过一段时间提醒远眺 20 秒，点一下卡片会开始 20 秒倒计时"),
        ]
        self._checks = {}
        self._spins = {}
        for kind, name, desc in info:
            fr = QFrame(self)
            fr.setObjectName("item")
            v = QVBoxLayout(fr)
            v.setContentsMargins(14, 10, 14, 10)
            v.setSpacing(4)
            top = QHBoxLayout()
            chk = QCheckBox(name, fr)
            chk.setChecked(bool(cfg[kind]["on"]))
            lo, hi = REMINDER_LIMITS[kind]
            lbl_every = QLabel("每", fr)
            spin = QSpinBox(fr)
            spin.setRange(lo, hi)
            spin.setSingleStep(5)
            spin.setValue(int(cfg[kind]["min"]))
            spin.setSuffix(" 分钟")
            spin.setFixedWidth(112)
            spin.setEnabled(chk.isChecked())
            chk.toggled.connect(spin.setEnabled)
            top.addWidget(chk)
            top.addStretch(1)
            top.addWidget(lbl_every)
            top.addWidget(spin)
            v.addLayout(top)
            dl = QLabel(desc, fr)
            dl.setObjectName("itemdesc")
            dl.setWordWrap(True)
            v.addWidget(dl)
            lay.addWidget(fr)
            self._checks[kind] = chk
            self._spins[kind] = spin

        # ---- 提醒时段规则
        fr = QFrame(self)
        fr.setObjectName("item")
        sv = QVBoxLayout(fr)
        sv.setContentsMargins(14, 10, 14, 10)
        sv.setSpacing(7)
        top = QHBoxLayout()
        top.setSpacing(8)
        self.chk_sched = QCheckBox("仅在设定时段提醒", fr)
        self.chk_sched.setChecked(bool(sch["on"]))
        self.lbl_sched_hint = QLabel("其他时间不提醒，倒计时暂停", fr)
        self.lbl_sched_hint.setObjectName("itemdesc")
        top.addWidget(self.chk_sched)
        top.addWidget(self.lbl_sched_hint)
        top.addStretch(1)
        sv.addLayout(top)

        self._sched_widgets = []
        day_row = QHBoxLayout()
        day_row.setSpacing(6)
        dlbl = QLabel("提醒日", fr)
        day_row.addWidget(dlbl)
        day_row.addSpacing(4)
        self._day_checks = []
        for i, nm in enumerate(("周一", "周二", "周三", "周四", "周五", "周六", "周日")):
            cb = QCheckBox(nm, fr)
            cb.setObjectName("daychk")
            cb.setChecked(bool(sch["days"][i]))
            cb.setToolTip(nm)
            day_row.addWidget(cb)
            self._day_checks.append(cb)
            self._sched_widgets.append(cb)
        day_row.addStretch(1)
        sv.addLayout(day_row)

        self._period_checks = []
        self._period_times = []
        defaults = [(8 * 60 + 30, 11 * 60 + 30), (14 * 60, 17 * 60 + 30)]
        periods = sch["periods"]
        for idx, pname in enumerate(("时段一", "时段二")):
            has = idx < len(periods)
            s_txt = periods[idx]["start"] if has else _min_to_hhmm(defaults[idx][0])
            e_txt = periods[idx]["end"] if has else _min_to_hhmm(defaults[idx][1])
            row = QHBoxLayout()
            row.setSpacing(6)
            cb = QCheckBox(pname, fr)
            cb.setObjectName("periodchk")
            cb.setChecked(has)
            sm = _hhmm_to_min(s_txt, defaults[idx][0])
            em = _hhmm_to_min(e_txt, defaults[idx][1])
            st = QTimeEdit(QTime(sm // 60, sm % 60), fr)
            en = QTimeEdit(QTime(em // 60, em % 60), fr)
            for te in (st, en):
                te.setDisplayFormat("HH:mm")
                te.setFixedWidth(86)
                te.setEnabled(has)
            cb.toggled.connect(st.setEnabled)
            cb.toggled.connect(en.setEnabled)
            row.addWidget(cb)
            row.addSpacing(4)
            row.addWidget(st)
            row.addWidget(QLabel("至", fr))
            row.addWidget(en)
            row.addStretch(1)
            sv.addLayout(row)
            self._period_checks.append(cb)
            self._period_times.append((st, en))
            self._sched_widgets.extend([cb, st, en])

        self.chk_holidays = QCheckBox("法定节假日也提醒（内置 2026–2027 年放假安排）", fr)
        self.chk_holidays.setObjectName("periodchk")
        self.chk_holidays.setChecked(bool(sch["holidays"]))
        sv.addWidget(self.chk_holidays)
        self._sched_widgets.append(self.chk_holidays)

        extra_row = QHBoxLayout()
        extra_row.setSpacing(6)
        elbl = QLabel("额外提醒日", fr)
        extra_row.addWidget(elbl)
        self.edit_extra = QLineEdit(fr)
        self.edit_extra.setPlaceholderText("选填，如 2028-01-01, 2028-02-05")
        self.edit_extra.setText(", ".join(sch.get("extra_dates") or []))
        extra_row.addWidget(self.edit_extra, 1)
        sv.addLayout(extra_row)
        self._sched_widgets.append(self.edit_extra)
        self.lbl_sched_extra_hint = QLabel("额外提醒日按此时段提醒，多个日期用逗号隔开", fr)
        self.lbl_sched_extra_hint.setObjectName("itemdesc")
        sv.addWidget(self.lbl_sched_extra_hint)
        self.chk_sched.toggled.connect(self._set_schedule_enabled)
        self._set_schedule_enabled(self.chk_sched.isChecked())
        lay.addWidget(fr)

        lay.addSpacing(2)
        row = QHBoxLayout()
        row.setSpacing(8)
        btn_reset = QPushButton("恢复默认", self)
        btn_reset.clicked.connect(self._restore_defaults)
        row.addWidget(btn_reset)
        row.addStretch(1)
        btn_cancel = QPushButton("取消", self)
        btn_cancel.clicked.connect(self.reject)
        btn_save = QPushButton("保存", self)
        btn_save.setObjectName("savebtn")
        btn_save.setDefault(True)
        btn_save.clicked.connect(self._on_save)
        row.addWidget(btn_cancel)
        row.addWidget(btn_save)
        lay.addLayout(row)

        self.adjustSize()
        geo = QApplication.primaryScreen().availableGeometry()
        self.move(geo.center().x() - self.width() // 2, geo.center().y() - self.height() // 2)

    def _set_schedule_enabled(self, on=False):
        on = bool(on)
        for cb in self._day_checks:
            cb.setEnabled(on)
        for i, cb in enumerate(self._period_checks):
            cb.setEnabled(on)
            st, en = self._period_times[i]
            st.setEnabled(on and cb.isChecked())
            en.setEnabled(on and cb.isChecked())
        self.chk_holidays.setEnabled(on)
        self.edit_extra.setEnabled(on)

    def _restore_defaults(self):
        for k, d in DEFAULT_REMINDERS.items():
            self._checks[k].setChecked(bool(d["on"]))
            self._spins[k].setValue(int(d["min"]))
        dsch = normalize_schedule(None)
        self.chk_sched.setChecked(True)
        for i, cb in enumerate(self._day_checks):
            cb.setChecked(bool(dsch["days"][i]))
        for i, (st, en) in enumerate(self._period_times):
            p = dsch["periods"][i]
            sm = _hhmm_to_min(p["start"], 8 * 60 + 30)
            em = _hhmm_to_min(p["end"], 11 * 60 + 30)
            self._period_checks[i].setChecked(True)
            st.setTime(QTime(sm // 60, sm % 60))
            en.setTime(QTime(em // 60, em % 60))
        self.chk_holidays.setChecked(True)
        self.edit_extra.setText("")
        self._set_schedule_enabled(True)

    def _on_save(self):
        vals = {}
        for k in ("stand", "water", "eye"):
            vals[k] = {"on": bool(self._checks[k].isChecked()), "min": int(self._spins[k].value())}
        sch_on = bool(self.chk_sched.isChecked())
        days = [bool(cb.isChecked()) for cb in self._day_checks]
        periods = []
        for idx, (st, en) in enumerate(self._period_times):
            if not self._period_checks[idx].isChecked():
                continue
            sm = st.time().hour() * 60 + st.time().minute()
            em = en.time().hour() * 60 + en.time().minute()
            if em <= sm:
                if sch_on:
                    QMessageBox.warning(self, "时间设置不对",
                                        f"「时段{'一二'[idx]}」的结束时间要晚于开始时间哦。")
                    return
                continue
            periods.append({"start": _min_to_hhmm(sm), "end": _min_to_hhmm(em)})
        if sch_on:
            if not periods:
                QMessageBox.warning(self, "没有提醒时段",
                                    "至少勾选一个提醒时段，或取消「仅在设定时段提醒」。")
                return
            if not any(days) and not self.chk_holidays.isChecked():
                QMessageBox.warning(self, "没有提醒日",
                                    "至少勾选一个提醒日，或勾选「法定节假日也提醒」。")
                return
        try:
            extra = parse_extra_dates(self.edit_extra.text())
        except ValueError as ex:
            QMessageBox.warning(self, "日期格式不对",
                                f"额外提醒日期格式不对：{ex}\n请按 YYYY-MM-DD 填写，例如 2028-01-01，多个用逗号隔开。")
            return
        self.schedule_values = normalize_schedule({
            "on": sch_on, "days": days, "periods": periods,
            "holidays": bool(self.chk_holidays.isChecked()), "extra_dates": extra,
        })
        self.values = normalize_reminders(vals)
        self.accept()


class HourlyChart(QWidget):
    """今日 0~23 点活跃时长柱状图。"""

    def __init__(self, hourly, highlight_hour=None, parent=None):
        super().__init__(parent)
        vals = list(hourly or [])
        vals = [float(v or 0.0) / 60.0 for v in vals[:24]] + [0.0] * max(0, 24 - len(vals))
        self.vals = vals[:24]   # 秒 → 分钟
        self.highlight = time.localtime().tm_hour if highlight_hour is None else int(highlight_hour)
        self.setFixedHeight(132)
        self.setMinimumWidth(300)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        W, H = max(1, self.width()), max(1, self.height())
        p.setPen(QPen(QColor("#d9e7fa"), 1))
        p.setBrush(QColor("#ffffff"))
        p.drawRoundedRect(QRectF(0.5, 0.5, W - 1.0, H - 1.0), 14, 14)
        left, right, top, bottom = 36.0, 14.0, 20.0, 22.0
        pw, ph = W - left - right, H - top - bottom
        maxv = max(60.0, max(self.vals))
        maxv = math.ceil(maxv / 30.0) * 30.0
        p.setFont(QFont("Microsoft YaHei", 8))
        for frac in (0.0, 0.5, 1.0):
            y = top + ph * (1.0 - frac)
            p.setPen(QPen(QColor("#e8f0fb"), 1, Qt.DashLine))
            p.drawLine(int(left), int(y), int(W - right), int(y))
            p.setPen(QColor("#8aa0bf"))
            p.drawText(QRectF(2, y - 8, left - 7, 16), Qt.AlignRight | Qt.AlignVCenter,
                       f"{int(maxv * frac)}")
        n = 24
        gap = 2.0
        bw = max(2.0, (pw - gap * (n - 1)) / n)
        for i, v in enumerate(self.vals):
            x = left + i * (bw + gap)
            hh = ph * (v / maxv) if maxv > 0 else 0.0
            p.setPen(Qt.NoPen)
            if hh > 0.4:
                col = QColor("#3f7df0") if i == self.highlight else QColor("#8fbcf9")
                p.setBrush(col)
                p.drawRoundedRect(QRectF(x, top + ph - hh, bw, max(hh, 2.0)), 2.5, 2.5)
            else:
                p.setBrush(QColor("#e4edfa"))
                p.drawRoundedRect(QRectF(x, top + ph - 2.0, bw, 2.0), 1.0, 1.0)
        p.setPen(QColor("#7c92b0"))
        for i in (0, 3, 6, 9, 12, 15, 18, 21, 23):
            x = left + i * (bw + gap) + bw / 2.0
            rx = clamp(x - 18.0, 0.0, W - 36.0)
            txt = f"{i}时" if i in (0, 12) else str(i)
            p.drawText(QRectF(rx, H - bottom + 4.0, 36.0, 14.0), Qt.AlignHCenter | Qt.AlignVCenter, txt)
        p.end()


class WeeklyChart(QWidget):
    """最近 7 天陪伴时长趋势柱状图。"""

    def __init__(self, week, parent=None):
        super().__init__(parent)
        self.week = list(week or [])   # [{label, weekday, minutes, today}]
        self.setFixedHeight(170)
        self.setMinimumWidth(300)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        W, H = max(1, self.width()), max(1, self.height())
        p.setPen(QPen(QColor("#d9e7fa"), 1))
        p.setBrush(QColor("#ffffff"))
        p.drawRoundedRect(QRectF(0.5, 0.5, W - 1.0, H - 1.0), 14, 14)
        left, right, top, bottom = 36.0, 16.0, 26.0, 44.0
        pw, ph = W - left - right, H - top - bottom
        vals = [float(d.get("minutes", 0.0) or 0.0) for d in self.week]
        maxv = max([60.0] + vals)
        maxv = math.ceil(maxv / 30.0) * 30.0
        p.setFont(QFont("Microsoft YaHei", 8))
        for frac in (0.0, 0.5, 1.0):
            y = top + ph * (1.0 - frac)
            p.setPen(QPen(QColor("#e8f0fb"), 1, Qt.DashLine))
            p.drawLine(int(left), int(y), int(W - right), int(y))
            p.setPen(QColor("#8aa0bf"))
            p.drawText(QRectF(2, y - 8, left - 7, 16), Qt.AlignRight | Qt.AlignVCenter,
                       f"{int(maxv * frac)}")
        p.setPen(QColor("#8aa0bf"))
        p.drawText(QRectF(8, 4, 80, 14), Qt.AlignLeft | Qt.AlignVCenter, "陪伴（分钟）")
        if not self.week or max(vals) <= 0.0:
            p.setFont(QFont("Microsoft YaHei", 10))
            p.setPen(QColor("#93a8c4"))
            p.drawText(QRectF(left, top, pw, ph), Qt.AlignCenter, "还没有陪伴记录，和大肥鱼待一会儿吧～")
        n = max(1, len(self.week))
        slot = pw / n
        bw = min(46.0, slot * 0.46)
        for i, item in enumerate(self.week):
            cx = left + slot * (i + 0.5)
            v = float(item.get("minutes", 0.0) or 0.0)
            hh = ph * (v / maxv) if maxv > 0 else 0.0
            today = bool(item.get("today"))
            p.setPen(Qt.NoPen)
            if hh > 0.4:
                p.setBrush(QColor("#3f7df0") if today else QColor("#a6c9fb"))
                p.drawRoundedRect(QRectF(cx - bw / 2.0, top + ph - hh, bw, max(hh, 2.0)), 5, 5)
                p.setFont(QFont("Microsoft YaHei", 8, QFont.Bold if today else QFont.Normal))
                p.setPen(QColor("#2f6de0") if today else QColor("#6f88a8"))
                txt = fmt_minutes(v * 60.0)
                p.drawText(QRectF(cx - 42.0, top + ph - hh - 16.0, 84.0, 14.0),
                           Qt.AlignHCenter | Qt.AlignVCenter, txt)
            else:
                p.setBrush(QColor("#e4edfa"))
                p.drawRoundedRect(QRectF(cx - bw / 2.0, top + ph - 2.0, bw, 2.0), 1, 1)
            p.setFont(QFont("Microsoft YaHei", 8, QFont.Bold if today else QFont.Normal))
            p.setPen(QColor("#24344f") if today else QColor("#6f88a8"))
            p.drawText(QRectF(cx - slot / 2.0, H - bottom + 6.0, slot, 15.0),
                       Qt.AlignHCenter | Qt.AlignVCenter, str(item.get("label", "")))
            p.setFont(QFont("Microsoft YaHei", 8))
            p.setPen(QColor("#3f7df0") if today else QColor("#93a8c4"))
            p.drawText(QRectF(cx - slot / 2.0, H - bottom + 22.0, slot, 14.0),
                       Qt.AlignHCenter | Qt.AlignVCenter, str(item.get("weekday", "")))
        p.end()


class ReportDialog(QDialog):
    """今日陪伴报告：陪伴/专注/休息时长、活跃时段、7 天趋势、互动统计，支持导出 CSV。"""

    CSV_GAMES = ("rice", "whack", "breakout", "magic", "badminton", "bomb", "sling")

    def __init__(self, pet):
        super().__init__(None, Qt.Dialog | Qt.WindowStaysOnTopHint | Qt.WindowTitleHint | Qt.WindowCloseButtonHint)
        self.pet = pet
        self._today = today_key()
        self.setWindowTitle("今日陪伴报告")
        self.setFixedWidth(760)
        self.setStyleSheet(
            "QDialog { background-color: #f3f8ff; }"
            "QLabel { color: #24344f; font-family: 'Microsoft YaHei'; }"
            "QFrame#card { background: #ffffff; border: 1px solid #d9e7fa; border-radius: 14px; }"
            "QPushButton { font-family: 'Microsoft YaHei'; font-size: 13px; padding: 7px 16px; "
            "border-radius: 8px; border: 1px solid #c5d5ea; background: #ffffff; color: #2b3a55; }"
            "QPushButton:hover { background: #e9f2ff; }"
            "QPushButton#exportbtn { background: #3f7df0; color: #ffffff; border: 1px solid #3f7df0; font-weight: bold; }"
            "QPushButton#exportbtn:hover { background: #2f6de0; }"
        )
        d = pet._stats_day_data(self._today)
        now = datetime.date.today()
        wd = "一二三四五六日"[now.weekday()]
        companion = float(d.get("companion", 0.0) or 0.0)
        active = float(d.get("active", 0.0) or 0.0)
        longest = float(d.get("longest_focus", 0.0) or 0.0)
        rests = int(d.get("rests", 0) or 0)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 18, 22, 16)
        lay.setSpacing(9)

        # 标题
        head = QHBoxLayout()
        tcol = QVBoxLayout()
        tcol.setSpacing(2)
        title = QLabel("今日陪伴报告", self)
        title.setStyleSheet("font-size: 23px; font-weight: bold; color: #14284a;")
        datelbl = QLabel(f"{now.year}年{now.month}月{now.day}日 · 星期{wd} · 大肥鱼陪伴记录", self)
        datelbl.setStyleSheet("font-size: 12px; color: #627a9c;")
        tcol.addWidget(title)
        tcol.addWidget(datelbl)
        head.addLayout(tcol)
        head.addStretch(1)
        if companion < 60:
            greet = "刚见面不久，今天也请多关照～"
        elif companion < 180:
            greet = "有肥鱼陪着，今天不孤单～"
        else:
            greet = "今天也辛苦啦，肥鱼一直在你身边～"
        gl = QLabel(greet, self)
        gl.setStyleSheet("font-size: 12px; color: #3f7df0; background: #e8f1ff; border-radius: 10px; padding: 5px 10px;")
        head.addWidget(gl, 0, Qt.AlignVCenter)
        lay.addLayout(head)

        # 四个核心指标
        metrics = QHBoxLayout()
        metrics.setSpacing(10)
        cards = [
            ("陪伴时长", fmt_minutes(companion), "今天大肥鱼一直陪着你", "#1f5fd6"),
            ("最长连续专注", fmt_minutes(longest), "连续在电脑前的时间", "#1f5fd6"),
            ("今日休息", f"{rests} 次", "离开电脑 3 分钟以上", "#e58a2b"),
            ("活跃时长", fmt_minutes(active), "键鼠有活动的时段", "#1f5fd6"),
        ]
        for cap, val, sub, col in cards:
            fr = QFrame(self)
            fr.setObjectName("card")
            v = QVBoxLayout(fr)
            v.setContentsMargins(14, 9, 14, 9)
            v.setSpacing(1)
            c1 = QLabel(cap, fr)
            c1.setStyleSheet("font-size: 12px; color: #667d9c;")
            c2 = QLabel(val, fr)
            c2.setStyleSheet(f"font-size: 19px; font-weight: bold; color: {col};")
            c3 = QLabel(sub, fr)
            c3.setStyleSheet("font-size: 10px; color: #93a8c4;")
            v.addWidget(c1)
            v.addWidget(c2)
            v.addWidget(c3)
            metrics.addWidget(fr, 1)
        lay.addLayout(metrics)

        # 活跃时段
        l1 = QLabel("活跃时段分布（分钟 · 今天 0–23 点）", self)
        l1.setStyleSheet("font-size: 13px; font-weight: bold; color: #17325a;")
        lay.addWidget(l1)
        hourly = d.get("hourly") if isinstance(d.get("hourly"), list) else [0.0] * 24
        lay.addWidget(HourlyChart(hourly, time.localtime().tm_hour, self))

        # 最近 7 天趋势
        l2 = QLabel("最近 7 天陪伴时长趋势", self)
        l2.setStyleSheet("font-size: 13px; font-weight: bold; color: #17325a;")
        lay.addWidget(l2)
        week = []
        days_map = pet.stats.get("days", {})
        for off in range(-6, 1):
            dt = now + datetime.timedelta(days=off)
            key = dt.strftime("%Y-%m-%d")
            rec = d if key == self._today else merge_day_stats(days_map.get(key))
            week.append({
                "label": dt.strftime("%m/%d"),
                "weekday": "今天" if off == 0 else "周" + "一二三四五六日"[dt.weekday()],
                "minutes": float(rec.get("companion", 0.0) or 0.0) / 60.0,
                "today": off == 0,
            })
        lay.addWidget(WeeklyChart(week, self))

        # 今日互动
        fr = QFrame(self)
        fr.setObjectName("card")
        v = QVBoxLayout(fr)
        v.setContentsMargins(14, 10, 14, 10)
        v.setSpacing(6)
        t = QLabel("今日互动", fr)
        t.setStyleSheet("font-size: 13px; font-weight: bold; color: #17325a;")
        v.addWidget(t)
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(5)
        stats_items = [
            ("投喂", f"{int(d.get('feeds', 0) or 0)} 次"),
            ("小游戏", f"{int(d.get('games', 0) or 0)} 局"),
            ("抛硬币", f"{int(d.get('coin_flips', 0) or 0)} 次（正 {int(d.get('coin_heads', 0) or 0)} / 反 {int(d.get('coin_tails', 0) or 0)}）"),
            ("喝水", f"{int(d.get('water', 0) or 0)} 杯"),
            ("久坐起身", f"{int(d.get('stand', 0) or 0)} 次"),
            ("护眼放松", f"{int(d.get('eye', 0) or 0)} 次"),
        ]
        for idx, (cap, val) in enumerate(stats_items):
            cell = QWidget(fr)
            h = QHBoxLayout(cell)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(6)
            a = QLabel(cap + "：", cell)
            a.setStyleSheet("font-size: 12px; color: #667d9c;")
            b = QLabel(val, cell)
            b.setStyleSheet("font-size: 13px; font-weight: bold; color: #24344f;")
            h.addWidget(a)
            h.addWidget(b)
            h.addStretch(1)
            grid.addWidget(cell, idx // 3, idx % 3)
        v.addLayout(grid)
        rounds = d.get("game_rounds") if isinstance(d.get("game_rounds"), dict) else {}
        bests = d.get("game_best") if isinstance(d.get("game_best"), dict) else {}
        parts = []
        for g in self.CSV_GAMES:
            n = int(rounds.get(g, 0) or 0)
            if n > 0:
                parts.append(f"{GAME_LABELS.get(g, g)} {n} 局（最高 {int(bests.get(g, 0) or 0)}）")
        detail = ("游戏明细：" + " · ".join(parts)) if parts else "今天还没玩小游戏，右键菜单里可以选一个～"
        dl = QLabel(detail, fr)
        dl.setWordWrap(True)
        dl.setStyleSheet("font-size: 12px; color: #556b8a;")
        v.addWidget(dl)
        lay.addWidget(fr)

        # 底部按钮
        row = QHBoxLayout()
        row.setSpacing(8)
        self.status = QLabel("", self)
        self.status.setStyleSheet("font-size: 11px; color: #2f8f5b;")
        self.status.setWordWrap(True)
        row.addWidget(self.status, 1)
        btn_export = QPushButton("导出 CSV", self)
        btn_export.setObjectName("exportbtn")
        btn_export.setCursor(Qt.PointingHandCursor)
        btn_export.clicked.connect(self._on_export)
        btn_close = QPushButton("关闭", self)
        btn_close.setCursor(Qt.PointingHandCursor)
        btn_close.clicked.connect(self.accept)
        row.addWidget(btn_export)
        row.addWidget(btn_close)
        lay.addLayout(row)

        self.adjustSize()
        geo = QApplication.primaryScreen().availableGeometry()
        x = geo.center().x() - self.width() // 2
        y = geo.center().y() - self.height() // 2
        x = max(geo.left() + 8, min(x, geo.right() - self.width() - 8))
        y = max(geo.top() + 8, min(y, geo.bottom() - self.height() - 8))
        self.move(int(x), int(y))

    def write_csv(self, path):
        import csv
        days = self.pet.stats.get("days", {})
        keys = sorted(k for k in days.keys() if isinstance(k, str) and len(k) == 10)
        if self._today not in keys:
            keys.append(self._today)
            keys.sort()
        header = ["日期", "陪伴分钟", "活跃分钟", "最长连续专注分钟", "休息次数",
                  "投喂次数", "小游戏局数", "抛硬币次数", "正面次数", "反面次数",
                  "喝水杯数", "久坐起身次数", "护眼次数"]
        for g in self.CSV_GAMES:
            label = GAME_LABELS.get(g, g)
            header.extend([f"{label}局数", f"{label}最高分"])
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(header)
            for k in keys:
                d = self.pet._stats_day_data(k) if k == self._today else merge_day_stats(days.get(k))
                rounds = d.get("game_rounds") if isinstance(d.get("game_rounds"), dict) else {}
                bests = d.get("game_best") if isinstance(d.get("game_best"), dict) else {}
                row = [
                    k,
                    f"{float(d.get('companion', 0.0) or 0.0) / 60.0:.1f}",
                    f"{float(d.get('active', 0.0) or 0.0) / 60.0:.1f}",
                    f"{float(d.get('longest_focus', 0.0) or 0.0) / 60.0:.1f}",
                    int(d.get("rests", 0) or 0),
                    int(d.get("feeds", 0) or 0),
                    int(d.get("games", 0) or 0),
                    int(d.get("coin_flips", 0) or 0),
                    int(d.get("coin_heads", 0) or 0),
                    int(d.get("coin_tails", 0) or 0),
                    int(d.get("water", 0) or 0),
                    int(d.get("stand", 0) or 0),
                    int(d.get("eye", 0) or 0),
                ]
                for g in self.CSV_GAMES:
                    row.extend([int(rounds.get(g, 0) or 0), int(bests.get(g, 0) or 0)])
                w.writerow(row)
        return path

    def _on_export(self):
        desktop = os.path.join(os.path.expanduser("~"), "Desktop")
        base = desktop if os.path.isdir(desktop) else os.path.expanduser("~")
        default = os.path.join(base, f"大肥鱼陪伴统计_{self._today}.csv")
        path, _ = QFileDialog.getSaveFileName(self, "导出陪伴统计", default, "CSV 文件 (*.csv)")
        if not path:
            return
        if not path.lower().endswith(".csv"):
            path += ".csv"
        try:
            self.pet._flush_stats()
            self.write_csv(path)
        except Exception as ex:
            QMessageBox.warning(self, "导出失败", f"写入 CSV 时出错了：\n{ex}")
            return
        self.status.setText(f"已导出到 {path}")
        QMessageBox.information(self, "导出成功", f"陪伴统计已导出到：\n{path}")


class UpdateDialog(QDialog):
    """发现新版本提示 / 下载进度 / 失败原因 / 重试。"""

    def __init__(self, pet, info):
        super().__init__(None, Qt.Dialog | Qt.WindowStaysOnTopHint | Qt.WindowTitleHint | Qt.WindowCloseButtonHint)
        self.pet = pet
        self.info = info or {}
        self.dismissed = True
        self._started = False
        self._tmp_dir = None
        self._state = {"phase": "idle"}
        self.setWindowTitle(f"发现新版本 v{self.info.get('latest', '')}")
        self.setFixedWidth(470)
        self.setStyleSheet(
            "QDialog { background-color: #ffffff; }"
            "QLabel { color: #24344f; font-family: 'Microsoft YaHei'; }"
            "QPushButton { font-family: 'Microsoft YaHei'; font-size: 13px; padding: 7px 16px; "
            "border-radius: 8px; border: 1px solid #c5d5ea; background: #f4f8ff; color: #2b3a55; }"
            "QPushButton:hover { background: #e3efff; }"
            "QPushButton:disabled { color: #9aa9bd; background: #f2f4f8; }"
            "QProgressBar { border: 1px solid #c5d5ea; border-radius: 7px; height: 16px; background: #f2f6fc; text-align: center; }"
            "QProgressBar::chunk { background-color: #4f8ef7; border-radius: 6px; }"
        )
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(10)
        latest = self.info.get("latest", "")
        cur = self.info.get("current", APP_VERSION)
        title = QLabel(f"发现新版本  v{latest}")
        title.setStyleSheet("font-size: 19px; font-weight: bold; color: #14284a;")
        lay.addWidget(title)
        size_mb = float(self.info.get("size") or 0) / 1048576.0
        sub_txt = f"当前版本 v{cur}  →  最新版本 v{latest}"
        if size_mb > 0:
            sub_txt += f"    安装包约 {size_mb:.1f} MB"
        if not getattr(sys, "frozen", False):
            sub_txt += "\n（当前为源码运行，自动覆盖升级仅支持免 Python 打包版）"
        sub = QLabel(sub_txt)
        sub.setStyleSheet("font-size: 12px; color: #556b8a;")
        sub.setWordWrap(True)
        lay.addWidget(sub)
        notes_txt = (self.info.get("notes") or "").strip()
        if notes_txt:
            if len(notes_txt) > 420:
                notes_txt = notes_txt[:420].rstrip() + "…"
            notes = QLabel(notes_txt)
            notes.setWordWrap(True)
            notes.setTextInteractionFlags(Qt.TextSelectableByMouse)
            notes.setStyleSheet(
                "font-size: 12px; color: #34496a; background: #f6f9ff; border: 1px solid #e3edf9; "
                "border-radius: 8px; padding: 8px;"
            )
            lay.addWidget(notes)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.status.setStyleSheet("font-size: 12px; color: #4b6285;")
        self.status.setVisible(False)
        lay.addWidget(self.status)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setVisible(False)
        lay.addWidget(self.progress)
        row = QHBoxLayout()
        row.addStretch(1)
        self.btn_later = QPushButton("稍后提醒")
        self.btn_go = QPushButton("立即更新" if getattr(sys, "frozen", False) else "打开发布页")
        self.btn_go.setStyleSheet(
            "QPushButton { background: #3f7df0; color: #ffffff; border: 1px solid #3f7df0; font-weight: bold; }"
            "QPushButton:hover { background: #2f6de0; }"
            "QPushButton:disabled { color: #d8e4f8; background: #9db9ea; border-color: #9db9ea; }"
        )
        self.btn_later.clicked.connect(self._on_later)
        self.btn_go.clicked.connect(self._on_go)
        row.addWidget(self.btn_later)
        row.addWidget(self.btn_go)
        lay.addLayout(row)
        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(120)
        self._poll_timer.timeout.connect(self._poll)

    def _on_later(self):
        self.dismissed = True
        self.close()

    def _on_go(self):
        if not getattr(sys, "frozen", False):
            webbrowser.open(self.info.get("html_url") or RELEASES_PAGE_URL)
            self.dismissed = True
            self.close()
            return
        if self._started:
            return
        self._start_download()

    def _start_download(self):
        asset = self.info.get("asset") or {}
        if not asset.get("url"):
            self._show_error("这个新版本没有提供可下载的 zip 安装包")
            return
        self.dismissed = False
        self._started = True
        self.btn_go.setEnabled(False)
        self.btn_later.setEnabled(False)
        self.progress.setVisible(True)
        self.progress.setValue(0)
        self.status.setVisible(True)
        self.status.setStyleSheet("font-size: 12px; color: #4b6285;")
        self.status.setText("准备下载…")
        self._state = {
            "phase": "downloading", "pct": 0.0, "got": 0,
            "total": int(asset.get("size") or self.info.get("size") or 0), "error": None,
        }
        threading.Thread(target=self._download_worker, daemon=True, name="update-download").start()
        self._poll_timer.start()

    def _download_worker(self):
        tmp = None
        try:
            tmp = tempfile.mkdtemp(prefix="ohjingjing_update_")
            self._tmp_dir = tmp
            zip_path = os.path.join(tmp, "update.zip")
            asset = self.info.get("asset") or {}
            url = asset.get("url")
            if not url:
                raise UpdateError("这个新版本没有提供可下载的 zip 安装包")
            total = int(asset.get("size") or self.info.get("size") or 0)
            self._state["total"] = total
            req = urllib.request.Request(url, headers={"User-Agent": UPDATE_USER_AGENT})
            resp = open_url_with_fallback(req, timeout=25)
            try:
                got = 0
                last_t = time.perf_counter()
                with open(zip_path, "wb") as f:
                    while True:
                        chunk = resp.read(64 * 1024)
                        if not chunk:
                            break
                        f.write(chunk)
                        got += len(chunk)
                        now = time.perf_counter()
                        if now - last_t >= 0.08 or (total > 0 and got >= total):
                            last_t = now
                            self._state["got"] = got
                            if total > 0:
                                self._state["pct"] = clamp(got * 100.0 / total, 0.0, 99.9)
            finally:
                try:
                    resp.close()
                except Exception:
                    pass
            self._state["got"] = got
            if got < 64 or not zipfile.is_zipfile(zip_path):
                raise UpdateError("下载到的文件不是有效的 zip 压缩包，可能下载被中断，请重试")
            self._state["phase"] = "extracting"
            self._state["pct"] = 100.0
            extract_dir = os.path.join(tmp, "extracted")
            os.makedirs(extract_dir, exist_ok=True)
            with zipfile.ZipFile(zip_path) as zf:
                base_real = os.path.realpath(extract_dir)
                for name in zf.namelist():
                    target = os.path.realpath(os.path.join(extract_dir, name))
                    if not (target == base_real or target.startswith(base_real + os.sep)):
                        raise UpdateError("压缩包内文件路径异常，已中止更新")
                zf.extractall(extract_dir)
            self._state["phase"] = "locating"
            new_root = find_update_root(extract_dir)
            if new_root is None:
                raise UpdateError("压缩包里没有找到「大肥鱼桌宠.exe」和「_internal」，不是新版免 Python 包")
            self._state["new_root"] = new_root
            self._state["tmp"] = tmp
            self._state["phase"] = "ready"
        except Exception as e:
            if tmp is not None:
                self._state["tmp"] = tmp
            self._state["phase"] = "error"
            self._state["error"] = friendly_update_error(e)

    def _poll(self):
        st = self._state
        phase = st.get("phase")
        if phase == "downloading":
            got = float(st.get("got", 0) or 0)
            total = float(st.get("total", 0) or 0)
            if total > 0:
                pct = clamp(got * 100.0 / total, 0.0, 99.0)
                self.progress.setValue(int(pct))
                self.status.setText(
                    f"正在下载 v{self.info.get('latest', '')} … {got / 1048576.0:.1f} / {total / 1048576.0:.1f} MB（{pct:.0f}%）"
                )
            else:
                self.status.setText(f"正在下载 v{self.info.get('latest', '')} … {got / 1048576.0:.1f} MB")
        elif phase == "extracting":
            self.progress.setValue(100)
            self.status.setText("下载完成，正在解压新版本…")
        elif phase == "locating":
            self.status.setText("正在校验新版文件…")
        elif phase == "ready":
            self._poll_timer.stop()
            self.progress.setValue(100)
            self.status.setText("正在关闭旧版本并重启更新，请稍候…")
            try:
                QApplication.processEvents()
            except Exception:
                pass
            try:
                self.pet._apply_update_and_restart(st.get("new_root"), st.get("tmp"))
            except Exception as e:
                self._show_error(friendly_update_error(e))
            else:
                self.accept()
        elif phase == "error":
            self._poll_timer.stop()
            self._show_error(st.get("error") or "更新失败")

    def _show_error(self, reason):
        self.dismissed = True
        self._started = False
        self.progress.setVisible(False)
        self.status.setVisible(True)
        self.status.setStyleSheet("font-size: 12px; color: #c0392b;")
        self.status.setText(f"更新失败：{reason}")
        self.btn_go.setText("重试")
        self.btn_go.setEnabled(True)
        self.btn_later.setText("关闭")
        self.btn_later.setEnabled(True)
        if self._tmp_dir:
            shutil.rmtree(self._tmp_dir, ignore_errors=True)
            self._tmp_dir = None

    def closeEvent(self, e):
        phase = self._state.get("phase")
        if self._started and phase not in ("error", "ready", "idle"):
            # 下载/解压中不允许直接关掉，避免留下半截文件或线程异常
            e.ignore()
            return
        self._poll_timer.stop()
        if phase == "error" and self._tmp_dir:
            shutil.rmtree(self._tmp_dir, ignore_errors=True)
        super().closeEvent(e)


def main():
    import tempfile
    from PyQt5.QtCore import QLockFile

    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    # 单实例：已经有一只大肥鱼在桌面上时，不再重复启动
    lock = QLockFile(os.path.join(tempfile.gettempdir(), "ohjingjing_pet.lock"))
    if not lock.tryLock(0):
        return
    win = PetWindow()
    win.show()
    win.raise_()
    win.start_auto_update()
    sys.exit(app.exec_())


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        import traceback
        _log_pet_error(traceback.format_exc())
        raise