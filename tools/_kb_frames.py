# -*- coding: utf-8 -*-
"""键盘模式可动帧烘焙 v2：紧贴轮廓的蒙版 + 备用干净底板，生成打字交替抬手 / 右手握鼠标左右移动帧。"""
import os
from collections import deque
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "assets", "raw")
PL = os.path.join(ROOT, "tools", "_kbplate")

def skin(r, g, b, a):
    return a > 170 and r > 145 and r - b > 20 and r - g > 5 and g > 85

def orig(s, n):
    return Image.open(os.path.join(PL, f"orig_{s}_{n}.png")).convert("RGBA")

def as_mask(bin_img, grow=0, feather=2.0):
    m = bin_img
    for _ in range(grow):
        m = m.filter(ImageFilter.MaxFilter(3))
    if feather > 0:
        m = m.filter(ImageFilter.GaussianBlur(feather))
    return m

def skin_mask(im, box=None):
    """返回全图 L 蒙版：皮肤像素=255。box 限定范围加速。"""
    W, H = im.size
    m = Image.new("L", (W, H), 0); mp = m.load(); px = im.load()
    x0, y0, x1, y1 = box or (0, 0, W, H)
    for y in range(max(0, y0), min(H, y1)):
        for x in range(max(0, x0), min(W, x1)):
            r, g, b, a = px[x, y]
            if skin(r, g, b, a):
                mp[x, y] = 255
    return m

def comps_from_binary(mask, x0, y0, x1, y1, min_area=300, step=2):
    """在 mask（L）里找一个或多个连通域，返回 [(pixel_list, bbox)]（按面积降序）。"""
    W, H = mask.size; mp = mask.load(); seen = set(); out = []
    for y in range(y0, y1, step):
        for x in range(x0, x1, step):
            if (x, y) in seen or mp[x, y] < 128: continue
            q = deque([(x, y)]); seen.add((x, y)); pts = []
            while q:
                cx, cy = q.popleft(); pts.append((cx, cy))
                for nx, ny in ((cx+step, cy), (cx-step, cy), (cx, cy+step), (cx, cy-step)):
                    if x0 <= nx < x1 and y0 <= ny < y1 and (nx, ny) not in seen and mp[nx, ny] >= 128:
                        seen.add((nx, ny)); q.append((nx, ny))
            if len(pts) >= min_area // (step * step):
                xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
                out.append((pts, (min(xs), min(ys), max(xs), max(ys))))
    out.sort(key=lambda t: -len(t[0]))
    return out

def seed_mask(W, H, comps, step=2, grow=6):
    m = Image.new("L", (W, H), 0); d = ImageDraw.Draw(m)
    for pts, bb in comps:
        for x, y in pts:
            d.rectangle([x-step, y-step, x+step, y+step], fill=255)
    m = m.filter(ImageFilter.MaxFilter(grow * 2 + 1))
    return m

def skin_patch_mask(W, H, smask, region_box, keep_comp_boxes=None):
    """skin_mask 限定在 box 内，输出 L。"""
    mm = Image.new("L", (W, H), 0)
    mm.paste(smask.crop(region_box), (region_box[0], region_box[1]))
    return mm

def paste_soft(canvas, src_img, mask, pos=(0, 0), dx=0, dy=0):
    """用 L 蒙版把 src_img 叠到 canvas 上（canvas 为 RGBA）。"""
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    layer.paste(src_img, (0, 0))
    m = mask
    if dx or dy:
        m = Image.new("L", canvas.size, 0); m.paste(mask, (-dx, -dy))  # 蒙版随图移动：把原蒙版移到偏移位置
        moved = Image.new("RGBA", canvas.size, (0, 0, 0, 0)); moved.paste(src_img, (dx, dy))
        layer = moved
    canvas.paste(layer, (0, 0), m)

def crop_rgba_patch(im, mask, bbox):
    x0, y0, x1, y1 = bbox
    return im.crop(bbox).copy(), mask.crop(bbox).copy(), (x0, y0)

