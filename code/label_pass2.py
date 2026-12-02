# -*- coding: utf-8 -*-
r"""扩量第二轮：疏密 / 藏露 / 收笔。

按键: 1 紧密   2 疏朗   3 难辨
      4 藏锋   5 露锋   6 难辨
      7 回锋   8 出锋   9 难辨
"""
import argparse, csv, os
from datetime import datetime
import tkinter as tk
from PIL import Image, ImageTk

AXES = [("疏密", ["紧密", "疏朗", "难辨"], {"1":0, "2":1, "3":2}),
        ("藏露", ["藏锋", "露锋", "难辨"], {"4":0, "5":1, "6":2}),
        ("收笔", ["回锋", "出锋", "难辨"], {"7":0, "8":1, "9":2})]

class App:
    def __init__(self, master, sample, labels):
        self.m = master; self.labels = labels
        master.title("扩量标注 · 疏密 藏露 收笔"); master.geometry("1060x860"); master.configure(bg="#1e1e1e")
        self.rows = list(csv.DictReader(open(sample, encoding="utf-8-sig")))
        done = {}
        if os.path.exists(labels):
            for r in csv.DictReader(open(labels, encoding="utf-8-sig")): done[r["order"]] = r
        self.done = done
        self.pending = [r for r in self.rows if r["order"] not in done]
        self.i = 0; self.photo = None; self.ans = {}
        self.info = tk.Label(master, text="", fg="#cccccc", bg="#1e1e1e", font=("Consolas", 10))
        self.info.pack(pady=(8, 2))
        tk.Label(master, text="① 笔画间留白多少   ② 起笔端尖还是钝   ③ 收笔端收尖还是收钝",
                 fg="#ffcc66", bg="#1e1e1e", font=("Microsoft YaHei", 11)).pack(pady=(0, 4))
        self.cv = tk.Canvas(master, width=1000, height=540, bg="#2b2b2b", highlightthickness=0)
        self.cv.pack()
        row = tk.Frame(master, bg="#1e1e1e"); row.pack(pady=6)
        self.vals = []
        for name, opts, _ in AXES:
            f = tk.Frame(row, bg="#1e1e1e"); f.pack(side="left", padx=24)
            tk.Label(f, text=name, fg="#888", bg="#1e1e1e", font=("Microsoft YaHei", 10)).pack()
            v = tk.Label(f, text="—", fg="#ffcc66", bg="#1e1e1e", font=("Microsoft YaHei", 14))
            v.pack(); self.vals.append((v, opts))
        tk.Label(master, text="1 紧密  2 疏朗  3 难辨     4 藏锋  5 露锋  6 难辨     7 回锋  8 出锋  9 难辨",
                 fg="#888888", bg="#1e1e1e", font=("Microsoft YaHei", 10)).pack(pady=2)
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
        self.info.config(text=f'{self.i+1}/{len(self.pending)}')
        try:
            im = Image.open(r["path"]).convert("L")
        except Exception:
            self.i += 1; return self.show()
        w, h = im.size; s = min(960/w, 520/h, 3.0)
        im = im.resize((max(1,int(w*s)), max(1,int(h*s))), Image.LANCZOS)
        self.photo = ImageTk.PhotoImage(im)
        self.cv.create_image(500, 270, image=self.photo)
        self.stat()

    def stat(self):
        self.st.config(text=f"已标 {len(self.done)}/{len(self.rows)}")

    def key(self, e):
        if e.keysym == "Escape": self.m.destroy(); return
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
        ch = e.char
        for k, (name, opts, km) in enumerate(AXES):
            if ch in km:
                self.ans[name] = opts[km[ch]]
                self.vals[k][0].config(text=opts[km[ch]])
                break
        if len(self.ans) == len(AXES): self.save()

    def save(self):
        r = self.pending[self.i]
        new = not os.path.exists(self.labels)
        with open(self.labels, "a", encoding="utf-8-sig" if new else "utf-8", newline="") as f:
            w = csv.writer(f)
            if new: w.writerow(["order","path","shumi","canglou","shoubi","ts"])
            w.writerow([r["order"], r["path"], self.ans["疏密"], self.ans["藏露"], self.ans["收笔"],
                        datetime.now().isoformat(timespec="seconds")])
        self.done[r["order"]] = True; self.i += 1; self.show()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", required=True)
    ap.add_argument("--labels", required=True)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    root = tk.Tk(); app = App(root, a.sample, a.labels)
    if a.selftest:
        root.update(); print("selftest ok, pending:", len(app.pending)); root.after(200, root.destroy)
    root.mainloop()

if __name__ == "__main__":
    main()
