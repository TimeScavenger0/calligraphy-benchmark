# -*- coding: utf-8 -*-
"""转向实验：同一字符、同一随机种子，只改一个属性条件，看生成结果是否朝那个方向变。

    python gen/eval.py --ckpt gen/ckpt.pt --judge gen/judge.pt
"""
import argparse, os
import numpy as np
import torch
from model import CVAE
from judge import Judge

AX = ["Turn", "Weight", "Linkage", "Density", "Exposure", "Tilt", "Spread", "Ending"]
KNOB = {"Weight", "Density", "Spread"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default="gen/cache")
    ap.add_argument("--ckpt", default="gen/ckpt.pt")
    ap.add_argument("--judge", default="gen/judge.pt")
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--seeds", type=int, default=3)
    a = ap.parse_args()

    dev = "cuda" if torch.cuda.is_available() else "cpu"
    ck = torch.load(a.ckpt, map_location=dev)
    chars = ck["chars"]; size = ck["size"]; cidx = {c: i for i, c in enumerate(chars)}
    net = CVAE(len(chars), size=size).to(dev); net.load_state_dict(ck["net"]); net.eval()
    jk = torch.load(a.judge, map_location=dev)
    judge = Judge(size=jk["size"]).to(dev); judge.load_state_dict(jk["net"]); judge.eval()

    img = np.load(os.path.join(a.cache, "img.npy")).astype(np.float32) / 255.0
    attr = np.load(os.path.join(a.cache, "attr.npy"))
    meta = np.load(os.path.join(a.cache, "meta.npy"), allow_pickle=True)
    chs, cals, scr, spl = meta
    te = [i for i in np.where(spl == "test_unseen")[0][:a.n] if chs[i] in cidx]
    print("测试字符 %d（留出书家）| 设备 %s" % (len(te), dev))

    ci = torch.tensor([cidx[chs[i]] for i in te], device=dev)
    base = torch.tensor([[v if v >= 0 else 0.5 for v in attr[i]] for i in te], device=dev)

    def judge_scores(imgs):
        out = []
        with torch.no_grad():
            for k in range(0, len(imgs), 64):
                out.append(torch.sigmoid(judge(imgs[k:k + 64])))
        return torch.cat(out)

    print("%-9s %8s %9s %6s" % ("axis", "delta", "success", "role"))
    for j, ax in enumerate(AX):
        ds = []
        for seed in range(a.seeds):
            torch.manual_seed(1000 + seed)
            lo = base.clone(); hi = base.clone()
            lo[:, j] = 0.0; hi[:, j] = 1.0
            with torch.no_grad():
                g_lo = torch.sigmoid(net.sample(ci, lo)); g_hi = torch.sigmoid(net.sample(ci, hi))
            s_lo = judge_scores(g_lo)[:, j]; s_hi = judge_scores(g_hi)[:, j]
            ds.append(s_hi - s_lo)
        d = torch.cat(ds)
        print("%-9s %+8.4f %8.1f%% %6s" % (ax, d.mean().item(), 100 * (d > 0).float().mean().item(),
              "knob" if ax in KNOB else ""))
    torch.manual_seed(7)
    flat = torch.full_like(base, 0.5)
    with torch.no_grad():
        g1 = torch.sigmoid(net.sample(ci, flat)); g2 = torch.sigmoid(net.sample(ci, flat))
        s1, s2 = judge_scores(g1), judge_scores(g2)
    print("\ncontrol (same condition, two seeds):", ["%s %+.3f" % (AX[j], (s2[:, j] - s1[:, j]).mean().item()) for j in range(8)])


if __name__ == "__main__":
    main()
