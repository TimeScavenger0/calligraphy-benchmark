
# -*- coding: utf-8 -*-
import os, csv
import numpy as np
ROOT=r"D:\数据集"
base=list(csv.DictReader(open(os.path.join(ROOT,"hcsu","all_features.csv"),encoding="utf-8-sig")))
F=np.load(os.path.join(ROOT,"hcsu","resnet18_multicrop.npy"))
K=list(csv.DictReader(open(os.path.join(ROOT,"hcsu","resnet18_multicrop_keys.csv"),encoding="utf-8-sig")))
rowid={(r["work_id"],r["file"]): int(r["row"]) for r in K}
order=sorted(rowid.items(), key=lambda kv: kv[1])
F_aligned=F[[v for _,v in order]]
KPC=32
mu=F_aligned.mean(0); sd=F_aligned.std(0)+1e-9
Z=(F_aligned-mu)/sd
C=Z.T@Z/len(Z); w,V=np.linalg.eigh(C)
Vk=V[:, ::-1][:, :KPC]; P=Z@Vk
print(f"PCA {KPC} 维，累计解释方差 {100*(w[::-1][:KPC].sum()/w.sum()):.1f}%")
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
        if k in rowid: out.append((r,rowid[k]))
    return out
def auc(x,yy):
    x=np.asarray(x,float); yy=np.asarray(yy,bool)
    pos_,neg_=x[yy],x[~yy]
    if len(pos_)<5 or len(neg_)<5: return np.nan
    w_=sum(1 for aa in pos_ for bb in neg_ if aa>bb)+0.5*sum(1 for aa in pos_ for bb in neg_ if aa==bb)
    return w_/(len(pos_)*len(neg_))
def cv(X,y,groups,lam=1.0,min_tr=40):
    p=np.zeros(len(y)); ok=np.ones(len(y),bool)
    for g in set(groups):
        te=groups==g; tr=~te
        if tr.sum()<min_tr: ok[te]=False; continue
        if y[tr].sum()<8 or (1-y[tr]).sum()<8: ok[te]=False; continue
        a=np.linalg.solve(X[tr].T@X[tr]+lam*np.eye(X.shape[1]), X[tr].T@(y[tr]-y[tr].mean()))
        p[te]=X[te]@a+y[tr].mean()
    return p,ok
AX=[("折转","axes_labels.csv","zhezhuan","方折"),("轻重","axes_labels.csv","qingzhong","厚重"),
    ("连绵","axes_labels.csv","lianmian","连绵"),("疏密","axes_labels6.csv","shumi","紧密"),
    ("藏露","axes_labels6.csv","canglou","藏锋"),("欹正","form_labels.csv","qizheng","欹侧"),
    ("收放","form_labels.csv","shoufang","外拓")]
out={}; evals=[]
for name,fn,col,pos in AX:
    data=[d for d in load(fn) if d[0][col] not in ("难辨","")]
    y=np.array([1.0 if d[0][col]==pos else 0.0 for d in data])
    rows=[d[1] for d in data]
    Xp=P[rows]
    A=np.linalg.solve(Xp.T@Xp+1.0*np.eye(KPC), Xp.T@(y-y.mean()))
    out[name]=P@A+y.mean()
    who=np.array([base[i]["calligrapher"] for i in rows]); scr=np.array([base[i]["script"] for i in rows])
    p1,o1=cv(Xp,y,who); p2,o2=cv(Xp,y,scr)
    a1=auc(p1[o1],y[o1]>0.5); a2=auc(p2[o2],y[o2]>0.5)
    a1=max(a1,1-a1); a2=max(a2,1-a2)
    vals=[]
    for sc in ("楷书","行书","草书","隶书","篆书"):
        m=scr==sc
        if m.sum()<50: continue
        yy=y[m]
        if yy.sum()<10 or (1-yy).sum()<10: continue
        pp,oo=cv(Xp[m],yy,who[m],min_tr=25)
        a=auc(pp[oo],yy[oo]>0.5)
        if not np.isnan(a): vals.append(max(a,1-a))
    wmean=float(np.mean(vals)) if vals else np.nan
    evals.append((name,len(y),a1,a2,wmean))
    print(f"  {name}: n={len(y)} 书家{a1:.3f} 书体{a2:.3f} 书体内{wmean:.3f}")
asp=np.array([float(base[i].get("ink_aspect",0) or 0) for i in range(len(base))])
out["字形"]=(asp-asp.mean())/(asp.std()+1e-9)
names=["折转","轻重","连绵","疏密","藏露","欹正","收放","字形"]
with open(os.path.join(ROOT,"hcsu","style_scores_v7.csv"),"w",encoding="utf-8-sig",newline="") as f:
    w=csv.writer(f); w.writerow(["work_id","file","calligrapher","script","carrier","dynasty","quality"]+names)
    for i,r in enumerate(base):
        w.writerow([r["work_id"],r["file"],r["calligrapher"],r["script"],r["carrier"],r["dynasty"],r["quality"]]+
                   [round(float(out[n][i]),4) for n in names])
with open(os.path.join(ROOT,"hcsu","v7_eval.csv"),"w",encoding="utf-8-sig",newline="") as f:
    w=csv.writer(f); w.writerow(["axis","n","loo_calligrapher","loo_script","within_script"])
    for e in evals: w.writerow([e[0],e[1],round(e[2],3),round(e[3],3),round(e[4],3) if not np.isnan(e[4]) else ""])
print("-> style_scores_v7.csv / v7_eval.csv")
