# -*- coding: utf-8 -*-
"""扩量计划：算出下一轮该标哪些字、每条轴每个书体各补多少。

思路不是"随便再标一批"，而是按覆盖缺口来排：
每条轴在每个书体内，少数类当前有多少、离目标差多少，缺口大的先补。
同时产出一份盲标清单，供第二位标注者独立重标已标条目，用来算信度。

    python code/plan_expansion.py --target 40 --expansion 400 --double 120

输出：
    data/expansion_plan.csv   待新标的条目（按缺口排序）
    data/double_annot_plan.csv 供第二标注者盲标的条目（隐藏原标签）
"""
import argparse, csv, os, random
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
AXES = ["折转", "轻重", "连绵", "疏密", "藏露", "欹正", "收放", "收笔"]
SCRIPTS = ["楷书", "行书", "草书", "隶书", "篆书"]


def load(fn):
    p = os.path.join(DATA, fn)
    return list(csv.DictReader(open(p, encoding="utf-8-sig"))) if os.path.exists(p) else []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=40, help="每轴每书体希望达到的少数类条数")
    ap.add_argument("--expansion", type=int, default=400, help="本轮新标本数上限")
    ap.add_argument("--double", type=int, default=120, help="第二标注者盲标条数")
    ap.add_argument("--seed", type=int, default=20261211)
    a = ap.parse_args()
    random.seed(a.seed)

    master = load("labels_master.csv")
    hier = load("full_library_hierarchy.csv")
    have = defaultdict(set)                      # axis -> {(work_id,file)}
    for r in master:
        have[r["axis"]].add((r["work_id"], r["file"]))

    pool = [r for r in hier if r.get("quality") != "blurry"]
    by_script = defaultdict(list)
    for r in pool:
        by_script[r["script"]].append(r)

    # 1) 覆盖缺口：每轴每书体少数类缺口
    rows = []
    for axis in AXES:
        for sc in SCRIPTS:
            lab = [r for r in master if r["axis"] == axis and r["script"] == sc]
            pos = sum(1 for r in lab if r["y"] == "1")
            neg = sum(1 for r in lab if r["y"] == "0")
            minor = min(pos, neg)
            gap = max(0, a.target - minor)
            if gap == 0:
                continue
            cand = [r for r in by_script[sc]
                    if (r["work_id"], r["file"]) not in have[axis]]
            if not cand:
                continue
            random.shuffle(cand)
            take = cand[:gap]
            for r in take:
                rows.append({
                    "axis": axis, "script": sc, "work_id": r["work_id"], "file": r["file"],
                    "calligrapher": r["calligrapher"], "carrier": r["carrier"],
                    "dynasty": r.get("dynasty", ""),
                    "now_pos": pos, "now_neg": neg, "minor": minor, "gap": gap,
                    "reason": "%s/%s 少数类仅 %d 条" % (axis, sc, minor),
                })
    # 缺口大的、样本少的书体优先
    rows.sort(key=lambda r: (-r["gap"], r["minor"], r["axis"], r["script"]))
    rows = rows[:a.expansion]

    # 2) 去重（同一图同一轴只出现一次）
    seen, plan = set(), []
    for r in rows:
        k = (r["axis"], r["work_id"], r["file"])
        if k in seen:
            continue
        seen.add(k); plan.append(r)

    out1 = os.path.join(DATA, "expansion_plan.csv")
    with open(out1, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(plan[0].keys()))
        w.writeheader(); w.writerows(plan)

    # 3) 盲标清单：已标条目按轴/书体分层抽样，隐藏原标签
    double = []
    per_axis = max(1, a.double // len(AXES))
    for axis in AXES:
        sub = [r for r in master if r["axis"] == axis]
        if not sub:
            continue
        buckets = defaultdict(list)
        for r in sub:
            buckets[(r["script"], r["y"])].append(r)
        picked = []
        keys = sorted(buckets)
        i = 0
        while len(picked) < per_axis and keys:
            k = keys[i % len(keys)]
            if buckets[k]:
                picked.append(buckets[k].pop(random.randrange(len(buckets[k]))))
            i += 1
            if all(not buckets[x] for x in keys):
                break
        for r in picked:
            # 盲标清单只留定位所需字段，不给书家与书体——否则标注者打开文件就破坏了盲法
            double.append({"axis": axis, "work_id": r["work_id"], "file": r["file"]})
    random.shuffle(double)
    for i, r in enumerate(double):
        r["order"] = i + 1
    out2 = os.path.join(DATA, "double_annot_plan.csv")
    cols = ["order", "axis", "work_id", "file"]
    with open(out2, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader(); w.writerows([{k: r[k] for k in cols} for r in double])

    print("扩量清单 %s：%d 条" % (out1, len(plan)))
    print("  按轴:", dict(Counter(r["axis"] for r in plan)))
    print("  按书体:", dict(Counter(r["script"] for r in plan)))
    print("盲标清单 %s：%d 条" % (out2, len(double)))
    print("  按轴:", dict(Counter(r["axis"] for r in double)))


if __name__ == "__main__":
    main()
