# -*- coding: utf-8 -*-
"""全局配置。所有路径和网络参数集中在这里，环境变量可覆盖。"""
import os

ROOT = os.environ.get("CALLI_ROOT", r"D:\数据集")

# 代理：留空表示直连；Clash Verge 默认 http://127.0.0.1:7897
PROXY = os.environ.get("CALLI_PROXY", "")

# 请求频率：每秒最多几次
RATE = float(os.environ.get("CALLI_RATE", "1.0"))

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

# 裁字参数
MAX_SIDE = 4000          # 检测时的长边上限
MIN_SIDE = 200           # 检测时的短边下限
ADAPTIVE_BINARIZE = False
CLOSING_BG = True          # 用闭运算估底色，处理扇面/绢本/旧纸
MIN_STROKE_PX = 3.5      # 笔画低于此值判为碎片（扇面等小字样本会到 5-6px）
MIN_INK = 0.03           # 墨量下限
MAX_INK = 0.85           # 墨量上限（超过说明是背景或满黑）
BOX_MARGIN_LO = 0.40     # 框尺寸相对中位数的下界
BOX_MARGIN_HI = 2.50     # 上界
MAX_CROPS_PER_WORK = 60
SAVE_MAX_SIDE = 2048     # 存盘时单字的最大边长；太低会把笔画细节压没

def paths():
    return {
        "root": ROOT,
        "cleveland": os.path.join(ROOT, "cleveland"),
        "met": os.path.join(ROOT, "met"),
        "chars": os.path.join(ROOT, "chars"),
        "tmp": os.path.join(ROOT, "_tmp"),
    }

def ensure_dirs():
    for p in paths().values():
        os.makedirs(p, exist_ok=True)
