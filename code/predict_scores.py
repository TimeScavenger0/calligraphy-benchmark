# -*- coding: utf-8 -*-
"""复现流程：局部裁块特征 -> 32 维信息瓶颈 -> 线性探针 -> 九轴全库分值与三协议评估。

输入：data/ 下四个标注文件；hcsu/resnet18_multicrop.npy（需先用 multicrop.py 生成）
输出：predicted_scores_6818_v8.csv、v8_eval.csv
"""
import os, csv
import numpy as np

ROOT = os.environ.get("HCSU_ROOT", r"D:\数据集")
DATA = os.environ.get("DATA_DIR", os.path.join(os.path.dirname(__file__), "..", "data"))
KPC = 32
LAM = 1.0

# 轴 -> (标注文件, 列名, 正例取值)
SPECS = [
    ("折转", "axes_labels.csv",  "zhezhuan",  "方折"),
    ("轻重", "axes_labels.csv",  "qingzhong", "厚重"),
    ("连绵", "axes_labels.csv",  "lianmian",  "连绵"),
    ("疏密", "axes_labels6.csv", "shumi",     "紧密"),
    ("藏露", "axes_labels6.csv", "canglou",   "藏锋"),
    ("欹正", "form_labels.csv",  "qizheng",   "欹侧"),
    ("收放", "form_labels.csv",  "shoufang",  "外拓"),
    ("收笔", "end_axis_346.csv", "shoubi",    "出锋"),
]


def find_folder(p):
    """从 HCSU 相对路径中取出 (工作目录, 文件名)，例如 tie/褚遂良-楷/懦.png -> (褚遂良-楷, 懦.png)。"""
    parts = p.replace("\\", "/").split("/")
    for i, seg in enumerate(parts):
        if "-" in seg and len(seg.split("-")) == 2 and i + 1 < len(parts):
            return seg, parts[i + 1]
    return None, None


def load_labels(fname, col, pos):
    rows = []
    for r in csv.DictReader(open(os.path.join(DATA, fname), encoding="utf-8-sig")):
        v = r.get(col, "")
        if v in ("", "难辨"):
            continue
        rows.append((r["path"], 1.0 if v == pos else 0.0))
    return rows


def auc(x, y):
    x = np.asarray(x, float); y = np.asarray(y, bool)
    pos_, neg_ = x[y], x[~y]
    if len(pos_) < 5 or len(neg_) < 5:
        return float("nan")
    w = sum(1 for a in pos_ for b in neg_ if a > b) + 0.5 * sum(1 for a in pos_ for b in neg_ if a == b)
    return w / (len(pos_) * len(neg_))


def crossval(X, y, groups, min_train=40):
    p = np.zeros(len(y)); ok = np.ones(len(y), bool)
    for g in set(groups):
        te = groups == g; tr = ~te
        if tr.sum() < min_train or y[tr].sum() < 8 or (1 - y[tr]).sum() < 8:
            ok[te] = False; continue
        a = np.linalg.solve(X[tr].T @ X[tr] + LAM * np.eye(X.shape[1]), X[tr].T @ (y[tr] - y[tr].mean()))
        p[te] = X[te] @ a + y[tr].mean()
    return p, ok


def main():
    base = list(csv.DictReader(open(os.path.join(ROOT, "hcsu", "all_features.csv"), encoding="utf-8-sig")))
    keys = list(csv.DictReader(open(os.path.join(ROOT, "hcsu", "resnet18_multicrop_keys.csv"), encoding="utf-8-sig")))
    rowid = {(r["work_id"], r["file"]): int(r["row"]) for r in keys}
    order = sorted(rowid.items(), key=lambda kv: kv[1])
    F = np.load(os.path.join(ROOT, "hcsu", "resnet18_multicrop.npy"))[[v for _, v in order]]
    mu, sd = F.mean(0), F.std(0) + 1e-9
    Z = (F - mu) / sd
    C = Z.T @ Z / len(Z)
    w, V = np.linalg.eigh(C)
    P = Z @ (V[:, ::-1][:, :KPC])
    print(f"特征 {F.shape} -> 瓶颈 {P.shape}，累计解释方差 {100 * (w[::-1][:KPC].sum() / w.sum()):.1f}%")

    scores, evals = {}, []
    for name, fname, col, pos in SPECS:
        rows = load_labels(fname, col, pos)
        idxs, y = [], []
        for p, label in rows:
            fo, f = find_folder(p)
            k = (fo, f)
            if k in rowid:
                idxs.append(rowid[k]); y.append(label)
        y = np.array(y); Xp = P[idxs]
        coef = np.linalg.solve(Xp.T @ Xp + LAM * np.eye(KPC), Xp.T @ (y - y.mean()))
        scores[name] = P @ coef + y.mean()
        who = np.array([base[i]["calligrapher"] for i in idxs])
        scr = np.array([base[i]["script"] for i in idxs])
        res = {}
        for tag, g in (("loo_calligrapher", who), ("loo_script", scr)):
            pr, ok = crossval(Xp, y, g)
            a = auc(pr[ok], y[ok] > 0.5)
            res[tag] = max(a, 1 - a) if not np.isnan(a) else float("nan")
        within = []
        for sc in ("楷书", "行书", "草书", "隶书", "篆书"):
            m = scr == sc
            if m.sum() < 50:
                continue
            yy = y[m]
            if yy.sum() < 10 or (1 - yy).sum() < 10:
                continue
            pr, ok = crossval(Xp[m], yy, who[m], min_train=25)
            a = auc(pr[ok], yy[ok] > 0.5)
            if not np.isnan(a):
                within.append(max(a, 1 - a))
        res["within_script"] = float(np.mean(within)) if within else float("nan")
        evals.append((name, len(y), res["loo_calligrapher"], res["loo_script"], res["within_script"]))
        print(f"  {name}: n={len(y)} 留书家{res['loo_calligrapher']:.3f} 留书体{res['loo_script']:.3f} 书体内{res['within_script']:.3f}")

    # 字形：直接测量外框宽高比。先按 1%/99% 缩尾再标准化——
    # 极端值（最大 10.18，中位 0.93）会把分值拉到 ±27，破坏可比性。
    asp = np.array([float(b.get("ink_aspect", 0) or 0) for b in base])
    lo, hi = np.percentile(asp, [1, 99])
    asp = np.clip(asp, lo, hi)
    scores["字形"] = (asp - asp.mean()) / (asp.std() + 1e-9)

    names = [s[0] for s in SPECS] + ["字形"]
    out = os.path.join(DATA, "predicted_scores_6818_v8.csv")
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["work_id", "file", "calligrapher", "script", "carrier", "dynasty", "quality"] + names)
        for i, r in enumerate(base):
            w.writerow([r["work_id"], r["file"], r["calligrapher"], r["script"], r["carrier"], r["dynasty"], r["quality"]]
                       + [round(float(scores[n][i]), 4) for n in names])
    print("->", out)
    ev = os.path.join(DATA, "v8_eval.csv")
    with open(ev, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["axis", "n", "loo_calligrapher", "loo_script", "within_script"])
        for e in evals:
            w.writerow([e[0], e[1]] + [round(x, 3) if not np.isnan(x) else "" for x in e[2:]])
    print("->", ev)


if __name__ == "__main__":
    main()
