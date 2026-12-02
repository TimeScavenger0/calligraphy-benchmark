# -*- coding: utf-8 -*-
"""骨架剪枝 + 拆笔（修正版）。"""
import numpy as np
from scipy import ndimage as ndi
import sys
sys.path.insert(0, r"D:\数据集\toolkit")
import features as F, common

RING = [(-1,0),(-1,1),(0,1),(1,1),(1,0),(1,-1),(0,-1),(-1,-1)]

def crossing_numbers(sk):
    h, w = sk.shape
    pad = np.zeros((h+2, w+2), np.uint8); pad[1:-1,1:-1] = sk
    nc = np.zeros((h, w), np.int16)
    ys, xs = np.nonzero(sk)
    for y, x in zip(ys, xs):
        ring = [pad[y+1+dy, x+1+dx] for dy, dx in RING]
        nc[y, x] = sum(1 for i in range(8) if ring[i] == 0 and ring[(i+1) % 8] == 1)
    return nc

def prune_spurs(sk, max_len):
    """删掉从端点出发、长度 < max_len 且终止于交叉点的短枝。"""
    sk = sk.astype(np.uint8).copy()
    for _ in range(12):
        nc = crossing_numbers(sk)
        eps = np.argwhere(sk & (nc == 1))
        if len(eps) == 0: break
        removed = False
        for y, x in eps:
            if not sk[y, x]: continue
            path = [(y, x)]
            prev, cur = None, (y, x)
            ended_junction = False
            while True:
                nbs = [(cur[0]+dy, cur[1]+dx) for dy, dx in RING
                       if 0 <= cur[0]+dy < sk.shape[0] and 0 <= cur[1]+dx < sk.shape[1]
                       and sk[cur[0]+dy, cur[1]+dx] and (cur[0]+dy, cur[1]+dx) != prev]
                if len(nbs) != 1:           # 走到分叉点
                    ended_junction = (len(nbs) >= 2)
                    break
                nxt = nbs[0]
                if nc[nxt] != 2:          # 到达交叉点或另一端点即停
                    ended_junction = (nc[nxt] >= 3)
                    break
                path.append(nxt); prev, cur = cur, nxt
                if len(path) > max_len:
                    break
            if (ended_junction and len(path) <= max_len) or len(path) <= 3:
                for p in path:
                    sk[p] = 0
                removed = True
        if not removed: break
    return sk

def stroke_width(mask):
    dt = ndi.distance_transform_edt(mask)
    ridge = mask & (np.abs(dt - ndi.maximum_filter(dt, size=3)) < 1e-6) & (dt > 1.0)
    rw = (2.0*dt)[ridge] if ridge.any() else (2.0*dt)[mask]
    return float(np.median(rw))

def segments(sk):
    nc = crossing_numbers(sk)
    pts = set(map(tuple, np.argwhere(sk)))
    nodes = {p for p in pts if nc[p] != 2}
    if not nodes: return [], []
    segs, seen = [], set()
    for s in nodes:
        for dy, dx in RING:
            n0 = (s[0]+dy, s[1]+dx)
            if n0 not in pts or (s, n0) in seen: continue
            path = [s, n0]; seen.add((s, n0)); seen.add((n0, s))
            prev, cur = s, n0
            while cur not in nodes:
                nx = [(cur[0]+dy2, cur[1]+dx2) for dy2, dx2 in RING
                      if (cur[0]+dy2, cur[1]+dx2) in pts and (cur[0]+dy2, cur[1]+dx2) != prev
                      and (cur, (cur[0]+dy2, cur[1]+dx2)) not in seen]
                if not nx: break
                nxt = nx[0]; seen.add((cur, nxt)); seen.add((nxt, cur))
                path.append(nxt); prev, cur = cur, nxt
                if len(path) > 1500: break
            if len(path) >= 2: segs.append(np.array(path, float))
    return nodes, segs

def merge(segs, ang_min=100.0):
    """交叉点处，方向接近共线的两段合并成一笔。"""
    if not segs: return []
    def tang(p, at_start, k=7):
        k = min(k, len(p)-1)
        if k < 2: return None
        v = (p[0]-p[k]) if at_start else (p[-1]-p[-1-k])
        n = np.linalg.norm(v)
        return v/n if n > 1e-6 else None
    info = []
    for i, s in enumerate(segs):
        L = float(np.sum(np.linalg.norm(np.diff(s, axis=0), axis=1)))
        info.append(dict(i=i, pts=s, L=L, h=tuple(s[0].astype(int)), t=tuple(s[-1].astype(int)),
                         dh=tang(s, True), dt=tang(s, False)))
    ends = {}
    for d in info:
        ends.setdefault(d["h"], []).append((d["i"], "h"))
        ends.setdefault(d["t"], []).append((d["i"], "t"))
    parent = {d["i"]: d["i"] for d in info}
    def find(a):
        while parent[a] != a: parent[a] = parent[parent[a]]; a = parent[a]
        return a
    for node, inc in ends.items():
        cand = []
        for a in range(len(inc)):
            for b in range(a+1, len(inc)):
                ia, ea = inc[a]; ib, eb = inc[b]
                if ia == ib: continue
                va = info[ia]["dh"] if ea == "h" else info[ia]["dt"]
                vb = info[ib]["dh"] if eb == "h" else info[ib]["dt"]
                if va is None or vb is None: continue
                ang = np.degrees(np.arccos(np.clip(-float(np.dot(va, vb)), -1, 1)))
                cand.append((ang, ia, ib))
        cand.sort()
        used = set()
        for ang, ia, ib in cand:
            if ia in used or ib in used: continue
            if ang > ang_min: continue
            ra, rb = find(ia), find(ib)
            if ra != rb: parent[rb] = ra
            used.add(ia); used.add(ib)
    groups = {}
    for d in info: groups.setdefault(find(d["i"]), []).append(d)
    out = []
    for gid, ds in groups.items():
        L = sum(d["L"] for d in ds)
        allp = np.vstack([d["pts"] for d in ds])
        p0 = allp[0]; p1 = allp[-1]
        d = p1 - p0
        ang = float(np.degrees(np.arctan2(-d[0], d[1])))
        if ang < 0: ang += 180
        if ang >= 180: ang -= 180
        out.append(dict(pts=allp, L=L, angle=ang, nseg=len(ds)))
    return out

def fill_small_holes(mask, w):
    """填掉小于笔画宽两倍见方的小孔，避免骨架成环。"""
    filled = ndi.binary_fill_holes(mask)
    holes = filled & ~mask
    if not holes.any():
        return mask
    lab, n = ndi.label(holes, structure=np.ones((3,3)))
    out = mask.copy()
    thresh = (2.2*w)**2
    for i in range(1, n+1):
        sel = lab == i
        if sel.sum() < thresh:
            out |= sel
    return out

def decompose(mask):
    w = stroke_width(mask)
    mask_f = fill_small_holes(mask, w)
    sk = F.thin(mask_f)
    sk2 = prune_spurs(sk, max_len=int(max(4, w*1.1)))
    nodes, segs = segments(sk2)
    strokes = merge(segs)
    return dict(strokes=strokes, skel=sk2, width=w, nodes=nodes, nseg=len(segs), mask=mask_f)
