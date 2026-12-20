# Celeste TAS Constraint Language（暂名）

> **开发中，未完成。** 目前处于阶段 0：有常数表、口径、可信度规则和一个最小例子，还没有可用的语言和契约库。

把《蔚蓝》TAS 的动作写成带前提的数学关系，交给求解器，回答三个问题：

1. 这段为什么要这么多帧？
2. 少一帧时，是哪几个条件互相冲突？
3. 放宽哪个条件才有戏？

现有的搜索工具只能回答"有没有一串按键能在 N 帧内到"，找不到时说不出为什么。这个项目想补上"为什么"。

## 来历

设想来自 **SheKong**（见 [`docs/origin.md`](docs/origin.md)）。本仓库由 fluency753 发起记录，和 SheKong 以及其他开发者共同推进。
文档和代码由 fluency753 与 Claude Fable 5.2（Anthropic 的模型）协作完成。

## 现在有什么

| 内容 | 位置 | 状态 |
|---|---|---|
| 总方针、流程、风险 | [`docs/policy.md`](docs/policy.md) | 第一版 |
| 可信度规则：每个结论带两个标签 | [`spec/confidence.md`](spec/confidence.md) | 第一版 |
| 口径：计时帧和输入帧、每帧顺序、浮点 | [`docs/conventions.md`](docs/conventions.md) | 随测量更新 |
| 常数表：31 个常数，对公开源码和模拟器各核对一遍 | [`docs/constants.md`](docs/constants.md)、`ctcl/constants.py` | 阶段 0 完成 |
| 最小例子：1A 第二房"必须松两帧右，恰好 15 种" | [`cases/1a_room2_release/`](cases/1a_room2_release/) | 只检验求解器这一环 |
| 阶段 0 的盲测：15 条密封预测和揭晓 | [`results/phase0/`](results/phase0/) | 完成 |
| 小语言草案 | [`spec/language-draft.md`](spec/language-draft.md) | 草案 |
| 路线和测试方法 | [`docs/roadmap.md`](docs/roadmap.md) | — |
| 术语表 | [`docs/glossary.md`](docs/glossary.md) | — |

阶段 0 最值得看的两个结果（都在 [`results/phase0/reveal.md`](results/phase0/reveal.md)）：

- 公开的 Player.cs（2018）和现行游戏至少有一处行为不同，正好是 1A 第二房要用的动作。规则只能以模拟器为准。
- 游戏里浮点运算的舍入方式和直觉不同，贴着边界的判断会因此翻转。

## 怎么跑

需要 Python 3（在 3.13 上测过）。

```
pip install z3-solver pytest
python cases/1a_room2_release/model.py     # 最小例子
python -m pytest -q                        # 全部测试
```

对公开源码核对常数表（可选）：见 [`docs/constants.md`](docs/constants.md)。

## 目录

```
docs/        方针、来历、口径、常数表、路线、术语表
spec/        可信度规则、小语言草案
ctcl/        Python 包（目前只有常数和浮点工具）
contracts/   运动契约和机关关系（阶段 1 开始填）
cases/       案例：意图、模型、结论
harness/     对拍和验证脚本（阶段 1 开始填；不含模拟器）
results/     每次运行的结论和证据摘要
proofs/      机器检查的证明（可选，阶段 6）
tests/       自动测试
tools/       小工具
```

## 这个仓库不包含什么

- **模拟器**。结论靠一个逐帧精确的模拟器验证，它出自游戏的反编译代码，不公开。这里只有它给出的结果摘要。
  没有模拟器也能运行本仓库的求解部分和全部测试；对拍需要你自己的精确模拟器。
- 游戏本体、反编译代码、从游戏导出的场景快照、存档。
- 人类 TAS 文件。用到时引用上游仓库的提交号，不拷贝。
- 开发者公开的 Player.cs。只引用行号和数值，不拷贝源码。
- 盲测的答案文件。

## 可信度

本仓库的每个结论都带两个标签：模型和真实是什么关系（精确、外包络、内包络、经验近似），以及这个关系是怎么得来的
（证过、穷举过、抽样过、只是声称）。只有证过或穷举过的结论才能用来排除方向；"没找到"不能写成"没有"。
详见 [`spec/confidence.md`](spec/confidence.md)。

## 许可

尚未确定。
