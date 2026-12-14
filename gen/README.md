# 生成实验：属性条件到底能不能驱动字形

目的只有一个：验证可测性地图的预测——**判为「旋钮」的词（Weight/Density/Spread）应该能被当条件用，
判为「弱」的词（Exposure/Ending）不应该**。如果地图预测对了，它就不只是测量报告；如果预测错了，
比生成结果本身更值得写。

## 一、准备数据（一次性，几分钟）

    python gen/data.py --crops release_bundle/crops --size 128

生成 `gen/cache/{img,attr,meta}.npy`。属性取人工标签，未标的轴记 -1，训练时该维不参与。

## 二、训练

    python gen/train.py --cache gen/cache --epochs 40 --bs 64     # 条件 VAE
    python gen/judge.py --cache gen/cache                          # 属性判别器（评测用）

单卡 16 GB 上，6,818 张 128×128、40 个 epoch 大约 40–60 分钟；判别器 20 分钟左右。
先用 `--smoke` 跑两分钟确认管线通。

## 三、评测

    python gen/eval.py --ckpt gen/ckpt.pt --judge gen/judge.pt --n 200

对每条轴，把该轴条件从 0 拨到 1（其余轴保持该字的人工值），同一随机种子采样两次，
用判别器看高分端是否真的更"高"。输出三条：

- `delta`：两次采样的判别器分差均值，应显著大于 0；
- `success`：方向正确的比例；
- 末尾对照组：条件完全不动、只换随机种子，delta 应接近 0。

## 四、怎么读

- 旋钮三轴（Weight/Density/Spread）：若 delta 明显为正，且明显大于弱轴的 delta，地图的预测成立。
- 弱轴（Exposure/Ending）：若 delta 与对照组无异，说明这些词确实不能当条件——这正是要报告的负结果。
- 若旋转成功但生成质量差：只报告"条件方向有效"，不要报告图像质量。

## 五、注意事项

- 训练只用 train 书家，评测只用 test_unseen 的 5 位书家，不要混。
- 判别器只能在 train 书家上训练，否则评测会循环论证。
- 128×128 是折中：64 会把笔锋末端抹掉，256 会让 3 天内训不完。
