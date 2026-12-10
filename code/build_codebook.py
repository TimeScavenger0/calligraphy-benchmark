# -*- coding: utf-8 -*-
"""由 labels_master.csv 生成机读 codebook（data/codebook.json）。

labels_master 是本仓库的权威标注表；本脚本只读它，加上四份原始标注里
「难辨」的计数，产出列含义、取值域、正例定义与文件角色。

    python code/build_codebook.py
"""
import csv, json, os
from collections import Counter, OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")

# 轴 -> (中文全称, 正例取值, 取自哪份原始标注)
AXES = OrderedDict([
    ("折转", ("方折 vs 圆转", "方折", "axes_labels.csv")),
    ("轻重", ("厚重 vs 轻灵", "厚重", "axes_labels.csv")),
    ("连绵", ("连绵 vs 断笔", "连绵", "axes_labels.csv")),
    ("疏密", ("紧密 vs 疏朗", "紧密", "axes_labels6.csv")),
    ("藏露", ("藏锋 vs 露锋", "藏锋", "axes_labels6.csv")),
    ("欹正", ("欹侧 vs 平正", "欹侧", "form_labels.csv")),
    ("收放", ("外拓 vs 内敛", "外拓", "form_labels.csv")),
    ("收笔", ("出锋 vs 回锋", "出锋", "end_axis_346.csv")),
])
RAW = ["axes_labels.csv", "axes_labels6.csv", "form_labels.csv", "end_axis_346.csv"]
ROLES = {
    "axes_labels.csv": "原始标注批次一（折转/轻重/连绵），含「难辨」，留痕用",
    "axes_labels6.csv": "原始标注批次二（疏密/难辨顿挫/藏露），含「难辨」，留痕用",
    "form_labels.csv": "原始标注批次三（字形/中宫/欹正/收放），含「难辨」，留痕用",
    "end_axis_346.csv": "原始标注批次四（收笔），留痕用",
    "labels_master.csv": "权威标注表：八轴长表，一行一图一词，含 y 与 split；建模用这一份",
    "expansion_labels_400.csv": "四轮定向扩充的原始记录",
    "relabel_blind_80.csv": "同一读者隐去书家书体后的盲测重标",
    "stroke_level_220.csv": "笔画级标注：每字最突出的一笔及其属性",
    "splits.csv": "按书家隔离的三方划分",
    "predicted_scores_6818_v9.csv": "全库分值·线性探针版（岭回归判别值，方向不敏感，仅对照）",
    "predicted_scores_6818_v10.csv": "全库分值·MobileNetV3 版（sigmoid 概率，方向固定，推荐）",
    "full_library_hierarchy.csv": "层级表：朝代→书家→书体→逐字各轴取值 + 来源 + 置信度",
    "full_library_hierarchy.xlsx": "同上，Excel 版，供人工浏览",
    "v9_eval.csv": "三协议评估·round4 标注之前（n 与主表不同，仅存档）",
    "eval_axes.csv": "三协议评估·以主表为准，论文表 1 用这一份",
    "ac1_ci.csv": "两读者 Gwet AC1 与自助法区间",
}


def main():
    rows = list(csv.DictReader(open(os.path.join(DATA, "labels_master.csv"), encoding="utf-8-sig")))
    book = {
        "dataset": "calligraphy-benchmark",
        "version": "v0.9",
        "generated_from": "data/labels_master.csv",
        "rows": len(rows),
        "images": len({(r["work_id"], r["file"]) for r in rows}),
        "key": ["work_id", "file", "axis"],
        "blank_means": "未标注：该图没有在这一轮里标过这条轴，不是否定判断",
        "undecidable": "原始标注里的「难辨」：判据不足以支持该轴。只在四份原始批次里出现，不进 labels_master",
        "axes": [],
    }
    for axis, (desc, pos, src) in AXES.items():
        sub = [r for r in rows if r["axis"] == axis]
        vals = Counter(r["value"] for r in sub)
        book["axes"].append({
            "axis": axis, "desc": desc, "positive": pos, "raw_source": src,
            "n": len(sub), "n_pos": sum(1 for r in sub if r["y"] == "1"),
            "n_neg": sum(1 for r in sub if r["y"] == "0"),
            "values": dict(vals),
            "by_split": dict(Counter(r["split"] for r in sub)),
            "sources": dict(Counter(r["source"] for r in sub)),
        })
    book["not_axes"] = {
        "字形": "用缩尾后的宽高比直接测量，不是分类标签",
        "顿挫": "三轮后退役，保留为描述性字段，不进量化统计",
        "中宫": "与疏密高度相关（+0.31 至 +0.67），已并入疏密，仅留痕",
    }
    book["files"] = {k: {"role": v} for k, v in ROLES.items()}
    und = {}
    for f in RAW:
        p = os.path.join(DATA, f)
        if not os.path.exists(p):
            continue
        rs = list(csv.DictReader(open(p, encoding="utf-8-sig")))
        und[f] = sum(1 for r in rs for k, v in r.items() if v == "难辨")
    book["undecidable_counts_by_file"] = und
    out = os.path.join(DATA, "codebook.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(book, fh, ensure_ascii=False, indent=2)
    print("codebook ->", out)
    print("行", book["rows"], "图", book["images"], "轴", len(book["axes"]))
    for a in book["axes"]:
        print("  %-3s n=%3d 正例=%3d  %s" % (a["axis"], a["n"], a["n_pos"], a["desc"]))


if __name__ == "__main__":
    main()
