# -*- coding: utf-8 -*-
"""把语料整理成训练张量：图像、字符 id、书家、划分、人工属性标签（带缺失掩码）。

    python gen/data.py --crops release_bundle/crops --out gen/cache --size 128

输出 gen/cache/ 下四个 npy：
    img.npy    uint8 [N, S, S]
    meta.npy   object 数组，按 key 存 (char, calligrapher, script, split)
    attr.npy   float32 [N, 8]，取值 0/1 为人工标签，-1 表示该轴未标
"""
import argparse, csv, os
import numpy as np
from PIL import Image

AX = ["Turn", "Weight", "Linkage", "Density", "Exposure", "Tilt", "Spread", "Ending"]
CH = {"Turn": "折转", "Weight": "轻重", "Linkage": "连绵", "Density": "疏密",
      "Exposure": "藏露", "Tilt": "欹正", "Spread": "收放", "Ending": "收笔"}
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser()
    hc = os.environ.get("HCSU_ROOT", r"D:\数据集")
    ap.add_argument("--crops", default=os.environ.get("CROPS_DIR",
                    hc + r"\hcsu" if os.path.isdir(hc + r"\hcsu")
                    else os.path.join(r"D:\生成", "release_bundle", "crops")))
    ap.add_argument("--all", action="store_true", help="连未标注的字一起收（默认只用标过的）")
    ap.add_argument("--out", default=os.path.join(ROOT, "gen", "cache"))
    ap.add_argument("--size", type=int, default=128)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()

    labels = {}
    for r in csv.DictReader(open(os.path.join(ROOT, "data", "labels_master.csv"), encoding="utf-8-sig")):
        labels.setdefault((r["work_id"], r["file"]), {})[r["axis"]] = int(r["y"])
    split = {(r["work_id"], r["file"]): r["split"]
             for r in csv.DictReader(open(os.path.join(ROOT, "data", "splits.csv"), encoding="utf-8-sig"))}

    files = []
    for base, _, fs in os.walk(a.crops):
        for f in fs:
            if f.endswith(".png"):
                files.append(os.path.join(base, f))
    files.sort()
    if a.limit:
        files = files[:a.limit]

    imgs, chs, cals, scr, spl, attrs = [], [], [], [], [], []
    skipped = 0
    for p in files:
        wid = os.path.basename(os.path.dirname(p))
        fil = os.path.basename(p)
        ch = fil.rsplit(".", 1)[0]
        if not a.all and (wid, fil) not in labels:
            skipped += 1
            continue
        im = Image.open(p).convert("L").resize((a.size, a.size), Image.LANCZOS)
        imgs.append(np.asarray(im, dtype=np.uint8))
        chs.append(ch); cals.append(wid)
        parts = wid.rsplit("-", 1)
        scr.append(parts[1] if len(parts) == 2 else "?")
        spl.append(split.get((wid, fil), "train"))
        v = labels.get((wid, fil), {})
        attrs.append([float(v.get(CH[x], -1)) for x in AX])

    os.makedirs(a.out, exist_ok=True)
    np.save(os.path.join(a.out, "img.npy"), np.stack(imgs))
    np.save(os.path.join(a.out, "attr.npy"), np.array(attrs, dtype=np.float32))
    np.save(os.path.join(a.out, "meta.npy"), np.array([chs, cals, scr, spl], dtype=object), allow_pickle=True)
    print("跳过未标注 %d 张" % skipped)
    print("样本 %d，尺寸 %d，划分 %s" % (len(imgs), a.size,
          {k: spl.count(k) for k in set(spl)}))
    print("属性标注覆盖:", {x: int((np.array(attrs)[:, i] >= 0).sum()) for i, x in enumerate(AX)})


if __name__ == "__main__":
    main()