def rot_layer(canvas, patch, pmask, pos, pivot_g, angle, dx=0, dy=0):
    """把 patch 绕 pivot_g（全图坐标）旋转 angle 度，再平移 (dx,dy)，贴到 canvas。"""
    pl = (pivot_g[0] - pos[0], pivot_g[1] - pos[1])
    rp = patch.rotate(angle, resample=Image.BICUBIC, center=pl)
    rm = pmask.rotate(angle, resample=Image.BICUBIC, center=pl)
    canvas.paste(rp, (pos[0] + dx, pos[1] + dy), rm)

# ============================================================ 女仆·打字（双手只动手掌，袖口/桌/键盘不动）
s = "maid"
ot = orig(s, "kb_type"); pt = Image.open(os.path.join(PL, f"{s}_kb_type.png")).convert("RGBA")
W, H = ot.size
sm = skin_mask(ot, (650, 860, 1080, 1040))
# 找两个手组件（皮肤连通域，步长1）
sm1 = sm.filter(ImageFilter.MaxFilter(3))
comps = comps_from_binary(sm1, 650, 860, 1080, 1040, min_area=1200, step=2)
print("maid hands comps", [(len(c[0]), c[1]) for c in comps[:4]])
Lc = [c for c in comps if c[1][0] < 860 and len(c[0]) > 1000][0]
Rc = [c for c in comps if c[1][0] >= 860 and len(c[0]) > 1000][0]
def hand_mask_from_comp(comp):
    m = Image.new("L", (W, H), 0); d = ImageDraw.Draw(m)
    for x, y in comp[0]:
        d.rectangle([x-2, y-2, x+2, y+2], fill=255)
    # 并回该组件内所有原始皮肤像素
    m = m.filter(ImageFilter.MaxFilter(5))
    # 与原皮肤蒙版求交（只保留皮肤），再外扩 4 像素含描边
    mp1 = m.load(); mp2 = sm.load()
    for y in range(880, 1020):
        for x in range(680, 1040):
            if mp1[x, y] and mp2[x, y]: mp1[x, y] = 255
            elif mp2[x, y] == 0: mp1[x, y] = 0
    return m
mLraw = hand_mask_from_comp(Lc); mRraw = hand_mask_from_comp(Rc)
# 用原皮肤像素填充手内部的孔洞：手内部+描边 = 组件外扩
mL = mLraw.filter(ImageFilter.MaxFilter(9))
mR = mRraw.filter(ImageFilter.MaxFilter(9))
mL = as_mask(mL, 0, 2.0); mR = as_mask(mR, 0, 2.0)
# base：在双手区域(略外扩、羽化)贴干净底板
mm = Image.new("L", (W, H), 0)
mm.paste(mL, (0, 0)); mm = Image.composite(Image.new("L", (W, H), 255), mm, mR)
mm = mm.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(5))
base = ot.copy(); base.paste(pt, (0, 0), mm)
bL = (690, 890, 880, 1010); bR = (850, 880, 1030, 1000)
pL, mskL, posL = crop_rgba_patch(ot, mL, bL)
pR, mskR, posR = crop_rgba_patch(ot, mR, bR)
UP = 30
def mframe(dL, dR):
    fr = base.copy()
    fr.paste(pL, (posL[0], posL[1] - dL), mskL)
    fr.paste(pR, (posR[0], posR[1] - dR), mskR)
    return fr
mframe(0, 0).save(os.path.join(RAW, s, "kb_type.png"))
mframe(UP, 0).save(os.path.join(RAW, s, "kb_type_a.png"))
mframe(0, UP).save(os.path.join(RAW, s, "kb_type_b.png"))
print("maid type frames ok")

