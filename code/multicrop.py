
# -*- coding: utf-8 -*-
"""局部裁块特征：3×3 网格裁 144×144，逐块过 ResNet，取均值与最大值池化。"""
import os, csv, time
import numpy as np
import torch
from torchvision import models, transforms
from PIL import Image

torch.set_num_threads(max(1, os.cpu_count() or 4))
ROOT=os.environ.get("HCSU_ROOT", r"D:\数据集")
rows=list(csv.DictReader(open(os.path.join(ROOT,"hcsu","all_features.csv"),encoding="utf-8-sig")))
print("样本", len(rows), flush=True)
t0=time.time()
m=models.resnet18(weights=models.ResNet18_Weights.DEFAULT)
m.fc=torch.nn.Identity(); m.eval()
DEV="cuda" if torch.cuda.is_available() else "cpu"
m=m.to(DEV)
print(f"模型就绪 {time.time()-t0:.0f}s  设备 {DEV}", flush=True)
tf=transforms.Compose([transforms.Grayscale(num_output_channels=3),
    transforms.Resize((224,224)), transforms.ToTensor(),
    transforms.Normalize([0.485,0.456,0.406],[0.229,0.224,0.225])])
CS, STRIDE = 144, 56
POS=[0,STRIDE,2*STRIDE]
feats=[]; keys=[]
with torch.no_grad():
    for i,r in enumerate(rows):
        p=None
        for sub in ("tie","bei"):
            q=os.path.join(ROOT,"hcsu",sub,r["work_id"],r["file"])
            if os.path.exists(q): p=q; break
        if not p: continue
        try:
            im=Image.open(p).convert("L")
        except Exception:
            continue
        W,H=im.size
        cs=min(CS,min(W,H)); st=(min(W,H)-cs)//2 if min(W,H)<CS+2*STRIDE else STRIDE
        pos=[0,st,2*st] if 2*st+cs<=min(W,H) else [0,(min(W,H)-cs)//2,min(W,H)-cs]
        batch=[]
        for yy in pos:
            for xx in pos:
                batch.append(tf(im.crop((xx,yy,xx+cs,yy+cs))))
        B=torch.stack(batch).to(DEV)               # 9 x 3 x 224 x 224
        v=m(B).cpu().numpy()                       # 9 x 512
        full=m(tf(im).unsqueeze(0).to(DEV)).squeeze(0).cpu().numpy()
        feats.append(np.concatenate([v.mean(0), v.max(0), full]))
        keys.append((r["work_id"], r["file"]))
        if (i+1)%500==0: print(f"  {i+1}  {time.time()-t0:.0f}s", flush=True)
F=np.array(feats)
print("特征", F.shape, f"用时 {time.time()-t0:.0f}s", flush=True)
np.save(os.path.join(ROOT,"hcsu","resnet18_multicrop.npy"), F)
with open(os.path.join(ROOT,"hcsu","resnet18_multicrop_keys.csv"),"w",encoding="utf-8-sig",newline="") as f:
    w=csv.writer(f); w.writerow(["row","work_id","file"])
    for i,(a,b) in enumerate(keys): w.writerow([i,a,b])
print("已保存", flush=True)
