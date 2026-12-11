# -*- coding: utf-8 -*-
"""把标注任务打成四个可传递的包。

包 1 / 2：扩量，各 200 条，原班两人各拿一包（互不重叠，按轴与书体分层对半切）。
包 3 / 4：一致性，同一批 120 条，两位新标注者各拿一包（内容相同、互不知情）。

每个包自成一体：images/ + plan.csv + annotate.py + run.bat + 说明.txt。
组织者另存 keys/<包名>.csv，用于把 0001.png 这类改名映射回 work_id/file。

    python code/make_annotation_packs.py
"""
import csv, os, shutil, zipfile
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
DIST = os.path.join(ROOT, "dist")
KEYS = os.path.join(ROOT, "dist", "_keys")
HCSU = os.environ.get("HCSU_ROOT", r"D:\数据集")
IMG_ROOT = os.path.join(HCSU, "hcsu")

NOTE = """【任务说明】

你好！这是一个逐字判断书法用笔的任务，一张图只需判断一个属性，约 5 秒一张。

一、怎么开始
   双击 run.bat（需要这台电脑装了 Python 和 Pillow；没装就先装 Python，然后 pip install pillow）。

二、怎么判断
   这一包里有八条轴的字，窗口下方会把当前这张的两个选项写出来：

     折转   1 方折   2 圆转
     轻重   1 厚重   2 轻灵
     连绵   1 连绵   2 断笔
     疏密   1 紧密   2 疏朗
     藏露   1 藏锋   2 露锋
     欹正   1 欹侧   2 平正
     收放   1 外拓   2 内敛
     收笔   1 出锋   2 回锋

   按 1 取前一个，按 2 取后一个，按 3 表示这张判不了（不要勉强选）。
   判完自动跳到下一张。按 Backspace 可以退回上一张改；按 Esc 退出，进度已经存好了，
   下次双击 run.bat 会接着标剩下的。

三、要求（很重要）
   1. 只看图，不要猜这是谁写的、哪个朝代的——这个任务本身就是判断"只看这一笔"。
   2. 不要上网搜这个字的样子，也不要去问别人。
   3. 累了就停，隔一天接着标没关系。
   4. 判断标准以你手上的《书法笔法属性标注规范》为准；没有的话按直觉判，拿不准就按 3。

四、标完之后
   把 result_XXXX.csv 这个文件发回来即可，不要改文件内容，也不要删图。

五、关于隐私
   这些图只用于本项研究，不对外发布。
"""


NOTE_RELIABILITY = """【这是一项信度研究，请先读这段】

我们想知道：同一份判断标准，交到不同人手里，能不能得出同样的结论。所以你的每一票都是
独立证据——没有"标准答案"可以对照，也不需要猜别人会怎么选。

你手里这批图，之前已经有人标过；但你看不到他们的答案，也不应该去看。
请务必独立完成：

  · 不要和任何人讨论这些图；
  · 不要问另一位参与标注的人（他手里是同一批图的另一个包）；
  · 不要上网查这个字、这件碑帖，或查书写者是谁。

一旦互相交流，这批数据就作废了，之前所有人的功夫都白费。这一点比标得"准"更重要。

【怎么开始】

   双击 run.bat（需要这台电脑装了 Python 和 Pillow；没装的话先装 Python，再 pip install pillow）。

【每张判哪一对，看窗口下方】

   这一包里有八条轴的字，窗口下方会把当前这张的两个选项写出来：

     折转   1 方折   2 圆转
     轻重   1 厚重   2 轻灵
     连绵   1 连绵   2 断笔
     疏密   1 紧密   2 疏朗
     藏露   1 藏锋   2 露锋
     欹正   1 欹侧   2 平正
     收放   1 外拓   2 内敛
     收笔   1 出锋   2 回锋

   按 1 取前一个，按 2 取后一个，按 3 表示这张判不了。

   判完自动跳下一张。Backspace 退回上一张；Esc 退出，进度已保存，下次双击接着标。

【判不准怎么办】

   按 3。这不是失败——"这个词在某些字上判不了"，恰好是我们要测的东西之一。
   但别滥用：如果只是字复杂、看得费劲，还是给出你的判断；
   只有当你确实说不出这一笔是出锋还是回锋、再看也说不清，才按 3。

【图片为什么叫 0001.png】

   故意改名、故意不显示书家与朝代。这个任务只判这一笔的写法，不管它是谁写的。
   看到了书家名，人会被"这是王羲之"带偏，结论就不干净了。

【时间】

   120 张，大约 15 到 20 分钟。可以分几次标，进度不会丢。
   建议一次不超过 40 张：疲劳会让判断系统地变粗，比标得慢更伤数据。

【标完之后】

   把 result_C.csv（或 result_D.csv，看你包里是哪个）原样发回，不要改内容、不要删图。
   如果中途换了电脑，把已经生成的 result 文件一起带过去，程序会接着往下标。

【隐私】

   这些图只用于本项研究，不对外发布；结果文件里只有编号和你的判断，没有别的信息。
"""