# ============================================================ 浅蓝·打字（整条手臂绕袖口抬指，底板用无手臂版）
s = "sky"
ot = orig(s, "kb_type"); pt = Image.open(os.path.join(PL, "sky_kb_type_noarm.png")).convert("RGBA")
W, H = ot.size
sm = skin_mask(ot, (620, 840, 1100, 1010))
# 用旧底板差异分出左右手种子
oldp = Image.open(os.path.join(PL, f"{s}_kb_type.png")).convert("RGBA")
po, pp = ot.load(), oldp.load()
diffm = Image.new("L", (W, H), 0); dm = diffm.load()
for y in range(840, 1010):
    for x in range(620, 1100):
        r, g, b, a = po[x, y]; r2, g2, b2, a2 = pp[x, y]
        if skin(r, g, b, a) and not skin(r2, g2, b2, a2):
            dm[x, y] = 255
dcomps = comps_from_binary(diffm, 620, 840, 1100, 1010, min_area=800, step=2)
print("sky type diff comps", [(len(c[0]), c[1]) for c in dcomps[:4]])
seedL = seed_mask(W, H, [dcomps[0]], 2, 5)
seedR = seed_mask(W, H, [dcomps[1]], 2, 5)
# 多源 BFS：把原皮肤像素分配给左右手臂
owner = {}  # (x,y)->0/1
q = deque()
smp = sm.load(); sl = seedL.load(); sr = seedR.load()
for y in range(840, 1010):
    for x in range(620, 1100):
        if smp[x, y] >= 128:
            if sl[x, y] >= 128 and sr[x, y] < 128:
                owner[(x, y)] = 0; q.append((x, y))
            elif sr[x, y] >= 128 and sl[x, y] < 128:
                owner[(x, y)] = 1; q.append((x, y))
while q:
    x, y = q.popleft(); own = owner[(x, y)]
    for nx, ny in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
        if 620 <= nx < 1100 and 840 <= ny < 1010 and smp[nx, ny] >= 128 and (nx, ny) not in owner:
            owner[(nx, ny)] = own; q.append((nx, ny))
mLraw = Image.new("L", (W, H), 0); mRraw = Image.new("L", (W, H), 0)
pl_, pr_ = mLraw.load(), mRraw.load()
for (x, y), own in owner.items():
    (pl_ if own == 0 else pr_)[x, y] = 255
# 补洞 + 含描边
def fill_and_grow(m):
    m = m.filter(ImageFilter.MaxFilter(5))       # 桥接小缝隙
    m = m.filter(ImageFilter.MaxFilter(7))       # 外扩含描边
    return m.filter(ImageFilter.GaussianBlur(1.8))
mL = fill_and_grow(mLraw); mR = fill_and_grow(mRraw)
# base：在两臂区域贴无手臂底板
mm = Image.new("L", (W, H), 0); mm.paste(mL, (0, 0)); mm = Image.composite(Image.new("L", (W, H), 255), mm, mR)
mm = mm.filter(ImageFilter.MaxFilter(11)).filter(ImageFilter.GaussianBlur(6))
base = ot.copy(); base.paste(pt, (0, 0), mm)
bL = (620, 845, 950, 1000); bR = (820, 840, 1090, 980)
pL, mskL, posL = crop_rgba_patch(ot, mL, bL)
pR, mskR, posR = crop_rgba_patch(ot, mR, bR)
PIV_L = (668, 893); PIV_R = (884, 886)
ANG = 6.5
def sframe(aL, aR):
    fr = base.copy()
    rot_layer(fr, pL, mskL, posL, PIV_L, aL)
    rot_layer(fr, pR, mskR, posR, PIV_R, aR)
    return fr
sframe(0, 0).save(os.path.join(RAW, s, "kb_type.png"))
sframe(ANG, 0).save(os.path.join(RAW, s, "kb_type_a.png"))
sframe(0, ANG).save(os.path.join(RAW, s, "kb_type_b.png"))
print("sky type frames ok")

