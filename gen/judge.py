# -*- coding: utf-8 -*-
"""属性判别器：在真实裁片上训练，给生成的图打分（评测用，不参与生成）。

    python gen/judge.py --cache gen/cache --out gen/judge.pt
"""
import argparse, os
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

AX = ["Turn", "Weight", "Linkage", "Density", "Exposure", "Tilt", "Spread", "Ending"]


class Judge(nn.Module):
    def __init__(self, n_out=8, size=128, ch=32):
        super().__init__()
        s = size // 16
        def c(i, o): return nn.Sequential(nn.Conv2d(i, o, 4, 2, 1), nn.GroupNorm(8, o), nn.SiLU())
        self.net = nn.Sequential(c(1, ch), c(ch, ch * 2), c(ch * 2, ch * 4), c(ch * 4, ch * 4))
        self.head = nn.Linear(ch * 4 * s * s, n_out)

    def forward(self, x):
        return self.head(self.net(x).flatten(1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default="gen/cache")
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--bs", type=int, default=64)
    ap.add_argument("--out", default="gen/judge.pt")
    ap.add_argument("--smoke", action="store_true")
    a = ap.parse_args()

    img = np.load(os.path.join(a.cache, "img.npy")).astype(np.float32) / 255.0
    attr = np.load(os.path.join(a.cache, "attr.npy"))
    spl = np.load(os.path.join(a.cache, "meta.npy"), allow_pickle=True)[3]
    tr = np.where((spl == "train") & (attr >= 0).any(1))[0]
    va = np.where((spl == "val") & (attr >= 0).any(1))[0]
    if a.smoke:
        tr = tr[:300]; va = va[:60]; a.epochs = 2
    size = img.shape[-1]
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    net = Judge(size=size).to(dev); opt = torch.optim.AdamW(net.parameters(), 2e-4)
    X = torch.from_numpy(img).unsqueeze(1); A = torch.from_numpy(attr)
    print("设备 %s | 训练 %d / 验证 %d | 尺寸 %d" % (dev, len(tr), len(va), size))

    def run(idx, train=True):
        net.train(train); tot = 0; n = 0
        for i in range(0, len(idx), a.bs):
            b = idx[i:i + a.bs]
            x = X[b].to(dev); y = A[b].to(dev); m = (y >= 0).float()
            logit = net(x)
            loss = (F.binary_cross_entropy_with_logits(logit, torch.clamp(y, 0, 1), reduction="none") * m).sum() / m.sum()
            if train:
                opt.zero_grad(); loss.backward(); opt.step()
            tot += loss.item() * len(b); n += len(b)
        return tot / max(1, n)

    for ep in range(a.epochs):
        print("epoch %2d train %.4f val %.4f" % (ep + 1, run(tr, True), run(va, False)))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    torch.save({"net": net.state_dict(), "size": size}, a.out)
    print("saved", a.out)


if __name__ == "__main__":
    main()
