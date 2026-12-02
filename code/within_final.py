
# -*- coding: utf-8 -*-
"""书体内验证：固定书体，只留书家，看能不能分辨个体差异。"""
import os, csv
import numpy as np
ROOT=r"D:\数据集"
base=list(csv.DictReader(open(os.path.join(ROOT,"hcsu","all_features.csv"),encoding="utf-8-sig")))
extra={(r["work_id"],r["file"]): r for r in csv.DictReader(open(os.path.join(ROOT,"hcsu","extra_feats.csv"),encoding="utf-8-sig"))}
for r in base:
    e=extra.get((r["work_id"],r["file"]),{})
    for k,v in e.items():
        if k not in ("work_id","file"): r[k]=v
idx={(r["work_id"],r["file"]): r for r in base}
F=np.load(os.path.join(ROOT,"hcsu","resnet18_multicrop.npy"))
K=list(csv.DictReader(open(os.path.join(ROOT,"hcsu","resnet18_multicrop_keys.csv"),encoding="utf-8-sig")))
rowid={(r["work_id"],r["file"]): int(r["row"]) for r in K}
HOGCK=[k for k in base[0] if k.startswith("h")]
def find(p):
    parts=p.replace("\\","/").split("/")
    for i,seg in enumerate(parts):
        if "-" in seg and len(seg.split("-"))==2: return parts[i], parts[i+1]
    return None,None
def load(fn):
    out=[]
    for r in csv.DictReader(open(os.path.join(ROOT,fn),encoding="utf-8-sig")):
        fo,f=find(r["path"])
        if not fo: continue
        k=(fo,f)
        if k in idx and k in rowid: out.append((r,idx[k],rowid[k]))
    return out
def auc(x,y):
    x=np.asarray(x,float); y=np.asarray(y,bool)
    pos,neg=x[y],x[~y]
    if len(pos)<5 or len(neg)<5: return float("nan")
    w=sum(1 for a in pos for b in neg if a>b)+0.5*sum(1 for a in pos for b in neg if a==b)
    return w/(len(pos)*len(neg))
def cv(X,y,groups,lam):
    p=np.zeros(len(y)); ok=np.ones(len(y),bool)
    for g in set(groups):
        te=groups==g; tr=~te
        if tr.sum()<25: ok[te]=False; continue
        if y[tr].sum()<5 or (1-y[tr]).sum()<5: ok[te]=False; continue
        Xtr=X[tr]; mu,sd=Xtr.mean(0),Xtr.std(0)+1e-9
        Z=(Xtr-mu)/sd
        a=np.linalg.solve(Z@Z.T+lam*np.eye(len(Z)), y[tr]-y[tr].mean())
        p[te]=(((X[te]-mu)/sd)@(Z.T@a))+y[tr].mean()
    return p,ok
SPECS=[("折转","axes_labels.csv","zhezhuan","方折",HOGCK),
       ("轻重","axes_labels.csv","qingzhong","厚重",["stroke_width","edge_roughness"]),
       ("连绵","axes_labels.csv","lianmian","连绵",["linking_ratio","component_gap","crossing_count","component_count","stroke_count"]),
       ("疏密","axes_labels6.csv","shumi","紧密",["looseness"]),
       ("藏露","axes_labels6.csv","canglou","藏锋",["tip_frac","tip_frac07","tip_min"]),
       ("字形","form_labels.csv","zixing",None,["ink_aspect"]),
       ("欹正","form_labels.csv","qizheng","欹侧",["slant_deg","gravity_y","width_ratio","angularity"]),
       ("收放","form_labels.csv","shoufang","外拓",["r_p95","outer_frac","r_cv"])]
SCRIPTS=("楷书","行书","草书","隶书","篆书")
print(f"{'轴':5s} " + "".join(f"{s:>16s}" for s in SCRIPTS))
print(f"{'':5s} " + "".join(f"{'n/正例 AUC':>16s}" for s in SCRIPTS))
summary={}
for name,fn,col,pos,feats in SPECS:
    data=[d for d in load(fn) if d[0][col] not in ("难辨","") and d[0][col]]
    cells=[]
    vals=[]
    for sc in SCRIPTS:
        sub=[d for d in data if d[1]["script"]==sc]
        if name=="字形":
            sub=[d for d in sub if d[0][col] in ("修长","扁平")]
            y=np.array([1.0 if d[0][col]=="扁平" else 0.0 for d in sub]) if sub else np.array([])
        else:
            y=np.array([1.0 if d[0][col]==pos else 0.0 for d in sub]) if sub else np.array([])
        if len(sub)<50 or (len(y) and (y.sum()<10 or (1-y).sum()<10)):
            cells.append("单类/样本少" if len(sub)<50 else "分布过偏")
            continue
        who=np.array([d[1]["calligrapher"] for d in sub])
        X=np.array([[float(d[1].get(c,0) or 0) for c in feats] for d in sub],float)
        p,o=cv(X,y,who,1.0)
        a=auc(p[o],y[o]>0.5)
        if np.isnan(a): cells.append("无法计算"); continue
        a=max(a,1-a); vals.append(a)
        cells.append(f"{len(sub)}/{int(y.sum())} {a:.2f}")
    summary[name]=float(np.mean(vals)) if vals else float("nan")
    print(f"{name:5s} " + "".join(f"{c:>16s}" for c in cells))
print("\n各轴可算格子的平均:", {k:(round(v,3) if not np.isnan(v) else "—") for k,v in summary.items()})
