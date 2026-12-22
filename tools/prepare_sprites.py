# -*- coding: utf-8 -*-
"""把 assets/raw/<skin>/ 下的原始立绘统一处理成桌宠用的精灵图。

- 透明底、清理低透明度杂点
- 同一皮肤内用同一比例尺缩放到 TARGET_H 身高，保证各动作大小一致
- 输出 assets/skins/<skin>/<pose>.png 以及索引 assets/sprites.json

用法: python tools/prepare_sprites.py
"""
import json
import os
import shutil
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "assets", "raw")
OUT_ROOT = os.path.join(ROOT, "assets", "skins")

# 待机立绘在屏幕上的目标身高（程序里还会乘以大小系数）
TARGET_H = 512

# 皮肤定义：
#   groups 里每个分组指定一张"基准图"，用它的主体高度作为该分组的比例尺；
#   这样同一套生成素材（画布 1536）与官方素材（画布 900x1200）都能对齐到相同的身高。
SKINS = {
    "sky": {
        "label": "浅蓝·大肥鱼",
        "groups": {"main": "sky/idle.png"},
        # 走路 5 帧（迈步/补间/并腿）是分别生成的，按主体高度逐帧归一，避免循环播放时忽大忽小
        "fit": {"walk_a": 503, "walk_b": 503, "walk_c": 503, "walk_d": 503, "walk_e": 503,
                "eat_fish": 512, "eat_cake": 512, "eat_tea": 512,
                "kb_type": 512, "kb_type_a": 512, "kb_type_b": 512,
                "kb_mouse": 512, "kb_mouse_l": 512, "kb_mouse_r": 512, "hang": 690},
        "sources": {
            "idle": ("sky/idle.png", "main"),
            "drag": ("sky/drag_rm.png", "main"),
            "pat": ("sky/pat.png", "main"),
            "eat": ("sky/eat.png", "main"),
            "eat_fish": ("sky/eat_fish.png", "main"),
            "eat_cake": ("sky/eat_cake.png", "main"),
            "eat_tea": ("sky/eat_tea.png", "main"),
            "kb_type": ("sky/kb_type.png", "main"),
            "kb_type_a": ("sky/kb_type_a.png", "main"),
            "kb_type_b": ("sky/kb_type_b.png", "main"),
            "kb_mouse": ("sky/kb_mouse.png", "main"),
            "kb_mouse_l": ("sky/kb_mouse_l.png", "main"),
            "kb_mouse_r": ("sky/kb_mouse_r.png", "main"),
            "hang": ("sky/hang.png", "main"),
            "sleep": ("sky/sleep.png", "main"),
            "angry": ("sky/angry.png", "main"),
            "jump": ("sky/jump_rm.png", "main"),
            "walk_a": ("sky/walk_a_rm.png", "main"),
            "walk_b": ("sky/walk_b_rm.png", "main"),
            "walk_c": ("sky/walk_c_rm.png", "main"),
            "walk_d": ("sky/walk_d_rm.png", "main"),
            "walk_e": ("sky/walk_e_rm.png", "main"),
        },
    },
    "maid": {
        "label": "女仆装·白饭鱼",
        "groups": {"official": "maid/idle.png", "gen": "sky/idle.png"},
        "fit": {"walk_a": 503, "walk_b": 503, "walk_c": 503, "walk_d": 503, "walk_e": 503,
                "drag": 518, "eat": 512, "eat_fish": 512, "eat_cake": 512, "eat_tea": 512, "kb_type": 512, "kb_type_a": 512, "kb_type_b": 512,
                "kb_mouse": 512, "kb_mouse_l": 512, "kb_mouse_r": 512, "hang": 692, "sleep": 448, "jump": 482},
        "sources": {
            # 官方素材（github.com/LIN428924379/baifanyu 女仆装皮肤）
            "idle": ("maid/idle.png", "official"),
            "pat": ("maid/pat.png", "official"),
            "angry": ("maid/angry.png", "official"),
            "wake": ("maid/wake.png", "official"),
            "shy": ("maid/shy.png", "official"),
            "sad": ("maid/sad.png", "official"),
            "confused": ("maid/confused.png", "official"),
            # 同风格补充的动作立绘（拖拽 / 干饭 / 睡觉 / 跳跃 / 走路 3 帧）
            "drag": ("maid/drag.png", "gen"),
            "eat": ("maid/eat.png", "gen"),
            "eat_fish": ("maid/eat_fish.png", "gen"),
            "eat_cake": ("maid/eat_cake.png", "gen"),
            "eat_tea": ("maid/eat_tea.png", "gen"),
            "kb_type": ("maid/kb_type.png", "gen"),
            "kb_type_a": ("maid/kb_type_a.png", "gen"),
            "kb_type_b": ("maid/kb_type_b.png", "gen"),
            "kb_mouse": ("maid/kb_mouse.png", "gen"),
            "kb_mouse_l": ("maid/kb_mouse_l.png", "gen"),
            "kb_mouse_r": ("maid/kb_mouse_r.png", "gen"),
            "hang": ("maid/hang.png", "gen"),
            "sleep": ("maid/sleep.png", "gen"),
            "jump": ("maid/jump.png", "gen"),
            "walk_a": ("maid/walk_a_rm.png", "gen"),
            "walk_b": ("maid/walk_b_rm.png", "gen"),
            "walk_c": ("maid/walk_c_rm.png", "gen"),
            "walk_d": ("maid/walk_d_rm.png", "gen"),
            "walk_e": ("maid/walk_e_rm.png", "gen"),
        },
    },
}


