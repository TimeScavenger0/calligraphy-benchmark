# -*- coding: utf-8 -*-
"""三件套异常检测：断裂、墨坨、部件错位。每个都给位置。"""
import numpy as np
from scipy import ndimage as ndi
import sys
sys.path.insert(0, r"D:\数据集\toolkit")
import common, features as F

def components(mask, min_area=12):
    lab, n = ndi.label(mask, structure=np.ones((3,3)))
    out = []
    for i in range(1, n+1):
        ys, xs = np.nonzero(lab == i)
        if len(ys) < min_area:
            continue
        out.append(dict(id=i, ys=ys, xs=xs, area=len(ys),
                        cy=float(ys.mean()), cx=float(xs.mean()),
                        y0=int(ys.min()), y1=int(ys.max()),
                        x0=int(xs.min()), x1=int(xs.max())))
    return lab, out

def detect_breaks(mask, med_w, gap_ratio=2.2, min_gap=2):
    """找疑似断裂：两块墨之间的最窄缝隙小于 gap_ratio 倍笔画宽。"""
    lab, comps = components(mask)
    if len(comps) < 2:
        return []
    # 每块取边界点
    out = []
    for i in range(len(comps)):
        for j in range(i+1, len(comps)):
            a, b = comps[i], comps[j]
            # 粗筛：外接框距离
            dx = max(0, max(a["x0"], b["x0"]) - min(a["x1"], b["x1"]))
            dy = max(0, max(a["y0"], b["y0"]) - min(a["y1"], b["y1"]))
            if np.hypot(dx, dy) > gap_ratio*med_w*1.6:
                continue
            # 精算：边界点最近距离
            pa = np.stack([a["ys"], a["xs"]], 1)
            pb = np.stack([b["ys"], b["xs"]], 1)
            # 只取邻近区域，避免平方爆炸
            m = (np.abs(pa[:,0,None]-pb[None,:,0]) < 40) & (np.abs(pa[:,1,None]-pb[None,:,1]) < 40)
            if not m.any():
                continue
            d = np.where(m, np.hypot(pa[:,0,None]-pb[None,:,0], pa[:,1,None]-pb[None,:,1]), 1e9)
            k = np.unravel_index(np.argmin(d), d.shape)
            g = float(d[k])
            if g <= gap_ratio*med_w and g >= min_gap:
                y1_, x1_ = pa[k[0]]; y2_, x2_ = pb[k[1]]
                out.append(dict(gap=g, y=float((y1_+y2_)/2), x=float((x1_+x2_)/2),
                                area_small=int(min(a["area"], b["area"]))))
    out.sort(key=lambda d: d["gap"])
    return out

def detect_blobs(mask, med_w, ratio=2.3, min_area=25):
    """找墨坨：局部笔画宽度远超常规。"""
    dt = ndi.distance_transform_edt(mask)
    w = 2.0*dt
    hot = mask & (w > ratio*med_w) & (dt > 1.0)
    if not hot.any():
        return []
    lab, n = ndi.label(hot, structure=np.ones((3,3)))
    out = []
    for i in range(1, n+1):
        ys, xs = np.nonzero(lab == i)
        if len(ys) < min_area:
            continue
        out.append(dict(area=int(len(ys)), cy=float(ys.mean()), cx=float(xs.mean()),
                        w_max=float(w[ys, xs].max())))
    out.sort(key=lambda d: -d["area"])
    return out

def detect_misalign(mask, med_w):
    """找部件错位：左右或上下两块的缝隙与相对位置异常。"""
    lab, comps = components(mask)
    if len(comps) < 2:
        return None
    comps = sorted(comps, key=lambda c: -c["area"])
    big = comps[0]
    res = []
    for c in comps[1:]:
        if c["area"] < 0.12*big["area"]:
            continue
        dx = c["cx"] - big["cx"]; dy = c["cy"] - big["cy"]
        gap_x = max(0, max(big["x0"], c["x0"]) - min(big["x1"], c["x1"]))
        gap_y = max(0, max(big["y0"], c["y0"]) - min(big["y1"], c["y1"]))
        res.append(dict(dx=float(dx), dy=float(dy), gap_x=int(gap_x), gap_y=int(gap_y),
                        area=float(c["area"]/big["area"])))
    return res

def describe(path):
    g = common.load_gray(path)
    m, pol = common.binarize(g)
    if m.sum() < 80:
        return None
    dt = ndi.distance_transform_edt(m)
    ridge = m & (np.abs(dt - ndi.maximum_filter(dt, size=3)) < 1e-6) & (dt > 1.0)
    rw = (2.0*dt)[ridge] if ridge.any() else (2.0*dt)[m]
    med_w = float(np.median(rw))
    br = detect_breaks(m, med_w)
    bl = detect_blobs(m, med_w)
    mis = detect_misalign(m, med_w)
    return dict(mask=m, med_w=med_w, breaks=br, blobs=bl, misalign=mis,
                ncomp=len(components(m)[1]))
