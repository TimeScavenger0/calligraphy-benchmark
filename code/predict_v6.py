
# -*- coding: utf-8 -*-
"""最终版分值 v6：直接测量（字形/疏密）+ 深度特征联合建模（其余七轴）。"""
import os, csv, json
import numpy as np
ROOT=r"D:\数据集"
base=list(csv.DictReader(open(os.path.join(ROOT,"hcsu","all_features.csv"),encoding="utf-8-sig")))
F=np.load(os.path.join(ROOT,"hcsu","resnet18_all.npy"))
keys=list(csv.DictReader(open(os.path.join(ROOT,"hcsu","resnet18_all_keys.csv"),encoding="utf-8-sig")))
rowid={(r["work_id"],r["file"]): int(r["row"]) for r in keys}
smp={r["order"]: r for r in csv.DictReader(open(os.path.join(ROOT,"axes_sample.csv"),encoding="utf-8-sig"))}
cache={c["order"]: c for c in json.load(open(os.path.join(ROOT,"stroke_cache.json"),encoding="utf-8"))}
l3={r["order"]: r for r in csv.DictReader(open(os.path.join(ROOT,"axes_labels.csv"),encoding="utf-8-sig"))}
l6={r["order"]: r for r in csv.DictReader(open(os.path.join(ROOT,"axes_labels6.csv"),encoding="utf-8-sig"))}
lf={r["order"]: r for r in csv.DictReader(open(os.path.join(ROOT,"form_labels.csv"),encoding="utf-8-sig"))}
MAP={"折转":("zhezhuan",{"方折":1,"圆转":-1},l3),"轻重":("qingzhong",{"厚重":1,"轻灵":-1},l3),
     "连绵":("lianmian",{"连绵":1,"断笔":-1},l3),"疏密":("shumi",{"紧密":1,"疏朗":-1},l6),
     "顿挫":("duncuo",{"顿挫明显":1,"平滑":-1},l6),"藏露":("canglou",{"藏锋":1,"露锋":-1},l6),
     "字形":("zixing",{"修长":-1,"方整":0,"扁平":1},lf),"欹正":("qizheng",{"平正":-1,"欹侧":1},lf),
     "收放":("shoufang",{"内敛":-1,"外拓":1},lf)}
AX=list(MAP)
keys_lab=[]; Y=[]; WHO=[]
for o in smp:
    v=[]; ok=True
    for n in AX:
        c,mp,src=MAP[n]; r=src.get(o)
        if not r or r.get(c) not in mp: ok=False; break
        v.append(mp[r[c]])
    if not ok: continue
    s=smp[o]
    k=(os.path.basename(os.path.dirname(s["path"])), os.path.basename(s["path"]))
    if k not in rowid: continue
    keys_lab.append(rowid[k]); Y.append(v); WHO.append(smp[o].get("who",""))
Y=np.array(Y,float); WHO=np.array(WHO)
X=F[keys_lab]
print("标注样本", X.shape, "书家", len(set(WHO)))

DIRECT={"字形":"ink_aspect", "疏密":"looseness"}
baseidx={ (r["work_id"],r["file"]): r for r in base }
out={a: np.zeros(len(base)) for a in AX}
for a,f in DIRECT.items():
    col=f; v=np.array([float(base[i][col]) for i in range(len(base))])
    y=Y[:,AX.index(a)]
    vv=np.array([float(base[i][col]) for i in keys_lab])
    sgn=np.sign(np.corrcoef(vv,y)[0,1]) or 1.0
    mu,sd=v.mean(),v.std()+1e-9
    out[a]=sgn*(v-mu)/sd
    print(f"  {a}: 直接测量 {f} 方向{sgn:+.0f}")

LEARN=[a for a in AX if a not in DIRECT]
jidx=[AX.index(a) for a in LEARN]
Yl=Y[:,jidx]
lam=30.0
mu,sd=X.mean(0),X.std(0)+1e-9
Z=(X-mu)/sd
A=np.linalg.solve(Z@Z.T+lam*np.eye(len(Z)), Yl-Yl.mean(0))
S=((F-mu)/sd)@(Z.T@A)+Yl.mean(0)
for k,a in enumerate(LEARN): out[a]=S[:,k]
print("联合建模完成", S.shape)

with open(os.path.join(ROOT,"hcsu","style_scores_v6.csv"),"w",encoding="utf-8-sig",newline="") as f:
    w=csv.writer(f); w.writerow(["work_id","file","calligrapher","script","carrier","dynasty","quality"]+AX)
    for i,r in enumerate(base):
        w.writerow([r["work_id"],r["file"],r["calligrapher"],r["script"],r["carrier"],r["dynasty"],r["quality"]]+[round(float(out[a][i]),4) for a in AX])
print("-> style_scores_v6.csv")

P=np.column_stack([out[a] for a in AX])[keys_lab]
CL=np.corrcoef(Y.T); CS=np.corrcoef(P.T)
def avg(C): return (np.abs(C).sum()-len(AX))/(len(AX)*(len(AX)-1))
print(f"\n轴间平均 |r|: 标签 {avg(CL):.2f}   v6 {avg(CS):.2f}")
for a,b in [("折转","连绵"),("折转","顿挫"),("疏密","收放"),("连绵","欹正"),("轻重","疏密")]:
    i,j=AX.index(a),AX.index(b)
    print(f"  {a}-{b}: 标签 {CL[i,j]:+.2f}  v6 {CS[i,j]:+.2f}")
