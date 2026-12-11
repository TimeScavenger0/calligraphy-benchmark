# -*- coding: utf-8 -*-
"""多人标注一致性：Gwet AC1（支持 2 名以上标注者）+ 自助法区间。

输入是一个或多个长表 CSV，每条含 rater/axis/work_id/file/value。
    python code/agreement.py --raters data/labels_raterA.csv data/labels_raterB.csv

输出 data/agreement.csv 与屏幕表格：每轴 n 条目、有效标注者数、原始一致率、
AC1、95% 区间。区间用按条目重抽样的百分位法。

AC1 的多标注者形式（Gwet 2008）：
    AC1 = (Pa - Pe) / (1 - Pe)
    Pa = 条目内两两一致的平均
    Pe = 1/(q-1) * Σ p_k (1 - p_k)，p_k 为所有评分的类别 k 占比
「难辨」作为一个类别参与计算，与论文 3.2 节口径一致。
"""
import argparse, csv, os, random
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")


def load(paths):
    items = defaultdict(dict)     # (axis,wid,file) -> {rater: value}
    for p in paths:
        for r in csv.DictReader(open(p, encoding="utf-8-sig")):
            k = (r["axis"], r["work_id"], r["file"])
            items[k][r["rater"]] = r["value"]
    return items


def ac1_from(ratings):
    """ratings: list of lists（每个条目一份评分列表）。
    返回 (Pa, Pe, AC1)。少于 2 名标注者的条目跳过。"""
    rs = [v for v in ratings if len(v) >= 2]
    if not rs:
        return float("nan"), float("nan"), float("nan")
    pa_num = 0.0
    pa_den = 0
    pool = Counter()
    total = 0
    for vals in rs:
        c = Counter(vals)
        m = len(vals)
        pairs = sum(n * (n - 1) for n in c.values())
        pa_num += pairs / (m * (m - 1))
        pa_den += 1
        for v, n in c.items():
            pool[v] += n
            total += n
    pa = pa_num / pa_den
    q = len(pool)
    if q < 2:
        return pa, 1.0, 1.0
    pe = sum((n / total) * (1 - n / total) for n in pool.values()) / (q - 1)
    return pa, pe, (pa - pe) / (1 - pe)


def pct(v, q):
    v = sorted(v)
    k = (len(v) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raters", nargs="+", required=True)
    ap.add_argument("--out", default=os.path.join(DATA, "agreement.csv"))
    ap.add_argument("--boot", type=int, default=4000)
    ap.add_argument("--seed", type=int, default=20261211)
    a = ap.parse_args()
    random.seed(a.seed)

    items = load(a.raters)
    axes = sorted({k[0] for k in items})
    rows = []
    for axis in axes:
        per_item = [sorted(v.values()) for k, v in items.items() if k[0] == axis]
        per_item = [v for v in per_item if len(v) >= 2]
        if not per_item:
            continue
        pa, pe, s = ac1_from(per_item)
        boots = []
        for _ in range(a.boot):
            sample = [per_item[random.randrange(len(per_item))] for _ in range(len(per_item))]
            _, _, b = ac1_from(sample)
            if b == b:
                boots.append(b)
        lo, hi = (pct(boots, 0.025), pct(boots, 0.975)) if boots else (float("nan"), float("nan"))
        raters = max(len(v) for v in per_item)
        rows.append({"axis": axis, "n": len(per_item), "raters": raters,
                     "raw_agreement": round(pa, 3), "ac1": round(s, 3),
                     "ci_lo": round(lo, 3), "ci_hi": round(hi, 3)})
        print("%-4s n=%3d 标注者=%d 一致率 %.3f  AC1 %.3f  [%.3f, %.3f]" % (
            axis, len(per_item), raters, pa, s, lo, hi))
    with open(a.out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["axis", "n", "raters", "raw_agreement", "ac1", "ci_lo", "ci_hi"])
        w.writeheader(); w.writerows(rows)
    print("->", a.out)


if __name__ == "__main__":
    main()
