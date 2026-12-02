# -*- coding: utf-8 -*-
r"""结体四轴标注：字形、中宫、欹正、收放。

按键: 1 方整  2 修长  3 扁平  4 难辨
      5 紧收  6 宽展  7 难辨
      8 平正  9 欹侧  0 难辨
      q 内敛  w 外拓  e 难辨
"""
import argparse, csv, os
from datetime import datetime
import tkinter as tk
from PIL import Image, ImageTk

ROOT = r"D:\数据集"
SAMPLE = os.path.join(ROOT, "axes_sample.csv")
LABELS = os.path.join(ROOT, "form_labels.csv")

AXES = [("字形", ["方整", "修长", "扁平", "难辨"], {"1":0,"2":1,"3":2,"4":3}),
        ("中宫", ["紧收", "宽展", "难辨"], {"5":0,"6":1,"7":2}),
        ("欹正", ["平正", "欹侧", "难辨"], {"8":0,"9":1,"0":2}),
        ("收放", ["内敛", "外拓", "难辨"], {"q":0,"w":1,"e":2})]

class App:
    def __init__(self, master, sample, labels, blind=True):
        self.m = master; self.labels = labels; self.blind = blind
        master.title("结体四轴标注 · 字形 中宫 欹正 收放"); master.geometry("1060x880"); master.configure(bg="#1e1e1e")
        self.rows = list(csv.DictReader(open(sample, encoding="utf-8-sig")))
        done = {}
        if os.path.exists(labels):
            for r in csv.DictReader(open(labels, encoding="utf-8-sig")):
                done[r["order"]] = r
        self.done = done
        self.pending = [r for r in self.rows if r["order"] not in done]
        self.i = 0; self.photo = None; self.ans = {}
        self.info = tk.Label(master, text="", fg="#cccccc", bg="#1e1e1e", font=("Consolas", 10))
        self.info.pack(pady=(8, 2))
        self.cv = tk.Canvas(master, width=1000, height=540, bg="#2b2b2b", highlightthickness=0)
        self.cv.pack()
        row = tk.Frame(master, bg="#1e1e1e"); row.pack(pady=6)
        self.vals = []
        for name, opts, _ in AXES:
            f = tk.Frame(row, bg="#1e1e1e"); f.pack(side="left", padx=18)
            tk.Label(f, text=name, fg="#888", bg="#1e1e1e", font=("Microsoft YaHei", 10)).pack()
            v = tk.Label(f, text="—", fg="#ffcc66", bg="#1e1e1e", font=("Microsoft YaHei", 13))
            v.pack(); self.vals.append((v, opts))
        tk.Label(master, text="1 方整  2 修长  3 扁平  4 难辨    5 紧收  6 宽展  7 难辨    8 平正  9 欹侧  0 难辨    q 内敛  w 外拓  e 难辨",
                 fg="#888888", bg="#1e1e1e", font=("Microsoft YaHei", 9)).pack(pady=2)
        self.st = tk.Label(master, text="", fg="#66cc66", bg="#1e1e1e", font=("Microsoft YaHei", 10))
        self.st.pack(pady=(0, 6))
        master.bind("<Key>", self.key)
        self.show()

    def show(self):
        self.cv.delete("all"); self.ans = {}
        for v, _ in self.vals: v.config(text="—")
        if self.i >= len(self.pending):
            self.cv.create_text(500, 270, text="标完了，按 Esc 退出", fill="#fff", font=("Microsoft YaHei", 22))
            self.info.config(text=""); self.stat(); return
        r = self.pending[self.i]
        self.info.config(text=(f'{self.i+1}/{len(self.pending)}' if getattr(self,"blind",False) else f'{self.i+1}/{len(self.pending)}   {r["script"]} / {r["who"]}'))
        try:
            im = Image.open(r["path"]).convert("L")
        except Exception:
            self.i += 1; return self.show()
        w, h = im.size
        s = min(960 / w, 520 / h, 3.0)
        im = im.resize((max(1, int(w*s)), max(1, int(h*s))), Image.LANCZOS)
        self.photo = ImageTk.PhotoImage(im)
        self.cv.create_image(500, 270, image=self.photo)
        self.stat()

    def stat(self):
        self.st.config(text=f"已标 {len(self.done)}/{len(self.rows)}")

    def key(self, e):
        if e.keysym in ("Escape",): self.m.destroy(); return
        if e.keysym == "BackSpace":
            if self.i > 0:
                self.i -= 1
                last = self.pending[self.i]
                lines = open(self.labels, encoding="utf-8-sig").read().splitlines()
                if len(lines) > 1:
                    open(self.labels, "w", encoding="utf-8-sig", newline="").write("\n".join(lines[:-1]) + "\n")
                self.done.pop(last["order"], None)
                self.show()
            return
        ch = e.char.lower()
        for k, (name, opts, keymap) in enumerate(AXES):
            if ch in keymap:
                self.ans[name] = opts[keymap[ch]]
                self.vals[k][0].config(text=opts[keymap[ch]])
                break
        if len(self.ans) == len(AXES):
            self.save()

    def save(self):
        r = self.pending[self.i]
        new = not os.path.exists(self.labels)
        with open(self.labels, "a", encoding="utf-8-sig" if new else "utf-8", newline="") as f:
            w = csv.writer(f)
            if new: w.writerow(["order","path","zixing","zhonggong","qizheng","shoufang","ts"])
            w.writerow([r["order"], r["path"], self.ans["字形"], self.ans["中宫"],
                        self.ans["欹正"], self.ans["收放"], datetime.now().isoformat(timespec="seconds")])
        self.done[r["order"]] = True
        self.i += 1
        self.show()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", default=SAMPLE)
    ap.add_argument("--labels", default=LABELS)
    ap.add_argument("--blind", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    root = tk.Tk(); app = App(root, a.sample, a.labels, blind=a.blind)
    if a.selftest:
        root.update(); print("selftest ok, pending:", len(app.pending)); root.after(200, root.destroy)
    root.mainloop()

if __name__ == "__main__":
    main()
