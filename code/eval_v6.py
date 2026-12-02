
import os, csv
import numpy as np
ROOT=r"D:\数据集"
base=list(csv.DictReader(open(os.path.join(ROOT,"hcsu","all_features.csv"),encoding="utf-8-sig")))
F=np.load(os.path.join(ROOT,"hcsu","resnet18_all.npy"))
keys=list(csv.DictReader(open(os.path.join(ROOT,"hcsu","resnet18_all_keys.csv"),encoding="utf-8-sig")))
rowid={(r["work_id"],r["file"]): int(r["row"]) for r in keys}
smp={r["order"]: r for r in csv.DictReader(open(os.path.join(ROOT,"axes_sample.csv"),encoding="utf-8-sig"))}
l3={r["order"]: r for r in csv.DictReader(open(os.path.join(ROOT,"axes_labels.csv"),encoding="utf-8-sig"))}
l6={r["order"]: r for r in csv.DictReader(open(os.path.join(ROOT,"axes_labels6.csv"),encoding="utf-8-sig"))}
lf={r["order"]: r for r in csv.DictReader(open(os.path.join(ROOT,"form_labels.csv"),encoding="utf-8-sig"))}
MAP={"折转":("zhezhuan",{"方折":1,"圆转":-1},l3),"轻重":("qingzhong",{"厚重":1,"轻灵":-1},l3),
     "连绵":("lianmian",{"连绵":1,"断笔":-1},l3),"疏密":("shumi",{"紧密":1,"疏朗":-1},l6),
     "顿挫":("duncuo",{"顿挫明显":1,"平滑":-1},l6),"藏露":("canglou",{"藏锋":1,"露锋":-1},l6),
     "字形":("zixing",{"修长":-1,"方整":0,"扁平":1},lf),"欹正":("qizheng",{"平正":-1,"欹侧":1},lf),
     "收放":("shoufang",{"内敛":-1,"外拓":1},lf)}
AX=list(MAP)
K=[];Y=[];WHO=[];SCR=[]
for o in smp:
    v=[];ok=True
    for n in AX:
        c,mp,src=MAP[n]; r=src.get(o)
        if not r or r.get(c) not in mp: ok=False;break
        v.append(mp[r[c]])
    if not ok: continue
    s=smp[o]; k=(os.path.basename(os.path.dirname(s["path"])), os.path.basename(s["path"]))
    if k not in rowid: continue
    K.append(rowid[k]); Y.append(v); WHO.append(s["who"]); SCR.append(s["script"])
Y=np.array(Y,float); WHO=np.array(WHO); SCR=np.array(SCR)
X=F[K]
def auc(x,y):
    x=np.asarray(x,float); y=np.asarray(y,bool); pos,neg=x[y],x[~y]
    if len(pos)<1 or len(neg)<1: return float("nan")
    from scipy.stats import rankdata
    r=rankdata(x); n1=y.sum(); n0=len(y)-n1
    return (r[y].sum()-n1*(n1+1)/2)/(n1*n0)
DIRECT={"字形":"ink_aspect","疏密":"looseness"}
col={r["work_id"]+"|"+r["file"]: r for r in base}
LEARN=[a for a in AX if a not in DIRECT]
jidx=[AX.index(a) for a in LEARN]; Yl=Y[:,jidx]
def run(groups,lam=30.0):
    P=np.zeros_like(Yl); ok=np.ones(len(Y),bool)
    for g in set(groups):
        te=groups==g; tr=~te
        if tr.sum()<40: ok[te]=False; continue
        Xtr=X[tr]; mu,sd=Xtr.mean(0),Xtr.std(0)+1e-9; Z=(Xtr-mu)/sd
        A=np.linalg.solve(Z@Z.T+lam*np.eye(len(Z)), Yl[tr]-Yl[tr].mean(0))
        P[te]=(((X[te]-mu)/sd)@(Z.T@A))+Yl[tr].mean(0)
    return P,ok
P1,o1=run(WHO); P2,o2=run(SCR)
print(f"{'轴':5s} {'v6留一书家':>10s} {'v6留一书体':>10s}   {'旧版(手工)':>10s}")
OLD={"折转":0.724,"轻重":0.872,"连绵":0.814,"疏密":0.785,"顿挫":0.674,"藏露":0.696,"字形":0.99,"欹正":0.728,"收放":0.762}
vals=[]
for a in AX:
    if a in DIRECT:
        j=None
    else:
        j=LEARN.index(a)
    if a=="字形":
        cols=[col[base[i]["work_id"]+"|"+base[i]["file"]]["ink_aspect"] for i in K]
        y=Y[:,AX.index(a)]
        s1=s2=auc(cols,y>0)
    elif a=="疏密":
        cols=[col[base[i]["work_id"]+"|"+base[i]["file"]]["looseness"] for i in K]
        y=Y[:,AX.index(a)]
        s1=s2=auc(cols,y>0)
    else:
        y=Yl[:,j]
        s1=auc(P1[o1][:,j],y[o1]>0); s2=auc(P2[o2][:,j],y[o2]>0)
    vals.append(max(s1,1-s1) if not np.isnan(s1) else np.nan)
    print(f"{a:5s} {s1:10.3f} {s2:10.3f}   {OLD[a]:10.3f}")
print(f"\n均值 {np.nanmean(vals):.3f}   （旧版 {np.mean(list(OLD.values())):.3f}）")
