# -*- coding: utf-8 -*-
"""把标注工具产出的结果并回 labels_master.csv。

    python code/merge_labels.py --labels data/labels_raterA.csv --source expansion:round5

规则：
- 值必须属于该轴的两类之一；「难辨」不写入主表，单独记到 data/undecidable_log.csv。
- 同一 (axis, work_id, file) 已存在时跳过，不覆盖旧标（覆盖要显式 --overwrite）。
- 元数据（script/carrier/calligrapher/dynasty/split）自动从 hierarchy 补。
- 写回前自动备份为 labels_master.csv.bak。
"""
import argparse, csv, os, shutil
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
VALUES = {
    "折转": ["方折", "圆转"], "轻重": ["厚重", "轻灵"], "连绵": ["连绵", "断笔"],
    "疏密": ["紧密", "疏朗"], "藏露": ["藏锋", "露锋"], "欹正": ["欹侧", "平正"],
    "收放": ["外拓", "内敛"], "收笔": ["出锋", "回锋"],
}


def load(fn, root=None):
    p = os.path.join(root or DATA, fn)
    return list(csv.DictReader(open(p, encoding="utf-8-sig"))) if os.path.exists(p) else []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", nargs="+", required=True)
    ap.add_argument("--source", default="manual")
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--data", default=DATA, help="数据目录（测试时可指向副本）")
    ap.add_argument("--key", default=None, help="盲标素材包的 key.csv，用于把 image 映射回 work_id/file")
    a = ap.parse_args()

    d = a.data
    master = load("labels_master.csv", d)
    hier = {(r["work_id"], r["file"]): r for r in load("full_library_hierarchy.csv", d)}
    have = {(r["axis"], r["work_id"], r["file"]): r for r in master}

    keymap = {}
    if a.key:
        for r in csv.DictReader(open(a.key, encoding="utf-8-sig")):
            keymap[r["image"]] = (r["work_id"], r["file"])
    added, dup, bad, undec = [], 0, [], []
    for p in a.labels:
        for r in csv.DictReader(open(p, encoding="utf-8-sig")):
            axis = r["axis"]; v = (r.get("value") or "").strip()
            wid, fil = r.get("work_id", ""), r.get("file", "")
            if (not wid or not fil) and keymap.get(r.get("image", "")):
                wid, fil = keymap[r["image"]]
            if v == "难辨":
                undec.append([axis, wid, fil, r.get("rater", "")]); continue
            if v not in VALUES.get(axis, []):
                bad.append((axis, wid, fil, v)); continue
            if (wid, fil) not in hier:
                bad.append((axis, wid, fil, v + "(图不在语料里)")); continue
            k = (axis, wid, fil)
            if k in have and not a.overwrite:
                dup += 1; continue
            h = hier[(wid, fil)]
            row = {"axis": axis, "work_id": wid, "file": fil,
                   "y": "1" if v == VALUES[axis][0] else "0",
                   "value": v, "source": a.source,
                   "split": h.get("split", ""), "script": h.get("script", r.get("script", "")),
                   "carrier": h.get("carrier", ""), "calligrapher": h.get("calligrapher", r.get("calligrapher", ""))}
            if k in have and a.overwrite:
                have[k].update(row)
            else:
                added.append(row); have[k] = row
            master = [m for m in master if not (m["axis"] == axis and m["work_id"] == wid and m["file"] == fil)] + ([row] if a.overwrite else [])

    cols = ["axis", "work_id", "file", "y", "value", "source", "split", "script", "carrier", "calligrapher"]
    master.extend(added)
    master.sort(key=lambda r: (r["axis"], r["work_id"], r["file"]))
    shutil.copyfile(os.path.join(d, "labels_master.csv"), os.path.join(d, "labels_master.csv.bak"))
    with open(os.path.join(d, "labels_master.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
        for r in master:
            w.writerow({c: r.get(c, "") for c in cols})
    if undec:
        p = os.path.join(d, "undecidable_log.csv")
        new = not os.path.exists(p)
        with open(p, "a", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            if new: w.writerow(["axis", "work_id", "file", "rater"])
            w.writerows(undec)
    print("新增 %d 条，跳过重复 %d 条，值非法 %d 条，难辨 %d 条" % (len(added), dup, len(bad), len(undec)))
    if bad[:5]: print("  非法样例:", bad[:5])
    print("主表现在 %d 条" % len(master))
    print("  按轴:", dict(Counter(r["axis"] for r in master)))


if __name__ == "__main__":
    main()
