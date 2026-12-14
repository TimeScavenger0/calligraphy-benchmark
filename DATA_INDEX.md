# 数据文件索引

四层结构：标注（labels_master，权威源）→ 视图（labels_wide / hierarchy）→ 分值（predicted_scores）→ 评估（eval_axes / ac1_ci / script_composition）。

## 一致性基数（生成时校验）

- 人工标注 **4,761** 条，覆盖 **1,312** 个字（语料 6,818 的 19.2%）
- 八轴齐全 256 字；只标一轴 651 字
- 书家隔离划分：train 5,296 / val 715 / test_unseen 807 字

## 文件

| 文件 | 规模 | 说明 |
|---|---|---|
| labels_master.csv | 4761 x 10 | **权威源**。一行 = 一个字 x 一条轴。缺行表示该轴没标过，不是否定。 |
| labels_wide.csv | 1312 x 30 | 同一个字一行的视图，由 code/wide_table.py 生成，取值英文。 |
| labels_wide.xlsx | 0.1 MB | 同上，Excel 版。 |
| full_library_hierarchy.csv | 6818 x 35 | 全库 6,818 字：元数据 + 九轴取值 + 来源 + 置信度；_source=human 才是人工。 |
| full_library_hierarchy.xlsx | 1.2 MB | 同上，Excel 版，供肉眼浏览。 |
| hierarchy_labelled.csv | 1312 x 35 | 层级表里只保留有人工判断的 1,312 行。 |
| splits.csv | 6818 x 5 | 书家隔离划分：39 训练 / 5 验证 / 5 未见书家，对应 5,296 / 715 / 807 字。 |
| predicted_scores_6818_v10.csv | 6818 x 34 | **推荐分值**：MobileNetV3-small，p in [0,1]，>0.5 为正例，含状态与置信度。 |
| predicted_scores_6818_v9.csv | 6818 x 34 | 线性探针版分值，存档；与 v10 不可直接比数值。 |
| eval_axes.csv | 8 x 8 | 三协议 AUC，论文表 1 的唯一来源，由 code/eval_axes.py 重算。 |
| ac1_ci.csv | 9 x 5 | 两人一致性 AC1 与自助法区间；收笔无配对数据，故为空。 |
| script_composition.csv | 155 x 9 | 每条轴的书体占比、lift 与 eta^2（书体解释的方差比例）。 |
| codebook.json | 7 KB | 每条轴的正例定义、计数与原始来源，可程序读。 |
| undecidable_log.csv | 23 x 4 | 按了「难辨」的条目，不进主表。 |
| stroke_level_220.csv | 220 x 7 | 笔画级：220 个字最突出的那一笔及其类型。 |
| relabel_blind_80.csv | 80 x 6 | 同一人隐去书家书体后的盲重标，用于可重复性。 |
| axes_labels.csv | 544 x 6 | 原始批次（留痕）：折转、轻重、连绵。 |
| axes_labels6.csv | 496 x 6 | 原始批次（留痕）：疏密、藏露。 |
| form_labels.csv | 496 x 7 | 原始批次（留痕）：字形、欹正、收放。 |
| end_axis_346.csv | 346 x 4 | 原始批次（留痕）：收笔。 |
| expansion_labels_400.csv | 400 x 6 | 原始批次（留痕）：主动学习扩充。 |
| expansion_plan.csv | 400 x 12 | 下一轮扩量任务清单（400 条）。 |
| double_annot_plan.csv | 120 x 4 | 双标任务清单（120 条）。 |

## 不在本目录的

- D:\数据集\hcsu\ — 6,818 张 256x256 原图（HCSU 上游，CC BY-NC 4.0，不随本仓库镜像）
- release_bundle/ — Zenodo 归档（1,312 张裁片 + 上述表格 + 三个特征文件）

## 重生成

    python run_all.py eval
    python code/ac1_ci.py
    python code/script_composition.py
    python code/build_codebook.py
    python code/wide_table.py --xlsx
