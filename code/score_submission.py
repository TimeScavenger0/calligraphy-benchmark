# -*- coding: utf-8 -*-
"""给外部提交打分的脚本：读一列逐字分值，按固定划分算 AUC。

    python code/score_submission.py --scores 我的分值.csv --name my-model

输入 CSV 必须有 work_id, file 两列，其后每列是一个轴（英文轴名），值越大越像正例。
覆盖不了的字按缺失处理；至少要有 5 个正例和 5 个负例才给分。
"""
import argparse, csv, json, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
OUTD = os.path.join(HERE, "..", "leaderboard", "results")
AX = ["Turn", "Weight", "Linkage", "Density", "Exposure", "Tilt", "Spread", "Ending"]
CH = {"Turn": "折转", "Weight": "轻重", "Linkage": "连绵", "Density": "疏密",
      "Exposure": "藏露", "Tilt": "欹正", "Spread": "收放", "Ending": "收笔"}


def auc(x, y):
    pos, neg = x[y], x[~y]
    if len(pos) < 5 or len(neg) < 5:
        return float("nan")
    return float(np.mean([(a > b) + 0.5 * (a == b) for a in pos for b in neg]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scores", required=True)
    ap.add_argument("--name", required=True)
    a = ap.parse_args()

    sub = {}
    for r in csv.DictReader(open(a.scores, encoding="utf-8-sig")):
        sub[(r["work_id"], r["file"])] = r
    lab = list(csv.DictReader(open(os.path.join(DATA, "labels_master.csv"), encoding="utf-8-sig")))
    split = {(r["work_id"], r["file"]): r["split"]
             for r in csv.DictReader(open(os.path.join(DATA, "splits.csv"), encoding="utf-8-sig"))}

    res = {"name": a.name, "axes": {}}
    print("%-9s %6s %8s %8s %9s %8s" % ("axis", "n", "all", "test", "test_ws", "cv_ws"))
    for ax in AX:
        rows = [r for r in lab if r["axis"] == CH[ax] and (r["work_id"], r["file"]) in sub]
        if not rows:
            continue
        y = np.array([float(r["y"]) for r in rows])
        x = np.array([float(sub[(r["work_id"], r["file"])][ax]) for r in rows])
        allv = auc(x, y > .5)
        te = [i for i, r in enumerate(rows) if split.get((r["work_id"], r["file"])) == "test_unseen"]
        tv = auc(x[te], y[te] > .5) if len(te) > 10 else float("nan")
        # 分书体加权：只保留正负例都够的书体，避免"认书体"把 AUC 抬上去
        parts = []
        for sc in {rows[i]["script"] for i in te}:
            m = [i for i in te if rows[i]["script"] == sc]
            yy = y[m]
            if len(m) >= 20 and yy.sum() >= 5 and (1 - yy).sum() >= 5:
                v = auc(x[m], yy > .5)
                if not np.isnan(v): parts.append((len(m), max(v, 1 - v)))
        tws = sum(n * v for n, v in parts) / sum(n for n, _ in parts) if parts else float("nan")
        ws = []
        for sc in {r["script"] for r in rows}:
            m = np.array([r["script"] == sc for r in rows])
            if m.sum() >= 50 and y[m].sum() >= 5 and (1 - y[m]).sum() >= 5:
                v = auc(x[m], y[m] > .5)
                if not np.isnan(v): ws.append(max(v, 1 - v))
        wsv = float(np.mean(ws)) if ws else float("nan")
        res["axes"][ax] = {"n": len(rows), "auc_all": allv, "auc_test": tv,
                           "test_within_script": tws, "within_script": wsv}
        print("%-9s %6d %8.3f %8.3f %8.3f %8.3f" % (ax, len(rows), allv, tv, tws, wsv))

    os.makedirs(OUTD, exist_ok=True)
    p = os.path.join(OUTD, a.name.replace(" ", "_") + ".json")
    json.dump(res, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("->", p)


if __name__ == "__main__":
    main()
