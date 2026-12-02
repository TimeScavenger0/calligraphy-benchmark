
# -*- coding: utf-8 -*-
"""划分 v3：书家级完全隔离。train / val / test_unseen 三方无共同书家。"""
import os, csv
from collections import defaultdict, Counter
ROOT=r"D:\数据集"
rows=list(csv.DictReader(open(os.path.join(ROOT,"hcsu","all_features.csv"),encoding="utf-8-sig")))
by_who=defaultdict(list)
for r in rows: by_who[r["calligrapher"]].append(r)
who_script=defaultdict(Counter)
for r in rows: who_script[r["calligrapher"]][r["script"]]+=1
n={w:len(v) for w,v in by_who.items()}
print("书家覆盖书体统计:")
for sc in ("楷书","行书","草书","隶书","篆书"):
    ws=[w for w in by_who if who_script[w][sc]>=40]
    print(f"  {sc}: {len(ws)} 位  {ws[:8]}")

HELD=['董其昌','蔡襄','陈道复','何绍基','邓石如']   # test_unseen
VAL =['苏轼','王羲之','王福庵','伊秉绶','怀素']      # 验证（若与留出重名则跳过）
VAL=[w for w in VAL if w in by_who and w not in HELD]
print("\n验证集书家", VAL)
for w in VAL: print(f"   {w}: {dict(who_script[w])} 共{n[w]}")

split={}
for w in by_who:
    tag = "test_unseen" if w in HELD else ("val" if w in VAL else "train")
    for r in by_who[w]: split[(r["work_id"],r["file"])]=tag
cnt=Counter(split.values())
print("\n划分:", dict(cnt), " 总", sum(cnt.values()))
for sp in ("train","val","test_unseen"):
    c=Counter(r["script"] for r in rows if split[(r["work_id"],r["file"])]==sp)
    print(f"  {sp:12s} {dict(c)}")
leak=sum(1 for w in by_who if len({split[(r['work_id'],r['file'])] for r in by_who[w]})>1)
print("书家跨集合:", leak, "（应为 0）")
print("三方书家数: test", len(HELD), " val", len(VAL), " train", len(by_who)-len(HELD)-len(VAL))
with open(os.path.join(ROOT,"hcsu","splits.csv"),"w",encoding="utf-8-sig",newline="") as f:
    w=csv.writer(f); w.writerow(["work_id","file","calligrapher","script","split"])
    for r in rows: w.writerow([r["work_id"],r["file"],r["calligrapher"],r["script"],split[(r["work_id"],r["file"])]])
print("-> hcsu/splits.csv")
