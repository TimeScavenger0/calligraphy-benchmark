# -*- coding: utf-8 -*-
"""每条轴的分数有多少是书体给的：极端端的书体构成 + 书体解释的方差比例。

回答的是一个具体问题：拿这条轴的分数当条件，条件里有多少其实是"体裁"。
两个指标：
  1) 十分位构成——高分端/低分端里各书体占比，与全库基准比（lift）
  2) eta^2——把书体当单因素，分数方差中被书体解释的比例（0-1）

    python code/script_composition.py
输出 data/script_composition.csv（逐轴逐端逐书体）与屏幕摘要。
"""
import csv, os
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
AXES = ["折转", "轻重", "连绵", "疏密", "藏露", "欹正", "收放", "收笔"]


def load(fn):
    with open(os.path.join(DATA, fn), encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def eta2(vals, groups):
    """书体解释的方差比例。"""
    n = len(vals)
    if n < 10: return float("nan")
    m = sum(vals) / n
    ss_tot = sum((v - m) ** 2 for v in vals)
    if ss_tot <= 0: return float("nan")
    ss_b = 0.0
    for g in set(groups):
        vs = [v for v, gg in zip(vals, groups) if gg == g]
        if not vs: continue
        mg = sum(vs) / len(vs)
        ss_b += len(vs) * (mg - m) ** 2
    return ss_b / ss_tot


def main():
    rows = []
    for fn in ("predicted_scores_6818_v10.csv", "predicted_scores_6818_v9.csv"):
        for r in load(fn):
            r["_v"] = "v10" if "_v10" in fn else "v9"
            rows.append(r)
    by_v = {"v10": [r for r in rows if r["_v"] == "v10"], "v9": [r for r in rows if r["_v"] == "v9"]}
    out = []
    print("%-4s %5s %6s %-28s %-28s" % ("轴", "版本", "eta2", "高分端(前10%)", "低分端(后10%)"))
    for ver in ("v10", "v9"):
        rs = by_v[ver]
        n = len(rs)
        base = Counter(r["script"] for r in rs)
        k = n // 10
        for a in AXES:
            s = sorted(rs, key=lambda r: float(r[a]))
            vals = [float(r[a]) for r in rs]
            e = eta2(vals, [r["script"] for r in rs])
            top = Counter(r["script"] for r in s[-k:])
            bot = Counter(r["script"] for r in s[:k])
            for end, c in (("high", top), ("low", bot)):
                for sc, cnt in c.most_common():
                    out.append({"axis": a, "version": ver, "end": end, "script": sc,
                                "count": cnt, "share": round(cnt / k, 3),
                                "base_share": round(base[sc] / n, 3),
                                "lift": round((cnt / k) / (base[sc] / n), 2),
                                "eta2": round(e, 3)})
            print("%-4s %5s %6.3f %-28s %-28s" % (
                a, ver, e,
                " ".join("%s %.0f%%" % (b, 100*c/k) for b, c in top.most_common(2)),
                " ".join("%s %.0f%%" % (b, 100*c/k) for b, c in bot.most_common(2))))
    p = os.path.join(DATA, "script_composition.csv")
    with open(p, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["axis", "version", "end", "script", "count",
                                          "share", "base_share", "lift", "eta2"])
        w.writeheader(); w.writerows(out)
    print("\n->", p)


if __name__ == "__main__":
    main()
