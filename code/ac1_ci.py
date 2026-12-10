# -*- coding: utf-8 -*-
"""Gwet AC1 与自助法置信区间。

两人独立标注同一批 80 字、9 条轴。本脚本重算 AC1，并用按条目重抽样的
百分位自助法给出 95% 区间——80 个条目的系数本身带很宽的误差，单点数值
不足以支撑“某条轴比另一条好”的排序。

    python code/ac1_ci.py            # 打印并写 data/ac1_ci.csv
"""
import csv, os, random

ROOT = os.environ.get("HCSU_ROOT", r"D:\数据集")
SEC = os.path.join(ROOT, "second_annotator")
DATA = os.path.join(os.path.dirname(__file__), "..", "data")
B, SEED = 4000, 20261208

# (轴名, 第二标注者的列名, 首标的列名)。顿挫与藏露的第二标注取校准后那一版
# （sec_2axis.csv 的 *2 列），首标列名不变。
AX = [("折转", "zhezhuan", "zhezhuan"), ("轻重", "qingzhong", "qingzhong"),
      ("连绵", "lianmian", "lianmian"), ("疏密", "shumi", "shumi"),
      ("顿挫", "duncuo", "duncuo"), ("藏露", "canglou2", "canglou"),
      ("字形", "zixing", "zixing"), ("欹正", "qizheng", "qizheng"),
      ("收放", "shoufang", "shoufang")]


def load(p):
    if not os.path.exists(p):
        return {}
    return {r["order"]: r for r in csv.DictReader(open(p, encoding="utf-8-sig"))}


smp = load(os.path.join(SEC, "sample.csv"))
sec = {}                                  # 四个文件共用同一批 order，必须按列合并而不是整行覆盖
for fn in ("sec_axes.csv", "sec_6.csv", "sec_form.csv", "sec_2axis.csv"):
    for o, r in load(os.path.join(SEC, "labels", fn)).items():
        sec.setdefault(o, {}).update(r)
first = {}                                # 同上：三个文件共用 order，按列合并
for fn in ("axes_labels.csv", "axes_labels6.csv", "form_labels.csv"):
    for o, r in load(os.path.join(DATA, fn)).items():
        first.setdefault(o, {}).update(r)


def ac1(pairs):
    """Gwet AC1（2 名评定者、名义类别）。pairs 为 (a, b) 列表。"""
    n = len(pairs)
    if n == 0:
        return float("nan")
    po = sum(1 for a, b in pairs if a == b) / n
    cats = {x for p in pairs for x in p}
    q = len(cats)
    if q < 2:
        return 1.0
    pe = 0.0
    for c in cats:
        pi = (sum(1 for a, _ in pairs if a == c) + sum(1 for _, b in pairs if b == c)) / (2 * n)
        pe += pi * (1 - pi)
    pe /= (q - 1)
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def kappa(pairs):
    n = len(pairs)
    if n == 0:
        return float("nan")
    po = sum(1 for a, b in pairs if a == b) / n
    cats = {x for p in pairs for x in p}
    pe = sum((sum(1 for a, _ in pairs if a == c) / n) * (sum(1 for _, b in pairs if b == c) / n) for c in cats)
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def pct(v, q):
    v = sorted(v)
    k = (len(v) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


rows, detail = [], []
for name, key, fkey in AX:
    pairs = []
    for o, r in sec.items():
        s = smp.get(o)
        if not s:
            continue
        f = first.get(s["orig_order"])
        if not f:
            continue
        a, b = (f.get(fkey) or "").strip(), (r.get(key) or "").strip()
        if not a or not b:
            continue
        # 「难辨」保留为一个类别：判断出某件事无法判断，本身就是关于判据的信息，
        # 这一点与论文 3.2 节的说法一致。丢弃它会把不一致从分母里抹掉。
        pairs.append((a, b))
    if not pairs:
        print("  %s 没有配对数据" % name); continue
    point = ac1(pairs)
    random.seed(SEED)
    boots = []
    for _ in range(B):
        sample = [pairs[random.randrange(len(pairs))] for _ in range(len(pairs))]
        boots.append(ac1(sample))
    lo, hi = pct(boots, 0.025), pct(boots, 0.975)
    rows.append((name, len(pairs), round(point, 3), round(lo, 3), round(hi, 3)))
    detail.append("%-4s n=%3d AC1 %.3f  95%%CI [%.3f, %.3f]  宽 %.3f  kappa %.3f 一致率 %.1f%%" % (
        name, len(pairs), point, lo, hi, hi - lo, kappa(pairs),
        100 * sum(1 for a, b in pairs if a == b) / len(pairs)))

print("\n".join(detail))
# 对照：顿挫另有一轮校准后重标（sec_2axis 的 duncuo2），本文取上表值
pairs2 = []
for o, r in sec.items():
    sp = smp.get(o)
    if not sp:
        continue
    f = first.get(sp["orig_order"])
    if not f:
        continue
    a, b = (f.get("duncuo") or "").strip(), (r.get("duncuo2") or "").strip()
    if a and b:
        pairs2.append((a, b))
if pairs2:
    po2 = sum(1 for x, y in pairs2 if x == y) / len(pairs2)
    print("对照：顿挫在「校准后重标」那一轮 n=%d 一致率 %.1f%% AC1 %.3f" % (
        len(pairs2), 100 * po2, ac1(pairs2)))

out = os.path.join(DATA, "ac1_ci.csv")
with open(out, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["axis", "n", "ac1", "ci95_lo", "ci95_hi"])
    w.writerows(rows)
print("\n->", out)