# ============================================================ 握鼠标：手+鼠标一起滑（两套）
for s, mcfg in {
    "maid": {"rrect": (500, 990, 676, 1060), "box": (488, 940, 700, 1078), "pivot": (572, 968), "dx": 24, "ang": 2.4},
    "sky":  {"rrect": (512, 958, 674, 1052), "box": (498, 952, 696, 1072), "pivot": (594, 956), "dx": 20, "ang": 2.0},
}.items():
    om = orig(s, "kb_mouse"); pm_ = Image.open(os.path.join(PL, f"{s}_kb_mouse.png")).convert("RGBA")
    W, H = om.size
    box = mcfg["box"]; x0, y0, x1, y1 = box
    sm = skin_mask(om, box)
    # 手皮肤（在 box 内）
    # 鼠标区域：圆角矩形
    mr = Image.new("L", (W, H), 0); ImageDraw.Draw(mr).rounded_rectangle(mcfg["rrect"], radius=28, fill=255)
    # 合并手+鼠标（仅 box 范围）
    comb = Image.new("L", (W, H), 0); cp = comb.load(); sp = sm.load(); rp = mr.load()
    for y in range(y0, y1):
        for x in range(x0, x1):
            if sp[x, y] >= 128 or rp[x, y] >= 128:
                cp[x, y] = 255
    # 只保留与手/鼠标相连的大块（清理边缘杂点），稍微外扩含描边再羽化
    comb = comb.filter(ImageFilter.MaxFilter(9))
    # 浅蓝：顶部手腕切口做更长的渐变，让皮肤和上方前臂自然衔接
    if s == "sky":
        comb = comb.filter(ImageFilter.GaussianBlur(5.0))
        cp2 = comb.load()
        for yy in range(y0, y0 + 16):
            f = (yy - y0) / 16.0
            for xx in range(x0, x1):
                if cp2[xx, yy]:
                    cp2[xx, yy] = int(cp2[xx, yy] * (0.35 + 0.65 * f))
    else:
        comb = comb.filter(ImageFilter.GaussianBlur(2.4))
    # 注意：上面 MaxFilter 会把手部皮肤和鼠标外扩；皮肤蒙版本身含整条前臂（浅蓝），截断到 box 内
    pmask = comb
    # base：贴干净底板（去手+去鼠标）
    em = pmask.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(5))
    base = om.copy(); base.paste(pm_, (0, 0), em)
    # patch
    bbx = (x0, y0, x1, y1)
    patch, pmk, pos = crop_rgba_patch(om, pmask, bbx)
    def mmframe(angle, dx, dy=0):
        fr = base.copy()
        rot_layer(fr, patch, pmk, pos, mcfg["pivot"], angle, dx, dy)
        return fr
    mmframe(0, 0).save(os.path.join(RAW, s, "kb_mouse.png"))
    mmframe(mcfg["ang"], -mcfg["dx"], -1).save(os.path.join(RAW, s, "kb_mouse_l.png"))
    mmframe(-mcfg["ang"], mcfg["dx"], -1).save(os.path.join(RAW, s, "kb_mouse_r.png"))
    print(s, "mouse frames ok")

# -------------------- 质检拼图（按实际显示尺寸再放大 1.4x，便于判断实际观感）
for s in ("maid", "sky"):
    names = ["kb_type", "kb_type_a", "kb_type_b", "kb_mouse_l", "kb_mouse", "kb_mouse_r"]
    tiles = []
    for n in names:
        im = Image.open(os.path.join(RAW, s, n + ".png")).convert("RGBA")
        bg = Image.new("RGBA", im.size, (235, 243, 253, 255)); bg.alpha_composite(im)
        c = bg.crop((380, 760, 1200, 1130)).convert("RGB")
        tiles.append(c.resize((int(c.width * 0.9), int(c.height * 0.9))))
    w, h = tiles[0].size
    sheet = Image.new("RGB", (w * 3 + 20, h * 2 + 10), (255, 255, 255))
    for i, t in enumerate(tiles):
        r, cidx = divmod(i, 3)
        sheet.paste(t, (cidx * (w + 10), r * (h + 10)))
    sheet.save(os.path.join(PL, f"qa2_{s}.png"))
print("QA2 ok")

