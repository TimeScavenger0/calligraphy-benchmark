# archive/

这里放的是**口径已经过期、但留着做历史对照**的文件，不要当数据源用。

| 文件 | 为什么在这里 |
|---|---|
| `v9_eval.csv` | v0.9 的三协议评估，算在 round4 那批标注之前：收笔 n=365、欹正 n=513，与当前主表（461 / 598）不同。现行数字见 `data/eval_axes.csv`。 |

现行评估一律由 `code/eval_axes.py` 从 `data/labels_master.csv` 重算，逐字节可复现。