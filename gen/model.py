# -*- coding: utf-8 -*-
"""条件 VAE：身份（字符）+ 属性向量 -> 字形。

输入边长必须能被 16 整除（4 次 stride-2 池化）。默认 128。
"""
import torch
import torch.nn as nn

NAX = 8


def conv(i, o, k=4, s=2, p=1):
    return nn.Sequential(nn.Conv2d(i, o, k, s, p), nn.GroupNorm(8, o), nn.SiLU())


def deconv(i, o, k=4, s=2, p=1):
    return nn.Sequential(nn.ConvTranspose2d(i, o, k, s, p), nn.GroupNorm(8, o), nn.SiLU())


class CVAE(nn.Module):
    def __init__(self, n_char, size=128, ch=32, emb=32, z=64):
        super().__init__()
        s = size // 16
        self.z = z
        self.emb_e = nn.Embedding(n_char, emb)
        self.emb_d = nn.Embedding(n_char, emb)
        d = ch
        self.enc = nn.Sequential(conv(1, d), conv(d, d * 2), conv(d * 2, d * 4), conv(d * 4, d * 4))
        self.fc = nn.Linear(d * 4 * s * s + emb + NAX, z * 2)
        self.fc_d = nn.Linear(z + emb + NAX, d * 4 * s * s)
        self.s = s
        self.ch4 = d * 4
        self.dec = nn.Sequential(deconv(d * 4, d * 4), deconv(d * 4, d * 2),
                                 deconv(d * 2, d), deconv(d, d), nn.Conv2d(d, 1, 1))

    def encode(self, x, cid, a):
        h = self.enc(x).flatten(1)
        mu, lv = self.fc(torch.cat([h, self.emb_e(cid), a], dim=1)).chunk(2, dim=1)
        return mu, lv

    def decode(self, z, cid, a):
        h = self.fc_d(torch.cat([z, self.emb_d(cid), a], dim=1)).view(-1, self.ch4, self.s, self.s)
        return self.dec(h)

    def forward(self, x, cid, a):
        mu, lv = self.encode(x, cid, a)
        z = mu + torch.randn_like(mu) * (0.5 * lv).exp()
        return self.decode(z, cid, a), mu, lv

    @torch.no_grad()
    def sample(self, cid, a):
        return self.decode(torch.randn(cid.shape[0], self.z, device=cid.device), cid, a)
