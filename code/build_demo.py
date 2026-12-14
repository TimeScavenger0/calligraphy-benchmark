# -*- coding: utf-8 -*-
"""生成一个单文件 web demo：输入一个字，返回九轴分值与状态，并标出哪些词可跨书体用。

    python code/build_demo.py
输出 demo/index.html（数据内嵌，无需服务器，双击即可打开）。
"""
import csv, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
OUT = os.path.join(HERE, "..", "demo", "index.html")
AX = ["Turn", "Weight", "Linkage", "Density", "Exposure", "Tilt", "Spread", "Ending"]
CN = {"Turn": "折转", "Weight": "轻重", "Linkage": "连绵", "Density": "疏密",
      "Exposure": "藏露", "Tilt": "欹正", "Spread": "收放", "Ending": "收笔"}

ev = {r["axis"]: r for r in csv.DictReader(open(os.path.join(DATA, "eval_axes.csv"), encoding="utf-8-sig"))}
sc = {}
for r in csv.DictReader(open(os.path.join(DATA, "script_composition.csv"), encoding="utf-8-sig")):
    if r["version"] == "v10":
        sc[r["axis"]] = float(r["eta2"])

meta = {}
for a in AX:
    row = ev.get(CN[a])
    ws = float(row["within_script"]) if row and row["within_script"] else None
    delta = (float(row["loo_calligrapher"]) - float(row["loo_script"])) if row and row["within_script"] else None
    if ws is None:
        verdict, why = "retired", "不参与评估"
    elif ws >= .69 and delta is not None and delta <= .05:
        verdict, why = "knob", "可当跨书体旋钮"
    elif delta is not None and delta >= .15:
        verdict, why = "context", "只在已知书体内部可用"
    elif ws < .60:
        verdict, why = "avoid", "太弱，不建议当标签"
    else:
        verdict, why = "moderate", "介于两者之间"
    meta[a] = {"ws": ws, "delta": delta, "eta2": sc.get(CN[a]), "verdict": verdict, "why": why}

rows = []
for r in csv.DictReader(open(os.path.join(DATA, "predicted_scores_6818_v10.csv"), encoding="utf-8-sig")):
    d = {"c": r["file"].rsplit(".", 1)[0], "w": r["work_id"], "s": r["script"], "k": r["calligrapher"]}
    d["v"] = [round(float(r[CN[a]]), 3) for a in AX]
    d["st"] = [1 if r[CN[a] + "状态"] == "可用" else 0 for a in AX]
    rows.append(d)

data = {"axes": AX, "meta": meta, "rows": rows}
os.makedirs(os.path.dirname(OUT), exist_ok=True)

