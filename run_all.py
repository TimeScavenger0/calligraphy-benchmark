# -*- coding: utf-8 -*-
"""复现入口。

三级流水线，后一级依赖前一级的产物。默认只跑评估——它只需要 numpy 和
三个随发布附带的派生文件，几秒钟就能重出表 1。

    python run_all.py check                 # 看还缺什么
    python run_all.py eval                  # 复现表 1 与全库分值（约 5 秒）
    python run_all.py codebook              # 由 labels_master 重新生成 data/codebook.json
    python run_all.py features --src DIR    # 重算 20 个几何特征（可选）
    python run_all.py multicrop             # 重算 1536 维裁块特征（需 torch，CPU 约 20 分钟）

环境变量：
    HCSU_ROOT      HCSU 语料根目录（默认读当前目录下的 hcsu/）
    DERIVED_DIR    派生特征目录（默认 $HCSU_ROOT/hcsu）
"""
import argparse, filecmp, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
CODE = os.path.join(HERE, "code")
OUT = os.path.join(HERE, "repro_out")

HCSU_ROOT = os.environ.get("HCSU_ROOT") or os.path.join(HERE, "hcsu")
DERIVED = os.environ.get("DERIVED_DIR") or os.path.join(HCSU_ROOT, "hcsu")

LABELS = ["axes_labels.csv", "axes_labels6.csv", "form_labels.csv", "end_axis_346.csv"]
DERIVED_FILES = {
    "all_features.csv": "20 个几何特征 + 512 维 HOG + HCSU 元数据，评估时取书家/书体列",
    "resnet18_multicrop.npy": "1536 维裁块特征矩阵（6818 x 1536）",
    "resnet18_multicrop_keys.csv": "特征矩阵的行号到 (work_id, file) 的映射",
}


def have(p):
    return os.path.exists(p)


def cmd_check(_a):
    ok = True
    print("标注文件（随仓库附带）：")
    for f in LABELS:
        p = os.path.join(DATA, f)
        print("  [%s] %s" % ("ok" if have(p) else "缺失", f))
        ok &= have(p)
    print("\n派生特征（随发布附带，或由 features / multicrop 重新生成）：")
    for f, why in DERIVED_FILES.items():
        p = os.path.join(DERIVED, f)
        print("  [%s] %s" % ("ok" if have(p) else "缺失", f))
        if not have(p):
            print("         %s" % why)
            ok = False
    print("\n原始图像（只有重新计算特征时才需要）：")
    for sub in ("tie", "bei"):
        p = os.path.join(DERIVED, sub)
        print("  [%s] %s" % ("ok" if have(p) else "缺失", p))
    print("\n派生目录：%s" % DERIVED)
    if not ok:
        print("\n评估阶段的前提是派生特征齐全。缺失的可以在发布归档里下载，")
        print("或因缺图无法重算——原始语料需自行从 HCSU 获取（CC BY-NC 4.0）。")
    return 0 if ok else 1


def cmd_eval(_a):
    """在 labels_master 上重算三协议评估，与已发布的 eval_axes.csv 逐字节比对。"""
    if not have(os.path.join(DATA, "labels_master.csv")):
        sys.exit("缺标注主表 data/labels_master.csv")
    for f in DERIVED_FILES:
        if not have(os.path.join(DERIVED, f)):
            sys.exit("缺派生文件 %s（见 python run_all.py check）" % os.path.join(DERIVED, f))
    os.makedirs(OUT, exist_ok=True)
    shutil.copyfile(os.path.join(DATA, "labels_master.csv"), os.path.join(OUT, "labels_master.csv"))
    env = dict(os.environ, HCSU_ROOT=HCSU_ROOT, DERIVED_DIR=DERIVED, DATA_DIR=OUT,
               PYTHONIOENCODING="utf-8")
    print("跑评估（输入 %s）…\n" % DERIVED, flush=True)
    r = subprocess.run([sys.executable, os.path.join(CODE, "eval_axes.py")], env=env)
    if r.returncode != 0:
        sys.exit("评估失败，退出码 %d" % r.returncode)
    print()
    a, b = os.path.join(DATA, "eval_axes.csv"), os.path.join(OUT, "eval_axes.csv")
    same = have(a) and have(b) and filecmp.cmp(a, b, shallow=False)
    print("  %-20s %s" % ("eval_axes.csv", "与发布版本逐字节一致" if same else "与发布版本不同，请看 " + b))
    return 0


def cmd_codebook(_a):
    return subprocess.run([sys.executable, os.path.join(CODE, "build_codebook.py")],
                          env=dict(os.environ, PYTHONIOENCODING="utf-8")).returncode


def cmd_features(a):
    if not a.src:
        sys.exit("需要 --src 指向解压后的 HCSU 目录（含 tie/ 与 bei/）")
    out = a.out or os.path.join(HCSU_ROOT, "hcsu", "geometric.csv")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    print("这一步产出 20 个几何特征。注意：它不等于评估所需的 all_features.csv——")
    print("后者另有 512 维 HOG 与 HCSU 元数据列，未随本仓库提供拼接脚本，")
    print("请直接用发布归档里的 all_features.csv。\n")
    return subprocess.run([sys.executable, os.path.join(CODE, "features.py"),
                           "--src", a.src, "--out", out]).returncode


def cmd_multicrop(_a):
    env = dict(os.environ, HCSU_ROOT=HCSU_ROOT, PYTHONIOENCODING="utf-8")
    return subprocess.run([sys.executable, os.path.join(CODE, "multicrop.py")], env=env).returncode


def main():
    ap = argparse.ArgumentParser(description="CalligraphyBench 复现入口")
    sub = ap.add_subparsers(dest="stage", required=True)
    sub.add_parser("check").set_defaults(fn=cmd_check)
    sub.add_parser("eval").set_defaults(fn=cmd_eval)
    p = sub.add_parser("features"); p.add_argument("--src"); p.add_argument("--out")
    p.set_defaults(fn=cmd_features)
    sub.add_parser("multicrop").set_defaults(fn=cmd_multicrop)
    sub.add_parser("codebook").set_defaults(fn=cmd_codebook)
    a = ap.parse_args()
    sys.exit(a.fn(a) or 0)


if __name__ == "__main__":
    main()
