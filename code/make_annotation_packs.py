# -*- coding: utf-8 -*-
"""把标注任务打成四个可传递的包。

包 1 / 2：扩量，各 200 条，原班两人各拿一包（互不重叠，按轴与书体分层对半切）。
包 3 / 4：一致性，同一批 120 条，两位新标注者各拿一包（内容相同、互不知情）。

每个包自成一体：images/ + plan.csv + annotate.py + run.bat + 说明.txt。
组织者另存 keys/<包名>.csv，用于把 0001.png 这类改名映射回 work_id/file。

    python code/make_annotation_packs.py
"""
import csv, os, shutil, zipfile
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
DIST = os.path.join(ROOT, "dist")
KEYS = os.path.join(ROOT, "dist", "_keys")
HCSU = os.environ.get("HCSU_ROOT", r"D:\数据集")
IMG_ROOT = os.path.join(HCSU, "hcsu")

NOTE = """【任务说明】

你好！这是一个逐字判断书法用笔的任务，一张图只需判断一个属性，约 5 秒一张。

一、怎么开始
   双击 run.bat（需要这台电脑装了 Python 和 Pillow；没装就先装 Python，然后 pip install pillow）。

二、怎么判断
   窗口上方写着这一步判的是哪条轴，比如「收笔」，图下面是两个选项：
     按 1  → 出锋
     按 2  → 回锋
     按 3  → 这张我看不准（不要勉强选）
   判完自动跳到下一张。按 Backspace 可以退回上一张改；按 Esc 退出，进度已经存好了，
   下次双击 run.bat 会接着标剩下的。

三、要求（很重要）
   1. 只看图，不要猜这是谁写的、哪个朝代的——这个任务本身就是判断"只看这一笔"。
   2. 不要上网搜这个字的样子，也不要去问别人。
   3. 累了就停，隔一天接着标没关系。
   4. 判断标准以你手上的《书法笔法属性标注规范》为准；没有的话按直觉判，拿不准就按 3。

四、标完之后
   把 result_XXXX.csv 这个文件发回来即可，不要改文件内容，也不要删图。

五、关于隐私
   这些图只用于本项研究，不对外发布。
"""


def find_img(wid, fil):
    for c in ("tie", "bei"):
        p = os.path.join(IMG_ROOT, c, wid, fil)
        if os.path.exists(p):
            return p
    return None


def build_pack(name, items, rater, axis_note):
    d = os.path.join(DIST, name)
    if os.path.isdir(d):
        shutil.rmtree(d)
    imgd = os.path.join(d, "images")
    os.makedirs(imgd, exist_ok=True)
    plan, key, miss = [], [], 0
    for i, r in enumerate(items, 1):
        src = find_img(r["work_id"], r["file"])
        if not src:
            miss += 1
            continue
        img = "%04d.png" % i
        shutil.copyfile(src, os.path.join(imgd, img))
        plan.append({"order": i, "axis": r["axis"], "image": img})
        key.append({"order": i, "axis": r["axis"], "image": img,
                    "work_id": r["work_id"], "file": r["file"],
                    "script": r.get("script", ""), "calligrapher": r.get("calligrapher", "")})
    with open(os.path.join(d, "plan.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["order", "axis", "image"]); w.writeheader(); w.writerows(plan)
    shutil.copyfile(os.path.join(HERE, "annotate.py"), os.path.join(d, "annotate.py"))
    with open(os.path.join(d, "run.bat"), "w", encoding="utf-8") as f:
        f.write("@echo off\r\nchcp 65001 >nul\r\n"
                "python annotate.py --plan plan.csv --image-dir images --rater %s --out result_%s.csv --blind\r\n"
                "if errorlevel 1 (echo. & echo 运行失败：请确认已安装 Python 与 Pillow（pip install pillow）)\r\n"
                "pause\r\n" % (rater, rater))
    with open(os.path.join(d, "说明.txt"), "w", encoding="utf-8") as f:
        f.write(NOTE)
    os.makedirs(KEYS, exist_ok=True)
    with open(os.path.join(KEYS, name + ".csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["order", "axis", "image", "work_id", "file", "script", "calligrapher"])
        w.writeheader(); w.writerows(key)
    zpath = os.path.join(DIST, name + ".zip")
    if os.path.exists(zpath):
        os.remove(zpath)
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for base, _, files in os.walk(d):
            for fn in files:
                p = os.path.join(base, fn)
                z.write(p, os.path.relpath(p, d))
    print("%-12s %3d 条  %5.1f MB  -> %s" % (name, len(plan), os.path.getsize(zpath) / 1e6, zpath))
    return len(plan), miss


def split_half(items):
    """按轴+书体分层，交替分配，保证两半成分接近。"""
    buckets = defaultdict(list)
    for r in items:
        buckets[(r["axis"], r.get("script", ""))].append(r)
    a, b = [], []
    for k in sorted(buckets):
        for i, r in enumerate(buckets[k]):
            (a if i % 2 == 0 else b).append(r)
    return a, b


def main():
    exp = list(csv.DictReader(open(os.path.join(DATA, "expansion_plan.csv"), encoding="utf-8-sig")))
    dbl = list(csv.DictReader(open(os.path.join(DATA, "double_annot_plan.csv"), encoding="utf-8-sig")))
    hier = {(r["work_id"], r["file"]): r for r in
            csv.DictReader(open(os.path.join(DATA, "full_library_hierarchy.csv"), encoding="utf-8-sig"))}
    for r in exp:
        h = hier.get((r["work_id"], r["file"]), {})
        r.setdefault("script", h.get("script", ""))
        r["script"] = r.get("script") or h.get("script", "")
        r["calligrapher"] = r.get("calligrapher") or h.get("calligrapher", "")
    # 扩量：对半切
    e1, e2 = split_half(exp)
    build_pack("P1_扩量_A", e1, "A", "扩量")
    build_pack("P2_扩量_B", e2, "B", "扩量")
    # 一致性：同一批，两个包
    build_pack("P3_一致性_C", dbl, "C", "一致性")
    build_pack("P4_一致性_D", dbl, "D", "一致性")
    print("\n包都在 %s，密钥在 %s" % (DIST, KEYS))
    print("扩量两包合计 %d 条，一致性两包含同一批 %d 条（这是设计如此）。" % (len(e1) + len(e2), len(dbl)))


if __name__ == "__main__":
    main()