GUIDE = """# 快速上手：从解压到交回

整个流程只有四步：解压 → 装 Python（一次）→ 双击 run.bat → 把 result 文件发回。

## 0. 先看一眼工作量

- 扩量包（编号 A / B）：约 200 张，20 到 30 分钟。
- 一致性包（编号 C / D）：120 张，15 到 20 分钟。

都可以分几次做，进度不会丢。

## 1. 解压

右键压缩包 → 解压到当前文件夹（Windows 11 叫「全部解压缩」）。

**不要直接在压缩包里双击 run.bat**，那样程序找不到图片。

解压完打开文件夹，应该看到五个东西平铺在一起：

    images/      图片
    plan.csv     清单
    annotate.py  程序
    run.bat      启动用
    说明.txt     判断规则（先读这个）

## 2. 装 Python（整台电脑只需一次）

如果这台电脑已经装过 Python，跳到第 3 步。

1. 打开 python.org，下载 Windows 版安装包。
2. 安装第一屏**一定要勾上 "Add python.exe to PATH"**，再点 Install Now。
3. 装完按 Win+R，输入 cmd 回车，在黑窗口里打：

       pip install pillow

   回车，等它跑完。

如果提示 pip 不认识，改打：

    python -m pip install pillow

## 3. 开始标注

双击 run.bat。会同时出现两个窗口：一个黑底命令行窗口（别关，它在后台）、一个标注窗口。

标注窗口从上到下是：第几张 / 共几张、当前判哪条轴、图片、当前这张的两个选项。

## 4. 按键

    1      选第一个选项
    2      选第二个选项
    3      这张判不了
    Backspace   退回上一张重判
    Esc         退出（进度自动保存）

窗口下方写着当前这张的两个选项具体是什么（比如"1 = 厚重  2 = 轻灵"），
八条轴各自对应哪两项，见 说明.txt 里的对照表。

## 5. 中途停下

按 Esc，或直接关窗口都行，已经标好的不会丢。

下次回到同一个文件夹再双击 run.bat，会自动跳过标过的，接着标剩下的。

## 6. 标完之后

文件夹里会多出一个 result_你的编号.csv。

把这个文件原样发回就行：不要改名、不要用 Excel 打开再保存、不要删图。

## 7. 常见问题

**黑窗口一闪就没了。**
没装 Python，或者装的时候没勾 "Add python.exe to PATH"。重装一次，勾上。

**提示 No module named PIL。**
回到命令行打 pip install pillow。

**窗口出来了，但图片是空的或者红叉。**
解压不完整。把整个压缩包重新解压一次，不要在压缩包里直接运行。

**说明.txt 打开是乱码。**
用浏览器或 VS Code 打开；或者记事本里"另存为"，编码选 UTF-8。

**标错了想改。**
刚按错：立刻按 Backspace 退回重判。
已经退出后发现错：把 result_你的编号.csv 删掉，重新双击 run.bat 从头标（十几分钟），
或者标完直接告诉我哪几条要改，我来处理。

**换电脑继续。**
把整个文件夹（包含已生成的 result 文件）拷过去，双击 run.bat 就会接着标。

## 8. 请不要做的事

- 不要改 plan.csv，不要改图片文件名。
- 不要把自己的包转给别人，也不要去看别人的包。
- 一致性包（C / D）尤其注意：不要与另一位参与者交流，否则这批数据作废。
"""


def find_img(wid, fil):
    for c in ("tie", "bei"):
        p = os.path.join(IMG_ROOT, c, wid, fil)
        if os.path.exists(p):
            return p
    return None


