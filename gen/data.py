# -*- coding: utf-8 -*-
"""把语料整理成训练张量：图像、字符 id、书家、划分、属性向量。

默认「全库身份 + 标注属性」：
  - 图像：全库 6,818 张（身份/字形由它们学）
  - 属性向量：有人工标签的 1,312 张用人工 0/1；其余用发布分值的概率（--attr-source v10）
    仅作**条件输入**，不参与任何属性损失，因此不污染人工监督。
  - 想只用标过的训练：--only-labelled
  - 想要纯人工条件（未标为缺失）：--attr-source label

    python gen/data.py --size 128
输出 gen/cache/{img,attr,meta}.npy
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
    ap.add_argument("--out", default=os.path.join(ROOT, "gen", "cache"))
    ap.add_argument("--size", type=int, default=128)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only-labelled", action="store_true", help="只用有人工标签的图")
    ap.add_argument("--attr-source", choices=["v10", "label"], default="v10",
                    help="无人工标签时用什么当代条件；label=留缺失(-1)")
    a = ap.parse_args()

    labels = {}
    for r in csv.DictReader(open(os.path.join(ROOT, "data", "labels_master.csv"), encoding="utf-8-sig")):
        labels.setdefault((r["work_id"], r["file"]), {})[r["axis"]] = int(r["y"])
    split = {(r["work_id"], r["file"]): r["split"]
             for r in csv.DictReader(open(os.path.join(ROOT, "data", "splits.csv"), encoding="utf-8-sig"))}
    v10 = {}
    for r in csv.DictReader(open(os.path.join(ROOT, "data", "predicted_scores_6818_v10.csv"), encoding="utf-8-sig")):
        v10[(r["work_id"], r["file"])] = [float(r[CH[x]]) for x in AX]

    files = []
    for base, _, fs in os.walk(a.crops):
        for f in fs:
            if f.endswith(".png"):
                files.append(os.path.join(base, f))
    files = [p for p in files
             if (os.path.basename(os.path.dirname(p)), os.path.basename(p)) in split]
    files.sort()
    if a.limit:
        files = files[:a.limit]

    imgs, chs, cals, scr, spl, attrs = [], [], [], [], [], []
    n_human = n_model = n_missing = 0
    for p in files:
        wid = os.path.basename(os.path.dirname(p))
        fil = os.path.basename(p)
        key = (wid, fil)
        has_lab = key in labels
        if a.only_labelled and not has_lab:
            continue
        vec = [-1.0] * len(AX)
        if has_lab:
            for i, x in enumerate(AX):
                if CH[x] in labels[key]:
                    vec[i] = float(labels[key][CH[x]])
        if any(v < 0 for v in vec) and a.attr_source == "v10" and key in v10:
            for i in range(len(AX)):
                if vec[i] < 0:
                    vec[i] = v10[key][i]
        n_missing += sum(1 for v in vec if v < 0)
        im = Image.open(p).convert("L").resize((a.size, a.size), Image.LANCZOS)
        imgs.append(np.asarray(im, dtype=np.uint8))
        chs.append(fil.rsplit(".", 1)[0]); cals.append(wid)
        parts = wid.rsplit("-", 1)
        scr.append(parts[1] if len(parts) == 2 else "?")
        spl.append(split.get(key, "train"))
        attrs.append(vec)

    os.makedirs(a.out, exist_ok=True)
    np.save(os.path.join(a.out, "img.npy"), np.stack(imgs))
    np.save(os.path.join(a.out, "attr.npy"), np.array(attrs, dtype=np.float32))
    np.save(os.path.join(a.out, "meta.npy"), np.array([chs, cals, scr, spl], dtype=object), allow_pickle=True)
    human_cells = sum(len(labels.get((c, f), {})) for c, f in [])
    print("样本 %d（人工标签字 %d 个），尺寸 %d" % (len(imgs), sum(1 for p in files if (os.path.basename(os.path.dirname(p)), os.path.basename(p)) in labels), a.size))
    print("划分:", {k: spl.count(k) for k in sorted(set(spl))})
    print("条件来源: 人工优先 + %s 补缺；仍缺 %d 个格子" % (a.attr_source, n_missing))


if __name__ == "__main__":
    main()
