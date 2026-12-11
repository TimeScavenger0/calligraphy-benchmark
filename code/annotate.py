# -*- coding: utf-8 -*-
"""通用逐字盲标工具：一次只标一条轴，可给任意标注者用。

与旧版 label_axes.py 的区别：不写死三条轴、不写死输出文件，标注者与轮次都记在
输出里，方便后面算多人一致性。

    python code/annotate.py --plan data/expansion_plan.csv --rater A --out data/labels_raterA.csv
    python code/annotate.py --plan data/double_annot_plan.csv --rater B --out data/labels_raterB.csv --blind

按键：1 / 2 选两类，3 表示难辨，Backspace 退回上一张，Esc 退出（进度已保存）。
"""
import argparse, csv, os, sys
from datetime import datetime
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
ROOT = os.environ.get("HCSU_ROOT", r"D:\数据集")
IMG_ROOT = os.path.join(ROOT, "hcsu")
CARRIER = {"帖": "tie", "碑": "bei"}

VALUES = {
    "折转": ["方折", "圆转"],
    "轻重": ["厚重", "轻灵"],
    "连绵": ["连绵", "断笔"],
    "疏密": ["紧密", "疏朗"],
    "藏露": ["藏锋", "露锋"],
    "欹正": ["欹侧", "平正"],
    "收放": ["外拓", "内敛"],
    "收笔": ["出锋", "回锋"],
}


def load_plan(path):
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
    for r in rows:
        if r["axis"] not in VALUES:
            sys.exit("未知轴 %s" % r["axis"])
    return rows


def rowkey(r):
    """盲包条目没有 work_id/file，用 image 当键。"""
    return (r["axis"], r.get("work_id") or r.get("image", ""), r.get("file") or "")


def done_keys(path, rater):
    if not os.path.exists(path):
        return set()
    out = set()
    for r in csv.DictReader(open(path, encoding="utf-8-sig")):
        if r.get("rater") == rater:
            out.add((r["axis"], r.get("work_id") or r.get("image", ""), r.get("file") or ""))
    return out


def img_path(row, image_dir=None):
    if image_dir and row.get("image"):
        p = os.path.join(image_dir, row["image"])
        return p if os.path.exists(p) else None
    carrier = CARRIER.get(row.get("carrier", "帖"), "tie")
    p = os.path.join(IMG_ROOT, carrier, row["work_id"], row["file"])
    if os.path.exists(p):
        return p
    for c in ("tie", "bei"):
        q = os.path.join(IMG_ROOT, c, row["work_id"], row["file"])
        if os.path.exists(q):
            return q
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--rater", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--blind", action="store_true", help="不显示书家与书体")
    ap.add_argument("--dry-run", action="store_true", help="只打印前 5 条，不开窗口")
    ap.add_argument("--image-dir", default=None, help="盲标素材包的 images/ 目录")
    a = ap.parse_args()

    plan = load_plan(a.plan)
    done = done_keys(a.out, a.rater)
    todo = [r for r in plan if rowkey(r) not in done]
    print("计划 %d 条，%s 已完成 %d 条，待标 %d 条" % (len(plan), a.rater, len(plan) - len(todo), len(todo)))
    print("分布:", dict(Counter(r["axis"] for r in todo)))
    if a.dry_run:
        for r in todo[:5]:
            print("  ", r["axis"], r.get("work_id") or r.get("image"), img_path(r, a.image_dir))
        return
    if not todo:
        return

    import tkinter as tk
    from PIL import Image, ImageTk

    def save(row, value):
        new = not os.path.exists(a.out)
        with open(a.out, "a", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["rater", "axis", "work_id", "file", "image", "value", "ts"])
            w.writerow([a.rater, row["axis"], row.get("work_id", ""), row.get("file", ""),
                        row.get("image", ""), value, datetime.now().isoformat(timespec="seconds")])

    state = {"i": 0}
    m = tk.Tk()
    m.title("逐字盲标 · %s" % a.rater)
    m.geometry("820x760")
    m.configure(bg="#1e1e1e")
    top = tk.Label(m, fg="#cccccc", bg="#1e1e1e", font=("Microsoft YaHei", 11))
    top.pack(pady=(10, 4))
    cv = tk.Canvas(m, width=520, height=520, bg="#2b2b2b", highlightthickness=0)
    cv.pack(pady=6)
    bottom = tk.Label(m, fg="#ffcc66", bg="#1e1e1e", font=("Microsoft YaHei", 13))
    bottom.pack(pady=6)
    photo = {"img": None}

    def draw():
        if state["i"] >= len(todo):
            top.config(text="完成，共 %d 条，已写入 %s" % (len(todo), a.out))
            cv.delete("all"); bottom.config(text="")
            return
        r = todo[state["i"]]
        p = img_path(r, a.image_dir)
        top.config(text="第 %d / %d 条　轴：%s%s" % (
            state["i"] + 1, len(todo), r["axis"],
            "" if a.blind else "　%s · %s" % (r.get("calligrapher", ""), r.get("script", ""))))
        cv.delete("all")
        if not p:
            bottom.config(text="找不到图片：" + (r.get("image") or r.get("work_id", "") + "/" + r.get("file", "")))
            return
        im = Image.open(p).convert("L")
        im.thumbnail((500, 500))
        photo["img"] = ImageTk.PhotoImage(im)
        cv.create_image(260, 260, image=photo["img"])
        v = VALUES[r["axis"]]
        bottom.config(text="1 = %s　　2 = %s　　3 = 难辨" % (v[0], v[1]))

    def answer(val):
        if state["i"] >= len(todo):
            return
        save(todo[state["i"]], val)
        state["i"] += 1
        draw()

    def back(event=None):
        if state["i"] > 0:
            state["i"] -= 1
            draw()

    m.bind("1", lambda e: answer(VALUES[todo[state["i"]]["axis"]][0]) if state["i"] < len(todo) else None)
    m.bind("2", lambda e: answer(VALUES[todo[state["i"]]["axis"]][1]) if state["i"] < len(todo) else None)
    m.bind("3", lambda e: answer("难辨") if state["i"] < len(todo) else None)
    m.bind("<BackSpace>", back)
    m.bind("<Escape>", lambda e: m.destroy())
    draw()
    m.mainloop()
    print("退出。已写入", a.out)


if __name__ == "__main__":
    main()
