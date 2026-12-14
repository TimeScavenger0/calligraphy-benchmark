# -*- coding: utf-8 -*-
"""生成静态榜单页 leaderboard/index.html（读 leaderboard/results/*.json）。"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
RES = os.path.join(ROOT, "leaderboard", "results")
AX = ["Turn", "Weight", "Linkage", "Density", "Exposure", "Tilt", "Spread", "Ending"]
CN = {"Turn": "折转", "Weight": "轻重", "Linkage": "连绵", "Density": "疏密",
      "Exposure": "藏露", "Tilt": "欹正", "Spread": "收放", "Ending": "收笔"}

runs = []
for fn in sorted(os.listdir(RES)):
    if fn.endswith(".json"):
        runs.append(json.load(open(os.path.join(RES, fn), encoding="utf-8")))

rows = []
for ax in AX:
    cells = []
    for r in runs:
        v = r["axes"].get(ax)
        a = v.get("test_within_script") if v else None
        b = v.get("auc_test") if v else None
        fa = "%.3f" % a if a == a and a is not None else "—"
        fb = "%.3f" % b if b == b and b is not None else "—"
        cells.append("<td>%s<span class='cn'>合并 %s</span></td>" % (fa, fb))
    rows.append("<tr><th>%s<br><span class='cn'>%s</span></th>%s</tr>" % (ax, CN[ax], "".join(cells)))
head = "".join("<th>%s</th>" % r["name"] for r in runs)

html = """<!doctype html><html lang="zh"><head><meta charset="utf-8">
<title>CalligraphyBench 榜单</title>
<style>
 body{font-family:"Microsoft YaHei",system-ui,sans-serif;margin:0;background:#faf9f7;color:#222}
 .wrap{max-width:900px;margin:0 auto;padding:34px 24px}
 h1{font-size:22px;margin:0 0 8px} .sub{color:#777;font-size:13px;line-height:1.8;margin-bottom:22px}
 table{border-collapse:collapse;background:#fff;width:100%%;font-size:14px}
 th,td{border:1px solid #e5e1da;padding:8px 10px;text-align:center}
 thead th{background:#f3f0ea} td:first-child,th:first-child{text-align:left}
 .cn{color:#999;font-size:11px;font-weight:400}
 code{background:#f3f0ea;padding:1px 5px;border-radius:3px;font-size:12px}
 pre{background:#fff;border:1px solid #e5e1da;border-radius:8px;padding:14px;overflow:auto;font-size:12px}
 h2{font-size:16px;margin-top:30px}
</style></head><body><div class="wrap">
<h1>CalligraphyBench：谁的特征更能解码书法用词</h1>
<div class="sub">固定划分（39 / 5 / 5 位书家，5,296 / 715 / 807 字），只在未见书家上评分。
提交的是一份逐字分值表，不是模型；评测脚本 <code>code/score_submission.py</code> 纯 numpy，几秒出结果。</div>
<h2>未见书家上的 AUC（分书体加权为主，合并值作参照）</h2>
<table><thead><tr><th>轴</th>__HEAD__</tr></thead><tbody>__ROWS__</tbody></table>
<h2>怎么提交</h2>
<div class="sub">准备一个 CSV，两列 <code>work_id</code>、<code>file</code>，其后每列一个轴（Turn/Weight/…/Ending），值越大越像正例。覆盖不到的字留空即可。</div>
<pre>python code/score_submission.py --scores my_scores.csv --name my-model</pre>
<div class="sub">结果写进 <code>leaderboard/results/&lt;name&gt;.json</code>，提 PR 即可上榜。评估协议与论文表 1 一致：轴内 AUC，方向校正，只在 test_unseen 的标注字上计算。样本量小（每轴 60–100），差 0.03 以内视为持平。合并值会把"认出书体"算成能力，所以用分书体加权值作主指标；某条轴在测试集里分书体后正负例不足时留空。</div>
</div></body></html>"""
html = html.replace("__HEAD__", head).replace("__ROWS__", "".join(rows))
p = os.path.join(ROOT, "leaderboard", "index.html")
open(p, "w", encoding="utf-8").write(html)
print("wrote", p, "| runs:", [r["name"] for r in runs])
