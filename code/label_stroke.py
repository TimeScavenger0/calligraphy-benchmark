# -*- coding: utf-8 -*-
r"""笔画级标注：点选特色笔画，再选它突出在哪。

操作：
  鼠标点笔画  选中（也可按数字键 1-9）
  1 长  2 粗  3 细  4 出锋  5 方折    -> 选中后按这些键
  0 无特色笔画   9 难辨
  空格 清除选择     Esc 退出     Backspace 上一张

每标注一条自动保存并进入下一张。
"""
import argparse, csv, json, os, sys
from datetime import datetime
import tkinter as tk
from PIL import Image, ImageTk

AXES = [("长", "明显长于同类笔画"), ("粗", "明显粗于本字其余笔"), ("细", "明显细于本字其余笔"),
        ("出锋", "末端收成尖"), ("方折", "转折处硬拐")]
COLORS = ["#d62728", "#1f77b4", "#2ca02c", "#ff7f0e", "#9467bd",
          "#8c564b", "#e377c2", "#17becf", "#bcbd22", "#7f7f7f"]

class App:
    def __init__(self, master, cache_path, labels, canvas=560):
        self.m = master
        master.title("笔画级标注 · 特色笔画")
        master.geometry("1180x900"); master.configure(bg="#1e1e1e")
        self.cache = json.load(open(cache_path, encoding="utf-8"))
        self.labels = labels
        done = {}
        if os.path.exists(labels):
            for r in csv.DictReader(open(labels, encoding="utf-8-sig")):
                done[r["order"]] = r
        self.done = done
        self.pending = [c for c in self.cache if c["order"] not in done]
        self.i = 0; self.sel = None; self.img = None; self.scale = 1.0
        self.off = (0, 0); self.photo = None

        self.info = tk.Label(master, text="", fg="#ccc", bg="#1e1e1e", font=("Consolas", 10))
        self.info.pack(pady=(8, 2))
        tk.Label(master, text="点一下这条笔画，再按 1 长 / 2 粗 / 3 细 / 4 出锋 / 5 方折；没特色按 0",
                 fg="#ffcc66", bg="#1e1e1e", font=("Microsoft YaHei", 11)).pack(pady=(0, 4))
        self.cv = tk.Canvas(master, width=760, height=630, bg="#2b2b2b", highlightthickness=0)
        self.cv.pack()
        self.cv.bind("<Button-1>", self.click)
        self.panel = tk.Label(master, text="", fg="#9fd", bg="#1e1e1e",
                              font=("Microsoft YaHei", 10), justify="left", anchor="w")
        self.panel.pack(fill="x", padx=14, pady=4)
        self.st = tk.Label(master, text="", fg="#66cc66", bg="#1e1e1e", font=("Microsoft YaHei", 10))
        self.st.pack(pady=(0, 4))
        master.bind("<Key>", self.key)
        self.show()

    def show(self):
        self.cv.delete("all"); self.sel = None
        if self.i >= len(self.pending):
            self.cv.create_text(380, 300, text="标完了，按 Esc 退出", fill="#fff",
                                font=("Microsoft YaHei", 22))
            self.info.config(text=""); self.stat(); return
        c = self.pending[self.i]
        self.cur = c
        ch = os.path.splitext(os.path.basename(c["path"]))[0]
        self.info.config(text=f'{self.i+1}/{len(self.pending)}    {ch}    {len(c["strokes"])} 笔')
        try:
            im = Image.open(c["path"]).convert("L")
        except Exception:
            self.i += 1; return self.show()
        W, H = im.size
        self.scale = min(720/W, 600/H, 3.0)
        im2 = im.resize((max(1,int(W*self.scale)), max(1,int(H*self.scale))), Image.LANCZOS)
        self.photo = ImageTk.PhotoImage(im2)
        self.off = (380 - im2.width//2, 315 - im2.height//2)
        self.cv.create_image(*self.off, image=self.photo, anchor="nw")
        for s in c["strokes"]:
            pts = [(self.off[0]+x*self.scale, self.off[1]+y*self.scale) for y, x in s["pts"]]
            col = COLORS[(s["no"]-1) % len(COLORS)]
            self.cv.create_line(*[v for p in pts for v in p], fill=col, width=2,
                                tags=("stroke", f"s{s['no']}"))
            mx, my = pts[len(pts)//2]
            self.cv.create_text(mx, my-9, text=str(s["no"]), fill=col,
                                font=("Microsoft YaHei", 9, "bold"), tags=("num", f"s{s['no']}"))
        self.panel.config(text="  ".join(f"{s['no']}{self._type(s)}" for s in c["strokes"][:8]))
        self.stat()

    def _type(self, s):
        a = s["angle"] % 180
        if s["L"] < s["w"]*1.6: return "点"
        if a < 25 or a > 155: return "横"
        if 65 <= a <= 115: return "竖"
        if 115 < a <= 155: return "撇"
        if 25 <= a < 65: return "捺"
        return "斜"

    def stat(self):
        self.st.config(text=f"已标 {len(self.done)}/{len(self.cache)}")

    def click(self, e):
        if self.i >= len(self.pending): return
        best = None; bd = 1e9
        for s in self.cur["strokes"]:
            for y, x in s["pts"][::2]:
                px, py = self.off[0]+x*self.scale, self.off[1]+y*self.scale
                d = (px-e.x)**2 + (py-e.y)**2
                if d < bd: bd = d; best = s["no"]
        if best is not None and bd < 900:
            self.sel = best
            self.cv.itemconfig("num", font=("Microsoft YaHei", 9))
            for it in self.cv.find_withtag(f"s{best}"):
                if self.cv.type(it) == "text":
                    self.cv.itemconfig(it, font=("Microsoft YaHei", 13, "bold"))
            self.panel.config(text=f"已选第 {best} 笔（{self._type(self.cur['strokes'][best-1])}）  → 按 1-5 选突出在哪")

    def key(self, e):
        if e.keysym == "Escape": self.m.destroy(); return
        if e.keysym == "BackSpace":
            if self.i > 0:
                self.i -= 1
                last = self.pending[self.i]
                lines = open(self.labels, encoding="utf-8-sig").read().splitlines()
                if len(lines) > 1:
                    open(self.labels, "w", encoding="utf-8-sig", newline="").write("\n".join(lines[:-1])+"\n")
                self.done.pop(last["order"], None)
                self.show()
            return
        if e.char.isdigit():
            n = int(e.char)
            if n == 0:
                self.save(None, "无特色")
            elif n == 9:
                self.save(None, "难辨")
            elif 1 <= n <= 5 and self.sel:
                self.save(self.sel, AXES[n-1][0])
            elif 1 <= n <= 9 and not self.sel:
                self.sel = n
                self.panel.config(text=f"已选第 {n} 笔  → 按 1-5 选突出在哪")

    def save(self, stroke_no, attr):
        c = self.cur
        new = not os.path.exists(self.labels)
        with open(self.labels, "a", encoding="utf-8-sig" if new else "utf-8", newline="") as f:
            w = csv.writer(f)
            if new: w.writerow(["order","path","stroke_no","stroke_type","attr","n_strokes","ts"])
            stype = ""
            if stroke_no:
                s = c["strokes"][stroke_no-1]
                stype = self._type(s)
            w.writerow([c["order"], c["path"], stroke_no or "", stype, attr, len(c["strokes"]),
                        datetime.now().isoformat(timespec="seconds")])
        self.done[c["order"]] = True
        self.i += 1
        self.show()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True)
    ap.add_argument("--labels", required=True)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    root = tk.Tk(); app = App(root, a.cache, a.labels)
    if a.selftest:
        root.update(); print("selftest ok, pending:", len(app.pending),
                             "strokes in first:", len(app.pending[0]["strokes"]))
        root.after(200, root.destroy)
    root.mainloop()

if __name__ == "__main__":
    main()