head = """<!doctype html>
<html lang="zh"><head><meta charset="utf-8"><title>CalligraphyBench: 哪些书法词算得出来</title>
<style>
 body{margin:0;font-family:"Microsoft YaHei",system-ui,sans-serif;background:#faf9f7;color:#222}
 header{padding:26px 32px 10px;border-bottom:1px solid #e5e1da}
 h1{margin:0 0 6px;font-size:22px}
 .sub{color:#777;font-size:13px;line-height:1.7;max-width:900px}
 .wrap{padding:22px 32px;max-width:1100px}
 input[type=text]{font-size:20px;padding:10px 14px;width:120px;text-align:center;border:1px solid #ccc;border-radius:6px}
 #hits{display:flex;flex-wrap:wrap;gap:6px;margin:14px 0}
 .hit{padding:4px 10px;border:1px solid #ddd;border-radius:14px;background:#fff;cursor:pointer;font-size:13px}
 .hit:hover{border-color:#0b5cad;color:#0b5cad}
 .card{background:#fff;border:1px solid #e5e1da;border-radius:10px;padding:18px 20px;margin-top:16px;display:none}
 .glyph{font-size:64px;line-height:1;margin-right:18px;float:left}
 .meta{color:#777;font-size:13px}
 .axis{margin:10px 0}
 .axis .name{display:inline-block;width:86px;font-size:14px}
 .bar{display:inline-block;width:260px;height:12px;background:#eee;border-radius:6px;vertical-align:middle;overflow:hidden}
 .bar i{display:block;height:100%;background:#0b5cad}
 .val{display:inline-block;width:52px;text-align:right;font-variant-numeric:tabular-nums;font-size:13px}
 .tag{display:inline-block;margin-left:10px;padding:2px 8px;border-radius:10px;font-size:12px}
 .knob{background:#e3f2e6;color:#1d6b33}.context{background:#fff3dc;color:#8a5a00}
 .avoid{background:#fde8e6;color:#9b2c20}.moderate{background:#eef1f6;color:#3a4a63}
 .und{background:#f1f1f1;color:#999}
 .legend{margin-top:26px;font-size:13px;color:#666;line-height:1.9}
 .legend b{color:#222}
</style></head><body>
<header><h1>CalligraphyBench：哪些书法词算得出来</h1>
<div class="sub">输入一个字，看九轴分值、模型给的状态，以及这个词能不能跨书体当条件用。
数据来自 6,818 个字的全库分值（MobileNetV3-small）；分值为正例概率，状态 = 置信度大于 0.2。</div></header>
<div class="wrap">
<input type="text" id="q" placeholder="输入一个字" autocomplete="off">
<div id="hits"></div>
<div class="card" id="card"><div class="glyph" id="g"></div><div class="meta" id="m"></div><div id="axes"></div></div>
<div class="legend" id="legend"></div>
</div>
<script>
const DATA = __DATA__;
const AX = DATA.axes, META = DATA.meta;
const LX = {knob:"可当旋钮", context:"仅书体内", avoid:"不建议", moderate:"中等", retired:"已退役"};
document.getElementById("legend").innerHTML =
  "<b>怎么读</b><br>" +
  "· 分值 = 该词的正例概率（>0.5 视为正例）；灰色“未定”表示模型自己没把握。<br>" +
  "· <span class='tag knob'>可当旋钮</span> 书体内 AUC ≥ .69 且书体依赖 Δ ≤ .05，可跨书体比较。<br>" +
  "· <span class='tag context'>仅书体内</span> Δ ≥ .15：离开已知书体就退化，只能在同一书体内比较。<br>" +
  "· <span class='tag avoid'>不建议</span> 书体内 AUC < .60，别当标签用。<br>" +
  "· η² 是书体解释的方差比例，越大说明这个分数越像在认书体。";
const q = document.getElementById("q");
function find(ch){
  const hits = DATA.rows.filter(r => r.c === ch).slice(0, 24);
  const box = document.getElementById("hits");
  box.innerHTML = "";
  if(!hits.length){ box.innerHTML = "<span class='sub'>没有这个字</span>"; return false; }
  hits.forEach((r,i) => {
    const el = document.createElement("span");
    el.className = "hit";
    el.textContent = r.w + " · " + r.s;
    el.onclick = () => show(r);
    box.appendChild(el);
  });
  show(hits[0]);
  return true;
}
function show(r){
  document.getElementById("card").style.display = "block";
  document.getElementById("g").textContent = r.c;
  document.getElementById("m").textContent = r.w + " · " + r.s + " · " + r.k;
  const box = document.getElementById("axes");
  box.innerHTML = "";
  AX.forEach((a, i) => {
    const m = META[a], p = r.v[i], ok = r.st[i];
    const row = document.createElement("div");
    row.className = "axis";
    row.innerHTML = "<span class='name'>" + a + "</span>" +
      "<span class='bar'><i style='width:" + Math.round(p*100) + "%'></i></span>" +
      "<span class='val'>" + p.toFixed(2) + "</span>" +
      "<span class='tag " + (ok ? m.verdict : "und") + "'>" + (ok ? LX[m.verdict] : "未定") + "</span>" +
      "<span class='meta'>　" + (m.eta2 !== null ? "η² " + m.eta2.toFixed(2) : "") + "</span>";
    box.appendChild(row);
  });
}
q.addEventListener("input", () => { const v = q.value.trim(); if(v) find(v[0]); });
</script></body></html>
"""
html = head.replace("__DATA__", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
open(OUT, "w", encoding="utf-8").write(html)
print("wrote", OUT, "%.1f MB" % (os.path.getsize(OUT) / 1e6))
