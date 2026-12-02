# -*- coding: utf-8 -*-
"""缺损的局部描述：位置、方向、长度、宽度、该往哪补。

不依赖笔画拆解，直接量缺口本身的几何。
"""
import numpy as np
from scipy import ndimage as ndi
import sys
sys.path.insert(0, r"D:\数据集\toolkit")
import common

def _region_props(ys, xs, mask):
    """区域的中心、主轴方向、沿轴长度、垂直宽度。"""
    pts = np.stack([xs, ys], 1).astype(float)
    c = pts.mean(0)
    if len(pts) < 3:
        return dict(cx=float(c[0]), cy=float(c[1]), angle=0.0, length=float(len(pts)), width=float(len(pts)))
    cov = np.cov((pts - c).T)
    w, V = np.linalg.eigh(cov)
    k = int(np.argmax(w))
    v = V[:, k]
    ang = float(np.degrees(np.arctan2(-v[1], v[0])))
    proj = (pts - c) @ v
    perp = (pts - c) @ V[:, 1-k]
    return dict(cx=float(c[0]), cy=float(c[1]), angle=ang,
                length=float(proj.max()-proj.min()+1),
                width=float(perp.max()-perp.min()+1))

def local_stroke(mask, cy, cx, r=13):
    """缺口附近的笔画宽度与走向：用邻域墨迹的结构张量求方向。"""
    h, w = mask.shape
    y0, y1 = max(0,int(cy)-r), min(h,int(cy)+r+1)
    x0, x1 = max(0,int(cx)-r), min(w,int(cx)+r+1)
    sub = mask[y0:y1, x0:x1].astype(float)
    if sub.sum() < 30:
        return None
    dt = ndi.distance_transform_edt(mask)
    wd = 2.0*dt[y0:y1, x0:x1][sub > 0]
    gy, gx = np.gradient(ndi.gaussian_filter(sub, 1.0))
    Jxx = float((gx*gx).sum()); Jyy = float((gy*gy).sum()); Jxy = float((gx*gy).sum())
    # 结构张量最小特征向量的方向 = 纹理走向（即笔画走向）
    theta = 0.5*np.arctan2(2*Jxy, Jxx-Jyy)
    v = np.array([np.cos(theta), np.sin(theta)])   # (x, y)
    # 笔画方向是梯度方向的垂直方向
    d = np.array([-v[1], v[0]])
    ang = float(np.degrees(np.arctan2(-d[1], d[0])))
    return dict(width=float(np.median(wd)) if len(wd) else float("nan"), angle=ang)

def describe_diff(ref, gen, min_area=8):
    """比对两图，给每处缺损的局部描述。"""
    out = []
    for kind, mk in (("缺墨", ref & ~gen), ("多墨", gen & ~ref)):
        lab, n = ndi.label(mk, structure=np.ones((3,3)))
        for i in range(1, n+1):
            ys, xs = np.nonzero(lab == i)
            if len(ys) < min_area: continue
            p = _region_props(ys, xs, mk)
            ls = local_stroke(ref if kind == "缺墨" else gen, p["cy"], p["cx"])
            if ls is not None:
                # 用笔画走向重算缺口在该方向上的长度与垂直宽度
                th = np.radians(ls["angle"])
                d = np.array([np.cos(th), -np.sin(th)])
                pts = np.stack([xs, ys], 1).astype(float) - np.array([p["cx"], p["cy"]])
                proj = pts @ d
                perp = pts @ np.array([-d[1], d[0]])
                p["angle"] = ls["angle"]
                p["length"] = float(proj.max()-proj.min()+1)
                p["width"] = float(perp.max()-perp.min()+1)
            p["kind"] = kind
            p["area"] = int(len(ys))
            p["stroke_w"] = ls["width"] if ls else float("nan")
            p["y0"], p["y1"] = int(ys.min()), int(ys.max())
            p["x0"], p["x1"] = int(xs.min()), int(xs.max())
            out.append(p)
    out.sort(key=lambda d: -d["area"])
    return out

def to_sentence(p, H, W):
    """把一处缺损写成一句可读的描述。"""
    ty = "上" if p["cy"] < H/3 else ("中" if p["cy"] < 2*H/3 else "下")
    tx = "左" if p["cx"] < W/3 else ("中" if p["cx"] < 2*W/3 else "右")
    pos = "中部" if (ty == "中" and tx == "中") else f"{ty}{tx}部"
    a = p["angle"] % 180
    if a < 25 or a > 155: ori = "横向"
    elif 65 <= a <= 115: ori = "竖向"
    elif 115 < a <= 155: ori = "左下斜向"
    else: ori = "右下斜向"
    if p["kind"] == "缺墨":
        return (f"{pos}（约 x={p['cx']:.0f}, y={p['cy']:.0f}）缺墨，缺口沿{ori}约 {p['length']:.0f} 像素，"
                f"该处笔画宽约 {p['stroke_w']:.0f} 像素，需沿笔画走向补墨。")
    return (f"{pos}（约 x={p['cx']:.0f}, y={p['cy']:.0f}）多墨，沿{ori}堆出约 {p['length']:.0f}×{p['width']:.0f} 像素，应削去。")