def build_pack(name, items, rater, note):
    d = os.path.join(DIST, name)
    if os.path.isdir(d):
        shutil.rmtree(d)
    imgd = os.path.join(d, "images")
    os.makedirs(imgd, exist_ok=True)
    plan, key, miss = [], [], 0
    for i, r in enumerate(items, 1):
        src = find_img(r["work_id"], r["file"])
        if not src:
            miss += 1
            continue
        img = "%04d.png" % i
        shutil.copyfile(src, os.path.join(imgd, img))
        plan.append({"order": i, "axis": r["axis"], "image": img})
        key.append({"order": i, "axis": r["axis"], "image": img,
                    "work_id": r["work_id"], "file": r["file"],
                    "script": r.get("script", ""), "calligrapher": r.get("calligrapher", "")})
    with open(os.path.join(d, "plan.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["order", "axis", "image"]); w.writeheader(); w.writerows(plan)
    shutil.copyfile(os.path.join(HERE, "annotate.py"), os.path.join(d, "annotate.py"))
    with open(os.path.join(d, "run.bat"), "w", encoding="utf-8") as f:
        f.write("@echo off\r\nchcp 65001 >nul\r\n"
                "python annotate.py --plan plan.csv --image-dir images --rater %s --out result_%s.csv --blind\r\n"
                "if errorlevel 1 (echo. & echo 运行失败：请确认已安装 Python 与 Pillow（pip install pillow）)\r\n"
                "pause\r\n" % (rater, rater))
    with open(os.path.join(d, "说明.txt"), "w", encoding="utf-8") as f:
        f.write(note)
    with open(os.path.join(d, "快速上手.md"), "w", encoding="utf-8") as f:
        f.write(GUIDE)
    os.makedirs(KEYS, exist_ok=True)
    with open(os.path.join(KEYS, name + ".csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["order", "axis", "image", "work_id", "file", "script", "calligrapher"])
        w.writeheader(); w.writerows(key)
    zpath = os.path.join(DIST, name + ".zip")
    if os.path.exists(zpath):
        os.remove(zpath)
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for base, _, files in os.walk(d):
            for fn in files:
                p = os.path.join(base, fn)
                z.write(p, os.path.relpath(p, d))
    print("%-12s %3d 条  %5.1f MB  -> %s" % (name, len(plan), os.path.getsize(zpath) / 1e6, zpath))
    return len(plan), miss


def split_half(items):
    """按轴+书体分层，交替分配，保证两半成分接近。"""
    buckets = defaultdict(list)
    for r in items:
        buckets[(r["axis"], r.get("script", ""))].append(r)
    a, b = [], []
    for k in sorted(buckets):
        for i, r in enumerate(buckets[k]):
            (a if i % 2 == 0 else b).append(r)
    return a, b


def main():
    exp = list(csv.DictReader(open(os.path.join(DATA, "expansion_plan.csv"), encoding="utf-8-sig")))
    dbl = list(csv.DictReader(open(os.path.join(DATA, "double_annot_plan.csv"), encoding="utf-8-sig")))
    hier = {(r["work_id"], r["file"]): r for r in
            csv.DictReader(open(os.path.join(DATA, "full_library_hierarchy.csv"), encoding="utf-8-sig"))}
    for r in exp:
        h = hier.get((r["work_id"], r["file"]), {})
        r.setdefault("script", h.get("script", ""))
        r["script"] = r.get("script") or h.get("script", "")
        r["calligrapher"] = r.get("calligrapher") or h.get("calligrapher", "")
    # 扩量：对半切
    e1, e2 = split_half(exp)
    build_pack("P1_扩量_A", e1, "A", NOTE)
    build_pack("P2_扩量_B", e2, "B", NOTE)
    # 一致性：同一批，两个包
    build_pack("P3_一致性_C", dbl, "C", NOTE_RELIABILITY)
    build_pack("P4_一致性_D", dbl, "D", NOTE_RELIABILITY)
    print("\n包都在 %s，密钥在 %s" % (DIST, KEYS))
    print("扩量两包合计 %d 条，一致性两包含同一批 %d 条（这是设计如此）。" % (len(e1) + len(e2), len(dbl)))


if __name__ == "__main__":
    main()
