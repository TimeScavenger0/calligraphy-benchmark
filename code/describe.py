# -*- coding: utf-8 -*-
"""属性 → 句子的模板拼装，以及反向解析。

describe(meta, axes) -> str
parse(text) -> dict
两者共用同一份词表，保证往返一致。
"""
import re

# 轴 → (正端, 负端) 及各自的说法
VOCAB = {
    "折转": {"方折": "转折方正，棱角分明", "圆转": "转折圆转，线条流畅"},
    "轻重": {"厚重": "用笔厚重，墨色沉实", "轻灵": "用笔轻灵，线条飘逸"},
    "连绵": {"连绵": "笔画连绵，有牵丝相连", "断笔": "笔画断开，各自起落"},
    "疏密": {"紧密": "结体紧密，字内留白少", "疏朗": "结体疏朗，字内留白多"},
    "藏露": {"藏锋": "起笔藏锋，笔意含蓄", "露锋": "起笔露锋，笔尖外现"},
    "收笔": {"回锋": "收笔回锋，末端圆钝", "出锋": "收笔出锋，末端收尖"},
    "欹正": {"平正": "重心平稳，中轴垂直", "欹侧": "体势欹侧，中轴倾斜"},
    "收放": {"内敛": "笔画内敛，收在字框内", "外拓": "笔画外拓，有笔伸出去"},
    "字形": {"修长": "字形修长", "方整": "字形方正", "扁平": "字形扁平"},
}
ORDER = ["字形", "轻重", "疏密", "折转", "藏露", "收笔", "欹正", "收放", "连绵"]

# 可用于正式描述的轴（依据可测性与信度筛选）
RELIABLE = ["轻重", "疏密", "字形"]

def describe(meta, axes, only_reliable=False):
    """meta: dict(script, dynasty, calligrapher); axes: dict(轴->取值)"""
    parts = []
    sc = meta.get("script", "").replace("书", "")
    dyn = meta.get("dynasty", "")
    who = meta.get("calligrapher", "")
    head = f"此字属{sc}书"
    if dyn and who:
        head += f"，{dyn}{who}一路"
    elif who:
        head += f"，{who}一路"
    parts.append(head + "。")
    keys = RELIABLE if only_reliable else [a for a in ORDER if a in axes]
    for a in keys:
        v = axes.get(a)
        if v in VOCAB.get(a, {}):
            parts.append(VOCAB[a][v] + "。")
    return "".join(parts)

# 反向：从句子中认出各轴取值
REV = []
for a, m in VOCAB.items():
    for v, phrase in m.items():
        REV.append((a, v, phrase))

def parse(text):
    out = {}
    for a, v, phrase in REV:
        if phrase in text:
            out[a] = v
    m = re.search(r"属(.)书", text)
    if m: out["script"] = m.group(1) + "书"
    return out
