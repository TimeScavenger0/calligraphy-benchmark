# -*- coding: utf-8 -*-
"""公共设施：限速、下载（断点续传+代理）、二值化、连通域、笔画宽度"""
import io, os, ssl, time, json
import numpy as np
import urllib.request
import urllib.error
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
import config

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

class Limiter:
    def __init__(self, rate=None):
        self.rate = rate or config.RATE
        self.tokens, self.last = 1.0, time.monotonic()
    def wait(self):
        while True:
            now = time.monotonic()
            self.tokens = min(1.0, self.tokens + (now - self.last) * self.rate)
            self.last = now
            if self.tokens >= 1:
                self.tokens -= 1
                return
            time.sleep((1 - self.tokens) / self.rate)

LIM = Limiter()

def _opener():
    handlers = [urllib.request.HTTPSHandler(context=CTX)]
    if config.PROXY:
        handlers.insert(0, urllib.request.ProxyHandler(
            {"http": config.PROXY, "https": config.PROXY}))
    return urllib.request.build_opener(*handlers)

def http_get(url, binary=False, headers=None, retries=3, timeout=60):
    hdr = {"User-Agent": config.UA}
    if headers:
        hdr.update(headers)
    for i in range(retries):
        LIM.wait()
        try:
            req = urllib.request.Request(url, headers=hdr)
            with _opener().open(req, timeout=timeout) as r:
                raw = r.read()
                return raw if binary else json.loads(raw)
        except Exception as e:
            if i == retries - 1:
                print(f"   GET 失败 {type(e).__name__} {url[:70]}")
                return None
            time.sleep(2 ** i)
    return None

def remote_size(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": config.UA}, method="HEAD")
        with _opener().open(req, timeout=30) as r:
            n = int(r.headers.get("Content-Length") or 0)
            return n or None
    except Exception:
        return None

def download(url, dst, retries=5):
    """断点续传下载，按远端长度校验完整性。返回 True/False。"""
    total = remote_size(url)
    for i in range(retries):
        have = os.path.getsize(dst) if os.path.exists(dst) else 0
        if total and have == total:
            return True
        if total and have > total:
            print(f"   本地 {have} > 远端 {total}，重置")
            try:
                os.remove(dst)
            except OSError:
                pass
            have = 0
        hdr = {"User-Agent": config.UA}
        if have > 0:
            hdr["Range"] = f"bytes={have}-"
        try:
            req = urllib.request.Request(url, headers=hdr)
            with _opener().open(req, timeout=60) as r:
                mode = "ab" if have > 0 and r.status == 206 else "wb"
                if mode == "wb":
                    have = 0
                with open(dst, mode) as f:
                    while True:
                        chunk = r.read(1 << 20)
                        if not chunk:
                            break
                        f.write(chunk)
            got = os.path.getsize(dst)
            if total is None:
                return got > 1_000_000
            if got == total:
                return True
            print(f"   不完整 {got}/{total}，续传")
        except urllib.error.HTTPError as e:
            if e.code == 416:
                try:
                    os.remove(dst)
                except OSError:
                    pass
                continue
            if e.code == 404:
                return False
            print(f"   下载重试 {i} HTTP {e.code}")
            time.sleep(3)
        except Exception as e:
            print(f"   下载重试 {i} {type(e).__name__} {str(e)[:60]}")
            time.sleep(5)
    if total is None:
        return os.path.exists(dst) and os.path.getsize(dst) > 1_000_000
    return os.path.exists(dst) and os.path.getsize(dst) == total

def load_gray(path):
    return np.asarray(Image.open(path).convert("L"))

def to_ink(gray):
    """返回 (ink01, polarity)。polarity=1 白底黑字，-1 黑底白字（拓本）。"""
    g = gray.astype(np.float32)
    dark = np.median(g) < 120
    gg = 255.0 - g if dark else g
    paper = np.percentile(gg, 92)
    lo = np.percentile(gg, 2)
    ink = np.clip((paper - gg) / max(paper - lo, 1e-6), 0, 1)
    return ink, (-1 if dark else 1)

def otsu01(ink):
    g = (ink * 255).astype(np.uint8)
    hist, _ = np.histogram(g, bins=256, range=(0, 255))
    hist = hist.astype(float)
    total = hist.sum()
    if total == 0:
        return 0.5
    p = hist / total
    omega = np.cumsum(p)
    mu = np.cumsum(p * np.arange(256))
    mu_t = mu[-1]
    denom = omega * (1 - omega)
    denom[denom == 0] = 1e-9
    return int(np.nanargmax((mu_t * omega - mu) ** 2 / denom)) / 255.0

def binarize(gray, floor=0.25):
    """单字级二值化：全局阈值。裁剪后的底色已基本均匀，这条口径最稳。"""
    ink, pol = to_ink(gray)
    return ink > max(otsu01(ink), floor), pol

def binarize_page(gray, floor=0.25):
    """整页级二值化：闭运算估底色。窗口按笔画宽度定，必须宽于笔画。"""
    ink, pol = to_ink(gray)
    m0 = ink > max(otsu01(ink), floor)
    if not config.CLOSING_BG:
        return m0, pol
    from scipy import ndimage as ndi
    sw0 = stroke_width(m0)
    k = max(9, int(2.6 * max(sw0, 2.0)) | 1)
    g = gray.astype(np.float32)
    bg = ndi.grey_closing(g, size=(k, k))
    d = np.clip(bg - g, 0, None)
    if d.max() <= 0:
        return m0, pol
    d = d / d.max()
    m = d > max(otsu01(d), floor)
    return (m if m.mean() < m0.mean() else m0), pol

def stroke_width(mask):
    """用距离变换的脊线估计笔画宽度（像素）。"""
    from scipy import ndimage as ndi
    if mask.sum() < 30:
        return 0.0
    dt = ndi.distance_transform_edt(mask)
    mx = ndi.maximum_filter(dt, size=3)
    ridge = mask & (np.abs(dt - mx) < 1e-6) & (dt > 1)
    vals = dt[ridge]
    if vals.size == 0:
        vals = dt[mask]
    return float(2.0 * np.median(vals))

def components(mask, min_area=200):
    """连通域，返回 [(slice_y, slice_x, area)]"""
    from scipy import ndimage as ndi
    lab, n = ndi.label(mask)
    if n == 0:
        return []
    areas = ndi.sum(mask, lab, range(1, n + 1))
    slices = ndi.find_objects(lab)
    out = []
    for a, sl in zip(areas, slices):
        if sl is None or a < min_area:
            continue
        out.append((sl[0], sl[1], int(a)))
    return out

def dilate(mask, k):
    from scipy import ndimage as ndi
    if k <= 0:
        return mask
    return ndi.binary_dilation(mask, iterations=k)

def save_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
