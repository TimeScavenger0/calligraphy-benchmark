# -*- coding: utf-8 -*-
r"""单字客观属性计算（十五项）。

用法:
    python features.py --src D:\数据集\hires_chars --out D:\数据集\features.csv

输出列与《属性清单》对应；笔法四项（提按、飞白、墨色变化、连笔）只在
墨迹样本上成立，拓本上应结合 carrier 字段置空，不要直接跨载体比较。
"""
import argparse, csv, glob, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
import config, common

def thin(mask):
    """Zhang-Suen 细化，得到单像素骨架"""
    img = mask.astype(np.uint8)
    changed = True
    for _ in range(60):
        if not changed:
            break
        changed = False
        for step in (0, 1):
            P = np.pad(img, 1)
            p2 = P[:-2, 1:-1]; p3 = P[:-2, 2:]; p4 = P[1:-1, 2:]
            p5 = P[2:, 2:];    p6 = P[2:, 1:-1]; p7 = P[2:, :-2]
            p8 = P[1:-1, :-2]; p9 = P[:-2, :-2]
            B = p2 + p3 + p4 + p5 + p6 + p7 + p8 + p9
            seq = [p2, p3, p4, p5, p6, p7, p8, p9, p2]
            A = np.zeros_like(img)
            for a, b in zip(seq[:-1], seq[1:]):
                A += ((a == 0) & (b == 1)).astype(np.uint8)
            base = (img == 1) & (B >= 2) & (B <= 6) & (A == 1)
            if step == 0:
                cond = base & ((p2 * p4 * p6) == 0) & ((p4 * p6 * p8) == 0)
            else:
                cond = base & ((p2 * p4 * p8) == 0) & ((p2 * p6 * p8) == 0)
            if cond.any():
                img[cond] = 0
                changed = True
    return img.astype(bool)

def neighbor_counts(skel):
    k = np.array([[1, 1, 1], [1, 0, 1], [1, 1, 1]], np.uint8)
    return ndi.convolve(skel.astype(np.uint8), k, mode="constant")