def clean_alpha(im: Image.Image, lo: int = 10) -> Image.Image:
    im = im.convert("RGBA")
    r, g, b, a = im.split()
    a = a.point(lambda v: 0 if v <= lo else min(255, int((v - lo) * 255 / (235 - lo))))
    return Image.merge("RGBA", (r, g, b, a))


def tight_bbox(im: Image.Image):
    return im.getchannel("A").point(lambda v: 255 if v > 0 else 0).getbbox()


def main():
    if os.path.isdir(OUT_ROOT):
        shutil.rmtree(OUT_ROOT)
    os.makedirs(OUT_ROOT)

    meta = {"canvas": [0, 0], "skins": {}}
    for sid, skin in SKINS.items():
        # 1) 读入并清理
        loaded = {}
        for pose, (rel, group) in skin["sources"].items():
            path = os.path.join(RAW, rel.replace("/", os.sep))
            im = clean_alpha(Image.open(path))
            box = tight_bbox(im)
            loaded[pose] = (im, box, group)

        # 2) 计算各分组比例尺（基准图可以在其他皮肤的目录里）
        scales = {}
        for group, ref_rel in skin["groups"].items():
            ref_path = os.path.join(RAW, ref_rel.replace("/", os.sep))
            ref_im = clean_alpha(Image.open(ref_path))
            box = tight_bbox(ref_im)
            scales[group] = TARGET_H / float(box[3] - box[1])
            print(f"[{sid}] group={group} ref={ref_rel} h={box[3]-box[1]} scale={scales[group]:.4f}")

        # 3) 裁切缩放输出
        out_dir = os.path.join(OUT_ROOT, sid)
        os.makedirs(out_dir, exist_ok=True)
        sprites = {}
        for pose, (im, box, group) in loaded.items():
            crop = im.crop(box)
            if pose in skin.get("fit", {}):
                s = skin["fit"][pose] / float(box[3] - box[1])
            else:
                s = scales[group]
            w = max(1, round(crop.width * s))
            h = max(1, round(crop.height * s))
            resized = crop.convert("RGBa").resize((w, h), Image.LANCZOS).convert("RGBA")
            r, g, b, a = resized.split()
            a = a.point(lambda v: 0 if v < 6 else v)
            resized = Image.merge("RGBA", (r, g, b, a))
            resized.save(os.path.join(out_dir, pose + ".png"), optimize=True)
            if pose in skin.get("fit", {}):
                # 逐帧生成的走路帧：按原画布水平中线对齐，避免每帧左右抖动
                anchor_x = (im.width / 2.0 - box[0]) * s
                anchor_x = max(0.0, min(float(w), anchor_x))
            else:
                anchor_x = w / 2.0
            sprites[pose] = {"file": f"skins/{sid}/{pose}.png", "w": w, "h": h, "ax": round(anchor_x, 1)}
            print(f"  {pose:9s} {w}x{h}  ax={anchor_x:.0f}")
        meta["skins"][sid] = {"label": skin["label"], "sprites": sprites}
        cw = max(v["w"] for v in sprites.values())
        ch = max(v["h"] for v in sprites.values())
        meta["canvas"] = [max(meta["canvas"][0], cw), max(meta["canvas"][1], ch)]

    with open(os.path.join(ROOT, "assets", "sprites.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print("done canvas=", meta["canvas"])


if __name__ == "__main__":
    main()