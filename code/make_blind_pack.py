# -*- coding: utf-8 -*-
"""把盲标清单做成真正盲的素材包：图片改名、书家与书体不出现在标注者能看到的地方。

    python code/make_blind_pack.py --plan data/double_annot_plan.csv --round round5

产出：
    blind_pack/<round>/images/0001.png ...   给标注者
    blind_pack/<round>/plan.csv              给标注者（只有 order/axis/image）
    blind_pack/<round>/key.csv               留在你这，order → work_id/file/书家，合并时用
"""
import argparse, csv, os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
OUT = os.path.join(HERE, "..", "blind_pack")
ROOT = os.environ.get("HCSU_ROOT", r"D:\数据集")
IMG_ROOT = os.path.join(ROOT, "hcsu")


def find_img(wid, fil):
    for c in ("tie", "bei"):
        p = os.path.join(IMG_ROOT, c, wid, fil)
        if os.path.exists(p):
            return p
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--round", default="round5")
    a = ap.parse_args()

    hier = {(r["work_id"], r["file"]): r for r in
            csv.DictReader(open(os.path.join(DATA, "full_library_hierarchy.csv"), encoding="utf-8-sig"))}
    rows = list(csv.DictReader(open(a.plan, encoding="utf-8-sig")))
    d = os.path.join(OUT, a.round)
    imgd = os.path.join(d, "images")
    if os.path.isdir(d):
        shutil.rmtree(d)
    os.makedirs(imgd, exist_ok=True)

    plan, key, miss = [], [], 0
    for i, r in enumerate(rows, 1):
        src = find_img(r["work_id"], r["file"])
        if not src:
            miss += 1; continue
        name = "%04d.png" % i
        shutil.copyfile(src, os.path.join(imgd, name))
        plan.append({"order": i, "axis": r["axis"], "image": name})
        h = hier.get((r["work_id"], r["file"]), {})
        key.append({"order": i, "axis": r["axis"], "image": name,
                    "work_id": r["work_id"], "file": r["file"],
                    "script": h.get("script", ""), "calligrapher": h.get("calligrapher", "")})
    with open(os.path.join(d, "plan.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["order", "axis", "image"]); w.writeheader(); w.writerows(plan)
    with open(os.path.join(d, "key.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["order", "axis", "image", "work_id", "file", "script", "calligrapher"])
        w.writeheader(); w.writerows(key)
    print("素材包 %s：%d 张（跳过 %d 张找不到图）" % (d, len(plan), miss))
    print("  给标注者：images/ 与 plan.csv")
    print("  自己留着：key.csv（合并标注时用 --key 指它）")


if __name__ == "__main__":
    main()
