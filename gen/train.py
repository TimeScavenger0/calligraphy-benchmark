# -*- coding: utf-8 -*-
"""训练条件 VAE。

    python gen/train.py --cache gen/cache --epochs 40 --bs 64
"""
import argparse, os, time
import numpy as np
import torch
import torch.nn.functional as F
from model import CVAE


def load(cache):
    img = np.load(os.path.join(cache, "img.npy")).astype(np.float32) / 255.0
    attr = np.load(os.path.join(cache, "attr.npy"))
    meta = np.load(os.path.join(cache, "meta.npy"), allow_pickle=True)
    chs, cals, scr, spl = meta
    chars = sorted(set(chs)); cidx = {c: i for i, c in enumerate(chars)}
    cid = np.array([cidx[c] for c in chs])
    return img, attr, cid, np.array(cals), np.array(spl), chars


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default="gen/cache")
    ap.add_argument("--epochs", type=int, default=40)
    ap.add_argument("--bs", type=int, default=64)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--beta", type=float, default=0.5)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--out", default="gen/ckpt.pt")
    a = ap.parse_args()

    img, attr, cid, cals, spl, chars = load(a.cache)
    tr = np.where(spl == "train")[0]; va = np.where(spl == "val")[0]
    if a.smoke:
        tr = tr[:300]; va = va[:60]; a.epochs = 2
    size = img.shape[-1]
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    print("设备 %s | 训练 %d / 验证 %d | 字符 %d | 尺寸 %d" % (dev, len(tr), len(va), len(chars), size))

    net = CVAE(len(chars), size=size).to(dev)
    opt = torch.optim.AdamW(net.parameters(), lr=a.lr)
    X = torch.from_numpy(img).unsqueeze(1); A = torch.from_numpy(attr); C = torch.from_numpy(cid)

    def batch(idx):
        x = X[idx].to(dev); a_ = A[idx].to(dev); c = C[idx].to(dev)
        a_in = torch.where(a_ >= 0, a_, torch.full_like(a_, 0.5))
        return x, a_in, c

    for ep in range(a.epochs):
        net.train(); perm = np.random.permutation(tr); t0 = time.time(); tot = 0
        for i in range(0, len(perm), a.bs):
            idx = perm[i:i + a.bs]
            x, a_in, c = batch(idx)
            rec, mu, lv = net(x, c, a_in)
            loss = F.binary_cross_entropy_with_logits(rec, x) \
                   + a.beta * (-0.5 * (1 + lv - mu.pow(2) - lv.exp()).mean())
            opt.zero_grad(); loss.backward(); opt.step(); tot += loss.item() * len(idx)
        net.eval(); v = 0
        with torch.no_grad():
            for i in range(0, len(va), 256):
                x, a_in, c = batch(va[i:i + 256])
                rec, _, _ = net(x, c, a_in)
                v += F.mse_loss(torch.sigmoid(rec), x, reduction="sum").item()
        print("epoch %2d  train %.4f  val_mse %.5f  %.1fs" % (ep + 1, tot / len(perm), v / max(1, len(va)), time.time() - t0))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    torch.save({"net": net.state_dict(), "chars": chars, "size": size}, a.out)
    print("saved", a.out)


if __name__ == "__main__":
    main()
