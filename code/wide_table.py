# -*- coding: utf-8 -*-
"""把八轴长表转成「一个字一行」的宽表，方便肉眼看和手查。

长表 labels_master.csv 是权威源（一行 = 一个字 × 一条轴），因为它能记每条轴各自的
来源批次，也便于逐轴取子集；宽表只是同一批数据的另一种摆法，由本脚本生成，不手改。

    python code/wide_table.py            # 输出 data/labels_wide.csv
    python code/wide_table.py --xlsx     # 另存一份 Excel

空白 = 该字这条轴没标过，不是否定判断。
"""
import argparse, csv, os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
AXES = ["折转", "轻重", "连绵", "疏密", "藏露", "欹正", "收放", "收笔"]
EN = {"折转": "Turn", "轻重": "Weight", "连绵": "Linkage", "疏密": "Density",
      "藏露": "Exposure", "欹正": "Tilt", "收放": "Spread", "收笔": "Ending"}
VAL = {"方折": "square", "圆转": "round", "厚重": "heavy", "轻灵": "light",
       "连绵": "connected", "断笔": "broken", "紧密": "compact", "疏朗": "sparse",
       "藏锋": "concealed", "露锋": "exposed", "欹侧": "slanted", "平正": "upright",
       "外拓": "outward", "内敛": "inward", "出锋": "pointed", "回锋": "returned",
       "人工": "human", "模型": "model", "公式": "formula"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--xlsx", action="store_true")
    a = ap.parse_args()

    rows = list(csv.DictReader(open(os.path.join(DATA, "labels_master.csv"), encoding="utf-8-sig")))
    per = {}
    for r in rows:
        k = (r["work_id"], r["file"])
        d = per.setdefault(k, {"work_id": r["work_id"], "file": r["file"],
                               "calligrapher": r.get("calligrapher", ""),
                               "script": r.get("script", ""),
                               "carrier": r.get("carrier", ""),
                               "split": r.get("split", "")})
        d[r["axis"]] = r["value"]
        d[r["axis"] + "_y"] = r["y"]
        d[r["axis"] + "_source"] = r.get("source", "")

    cols = ["work_id", "file", "calligrapher", "script", "carrier", "split"]
    for ax in AXES:
        cols += [EN[ax], EN[ax] + "_y", EN[ax] + "_source"]

    out = []
    for d in sorted(per.values(), key=lambda x: (x["work_id"], x["file"])):
        row = {}
        for ax in AXES:
            row[EN[ax]] = VAL.get(d.get(ax, ""), d.get(ax, ""))
            row[EN[ax] + "_y"] = d.get(ax + "_y", "")
            row[EN[ax] + "_source"] = d.get(ax + "_source", "")
        for c in cols[:6]:
            row[c] = d.get(c, "")
        out.append(row)

    p = os.path.join(DATA, "labels_wide.csv")
    with open(p, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader(); w.writerows(out)
    filled = {EN[ax]: sum(1 for r in out if r[EN[ax]] != "") for ax in AXES}
    print("宽表 %s：%d 行 × %d 列" % (p, len(out), len(cols)))
    print("  每轴有标注的字数:", filled)
    print("  八轴齐全:", sum(1 for r in out if all(r[EN[ax]] for ax in AXES)))
    print("  只标一轴:", sum(1 for r in out if sum(1 for ax in AXES if r[EN[ax]]) == 1))

    if a.xlsx:
        from openpyxl import Workbook
        wb = Workbook(write_only=True)
        ws = wb.create_sheet("labels_wide")
        ws.append(cols)
        for r in out:
            ws.append([r[c] for c in cols])
        q = os.path.join(DATA, "labels_wide.xlsx")
        wb.save(q)
        print("  Excel:", q)


if __name__ == "__main__":
    main()