def compute(path):
    gray = common.load_gray(path)
    h0, w0 = gray.shape
    scale = 1.0
    if max(h0, w0) > 1200:
        scale = 1200.0 / max(h0, w0)
        gray = np.asarray(Image.fromarray(gray).resize(
            (max(1, int(w0 * scale)), max(1, int(h0 * scale))), Image.LANCZOS))
    mask, pol = common.binarize(gray)
    if mask.sum() < 50:
        return None
    grayf = gray.astype(np.float32)
    ink_vals = grayf[mask]
    # 纸色取全图高分位，比"背景均值"稳健：背景可能为空，均值会趋近 0 导致除零
    paper = float(np.percentile(grayf, 95))
    darkest = float(np.percentile(grayf, 2))
    rng = max(paper - darkest, 1.0)

    # 距离变换与局部笔宽
    dt = ndi.distance_transform_edt(mask)
    local_w = 2.0 * dt
    ridge = mask & (np.abs(dt - ndi.maximum_filter(dt, size=3)) < 1e-6) & (dt > 1.0)
    rw = local_w[ridge] if ridge.any() else local_w[mask]
    stroke = float(np.median(rw)) / scale
    wv = float((np.percentile(rw, 90) - np.percentile(rw, 10)) /
               max(np.median(rw), 1e-6))

    # 骨架
    skel = thin(mask)
    nb = neighbor_counts(skel)
    endpoints = int(((skel) & (nb == 1)).sum())
    branch_pts = skel & (nb >= 3)
    _, nbranch = ndi.label(branch_pts)
    stroke_segments = max(1, endpoints // 2)

    # 连通域
    lab, ncomp = ndi.label(mask)
    sizes = ndi.sum(mask, lab, range(1, ncomp + 1)) if ncomp else np.array([])
    keep = [i + 1 for i, s in enumerate(sizes) if s >= max(30, 0.02 * mask.sum())]
    ncomp_big = max(1, len(keep))

    # 部件间距
    if len(keep) >= 2:
        sls = ndi.find_objects(lab)
        cents = [ndi.center_of_mass(mask, lab, k) for k in keep[:10]]
        d = []
        for i in range(len(cents)):
            for j in range(i + 1, len(cents)):
                d.append(np.hypot(cents[i][0] - cents[j][0], cents[i][1] - cents[j][1]))
        gap = float(np.mean(d)) / max(h0, w0) / scale if d else 0.0
    else:
        gap = 0.0

    # 倾斜角（墨迹主轴）
    ys, xs = np.nonzero(mask)
    cov = np.cov(np.vstack([xs.astype(float), ys.astype(float)]))
    evals, evecs = np.linalg.eigh(cov)
    v = evecs[:, int(np.argmax(evals))]
    ang = float(np.degrees(np.arctan2(v[1], v[0])))
    if ang > 90:
        ang -= 180
    elif ang < -90:
        ang += 180
    slant = ang - 90.0 if abs(ang) > 45 else ang

    # 基础几何
    bb = ndi.find_objects(lab)
    w = float(w0); h = float(h0)
    width_ratio = w / h
    looseness = 1.0 - mask.mean()
    gravity_y = float(ys.mean() / h)
    ink_density = float(np.clip((paper - ink_vals.mean()) / rng, 0.0, 1.0))
    ink_var = float(np.clip(ink_vals.std() / rng, 0.0, 1.0))

    # 飞白：笔画内部被围住的空隙占笔画总面积之比（不是灰度纹理，避免与墨色共线）
    fill = ndi.binary_fill_holes(mask)
    holes = fill & ~mask
    if holes.any():
        labh, nh = ndi.label(holes)
        sizes = ndi.sum(holes, labh, range(1, nh + 1))
        keep = [i + 1 for i, s in enumerate(sizes) if s >= 4]
        holes = np.isin(labh, keep) if keep else np.zeros_like(holes)
    dry = float(holes.sum() / max(fill.sum(), 1))

    # 笔画内部灰度起伏：白丝的直接度量。低分辨率下被平均掉（AUC~0.61），
    # 笔画 25 像素以上升至 0.815，是高分率下判别枯笔的最佳指标。
    inner = ndi.binary_erosion(mask, iterations=3)
    inner_tex = float(np.clip(grayf[inner].std() / rng, 0.0, 1.0)) if inner.sum() > 50 else 0.0

    # 边缘粗糙度：周长^2/(4*pi*面积)。实测对专家"枯笔"判断 AUC 0.755，
    # 优于孔洞比 0.615，且与图像清晰度无关（AUC 0.512）。作为枯笔的主指标。
    er = ndi.binary_erosion(mask, iterations=1)
    perim = float((mask & ~er).sum())
    area = float(mask.sum())
    rough = perim * perim / max(4.0 * np.pi * area, 1.0)

    # 棱角：结构张量相干度低（角点）的比例
    gx = ndi.sobel(grayf, axis=1)
    gy = ndi.sobel(grayf, axis=0)
    Jxx = ndi.uniform_filter(gx * gx, 5)
    Jyy = ndi.uniform_filter(gy * gy, 5)
    Jxy = ndi.uniform_filter(gx * gy, 5)
    tr = Jxx + Jyy + 1e-6
    coh = np.sqrt((Jxx - Jyy) ** 2 + 4 * Jxy ** 2) / tr
    edge = mask & ~ndi.binary_erosion(mask, iterations=1)
    angularity = float((1.0 - coh[edge]).mean()) if edge.any() else 0.0

    return {
        "file": os.path.basename(path),
        "char_w": int(w0), "char_h": int(h0),
        "stroke_width": round(stroke, 2),
        "width_variation": round(wv, 3),
        "dry_brush_ratio": round(dry, 4),
        "edge_roughness": round(rough, 2),
        "inner_texture": round(inner_tex, 4),
        "ink_density": round(ink_density, 4),
        "ink_variation": round(ink_var, 4),
        "linking_ratio": round(max(0.0, 1.0 - ncomp_big / stroke_segments), 3),
        "looseness": round(looseness, 3),
        "component_gap": round(gap, 4),
        "slant_deg": round(slant, 1),
        "width_ratio": round(width_ratio, 2),
        "gravity_y": round(gravity_y, 3),
        "angularity": round(angularity, 4),
        "stroke_count": int(stroke_segments),
        "crossing_count": int(nbranch),
        "component_count": int(ncomp_big),
        "polarity": pol,
    }

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    files = []
    if os.path.isdir(a.src):
        for ext in ("*.png", "*.jpg", "*.jpeg", "*.tif"):
            files += glob.glob(os.path.join(a.src, "**", ext), recursive=True)
    else:
        files = [a.src]
    if not files:
        sys.exit("没有找到图片")
    rows = []
    for f in sorted(files):
        try:
            r = compute(f)
        except Exception as e:
            print("  跳过", os.path.basename(f), type(e).__name__)
            continue
        if r:
            r["work_id"] = os.path.basename(os.path.dirname(f))
            rows.append(r)
            if len(rows) % 20 == 0:
                print(f"  已处理 {len(rows)}")
    if not rows:
        sys.exit("没有产出")
    out = a.out or os.path.join(a.src, "features.csv")
    with open(out, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print(f"\n{len(rows)} 个字 -> {out}")
    for k in ("stroke_width", "ink_density", "dry_brush_ratio", "linking_ratio", "looseness", "angularity"):
        v = np.array([r[k] for r in rows if r.get(k) is not None], dtype=float)
        print(f"  {k:18s} 中位 {np.median(v):8.3f}  5-95% {np.percentile(v,5):7.3f} - {np.percentile(v,95):7.3f}")

if __name__ == "__main__":
    main()
