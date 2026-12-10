# -*- coding: utf-8 -*-
"""在 labels_master.csv 上重算三协议评估（32 维瓶颈 + 线性探针）。

v0.9 的 v9_eval.csv 是在 round4 那批标注之前算的，和现在的 labels_master 不同步。
本脚本以 labels_master 为准重算，输出 data/eval_axes.csv，表 1 的数字由它生成。

    python code/eval_axes.py

输入：
    data/labels_master.csv                    八轴长表（axis, work_id, file, y, ...）
    $DERIVED_DIR/resnet18_multicrop.npy       6818 x 1536 裁块特征
    $DERIVED_DIR/resnet18_multicrop_keys.csv  行号映射
输出：
    data/eval_axes.csv
"""
import csv, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from predict_scores import auc, crossval, KPC, LAM          # noqa: E402

ROOT = os.environ.get("HCSU_ROOT", r"D:\数据集")
DATA = os.environ.get("DATA_DIR", os.path.join(HERE, "..", "data"))
DERIVED = os.environ.get("DERIVED_DIR", os.path.join(ROOT, "hcsu"))
AXES = ["折转", "轻重", "连绵", "疏密", "藏露", "欹正", "收放", "收笔"]
SCRIPTS = ["楷书", "行书", "草书", "隶书", "篆书"]


def main():
    keys = list(csv.DictReader(open(os.path.join(DERIVED, "resnet18_multicrop_keys.csv"), encoding="utf-8-sig")))
    rowid = {(r["work_id"], r["file"]): int(r["row"]) for r in keys}
    order = sorted(rowid.items(), key=lambda kv: kv[1])
    F = np.load(os.path.join(DERIVED, "resnet18_multicrop.npy"))[[v for _, v in order]]
    Z = (F - F.mean(0)) / (F.std(0) + 1e-9)
    w, V = np.linalg.eigh(Z.T @ Z / len(Z))
    P = Z @ (V[:, ::-1][:, :KPC])
    print("特征 %s -> 瓶颈 %s，累计解释方差 %.1f%%" % (F.shape, P.shape,
          100 * w[::-1][:KPC].sum() / w.sum()))

    rows = list(csv.DictReader(open(os.path.join(DATA, "labels_master.csv"), encoding="utf-8-sig")))
    out = []
    for axis in AXES:
        sub = [r for r in rows if r["axis"] == axis and r.get("y") in ("0", "1")
               and (r["work_id"], r["file"]) in rowid]
        if not sub:
            print("  %s 没有可用标注" % axis); continue
        idx = [rowid[(r["work_id"], r["file"])] for r in sub]
        y = np.array([float(r["y"]) for r in sub])
        Xp = P[idx]
        who = np.array([r["calligrapher"] for r in sub])
        scr = np.array([r["script"] for r in sub])

        res = {}
        for tag, g in (("loo_calligrapher", who), ("loo_script", scr)):
            pr, ok = crossval(Xp, y, g)
            a = auc(pr[ok], y[ok] > 0.5)
            res[tag] = max(a, 1 - a) if not np.isnan(a) else float("nan")
            res[tag + "_raw"] = a
        within, within_raw = [], []
        for sc in SCRIPTS:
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
                within_raw.append(a)
        res["within_script"] = float(np.mean(within)) if within else float("nan")
        res["within_script_raw"] = float(np.mean(within_raw)) if within_raw else float("nan")
        out.append((axis, len(sub), res["loo_calligrapher"], res["loo_script"], res["within_script"],
                    res["loo_calligrapher_raw"], res["loo_script_raw"], res["within_script_raw"]))
        print("  %s: n=%d 留书家 %.3f 留书体 %.3f 书体内 %.3f（未校正 %.3f）" % (
            axis, len(sub), res["loo_calligrapher"], res["loo_script"],
            res["within_script"], res["within_script_raw"]))

    dst = os.path.join(DATA, "eval_axes.csv")
    with open(dst, "w", encoding="utf-8-sig", newline="") as f:
        w2 = csv.writer(f)
        w2.writerow(["axis", "n", "loo_calligrapher", "loo_script", "within_script",
                     "loo_calligrapher_raw", "loo_script_raw", "within_script_raw"])
        for r in out:
            w2.writerow([r[0], r[1]] + [round(x, 3) if not np.isnan(x) else "" for x in r[2:]])
    print("->", dst)


if __name__ == "__main__":
    main()
