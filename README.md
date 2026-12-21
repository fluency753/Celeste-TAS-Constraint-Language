# Celeste TAS Constraint Language（暂名）

> **开发中，未完成。** [阶段 2](results/phase2/report.md) 已有可运行的状态窗口查询：
> 给定一段运动的前提和后续接触条件，可以数出可行按法、还原按键、解释模型内的冲突。
> 目前只覆盖有限的水平高速段和短脉冲，还不是通用路线求解器。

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
| 主材料：来历、审查结论、设计、路线、风险的完整版 | [`docs/guide.md`](docs/guide.md) | 开工前起草，随进展加后注 |
| 总方针、流程、风险（短版） | [`docs/policy.md`](docs/policy.md) | 第一版 |
| 可信度规则：每个结论带两个标签 | [`spec/confidence.md`](spec/confidence.md) | 第一版 |
| 口径：计时帧和输入帧、每帧顺序、浮点 | [`docs/conventions.md`](docs/conventions.md) | 随测量更新 |
| 常数表：31 个常数，对公开源码和模拟器各核对一遍 | [`docs/constants.md`](docs/constants.md)、`ctcl/constants.py` | 阶段 0 完成 |
| 最小例子：1A 第二房"必须松两帧右，恰好 15 种" | [`cases/1a_room2_release/`](cases/1a_room2_release/) | 只检验求解器这一环 |
| 阶段 0 的盲测：15 条密封预测和揭晓 | [`results/phase0/`](results/phase0/) | 完成 |
| 三条运动契约：高速飞行、普通跳、平冲 | [`contracts/`](contracts/) | 各 11 万例对拍无反例；适用范围很窄 |
| 对拍台：契约和模拟器逐帧逐位比较 | [`harness/`](harness/) | 可用；需要自备模拟器 |
| 阶段 1 的报告和盲测 | [`results/phase1/`](results/phase1/) | 完成 |
| 阶段 2 从运动和地图推导状态窗口 | [1A 两墙与右台](cases/1a_room2_release/README.md)、[2A 墙角](cases/corner_2a/README.md)、[实测边界](results/phase2/report.md) | 限定范围通过 |
| 连续意图稿：上游动作怎样改变下游的可用时机 | [1A 三房分段](cases/city_chain/route.md)、[改前预测](cases/city_chain/README.md)、[验证及失败交接](results/intent/report.md) | 开发原型，未通过完整阶段 3 |
| 交接前校准：从推距反查触发、保留慢首房 | [时序](ctcl/zip_phase.py)、[判卷](ctcl/continuation.py)、[交叉对照](results/calibration/report.md) | 已知历史，未验证自主选点 |
| 7A 改前五房：意图选点与同池轮转 | [初稿](cases/summit_parent/route.md)、[预测](cases/summit_parent/README.md)、[揭晓与漏项](results/parent_first/report.md) | 开发区内选点；模拟到 c-08 |
| M1 历史细改：准备动作花一帧，能否在下次冲刺前赚回来 | [窗口说明](cases/retime_2a/README.md)、[结果与反例](results/m1/report.md) | 已知答案开发题 |
| M2 历史覆盖与跨冲刺调时：同分的准备动作是否能换来下游提前 | [3A 窗口](cases/relay_3a/README.md)、[覆盖和样例](results/m2/report.md) | 已知答案开发题 |
| 小语言草案 | [`spec/language-draft.md`](spec/language-draft.md) | 草案 |
| 路线和测试方法 | [`docs/roadmap.md`](docs/roadmap.md) | — |
| 术语表 | [`docs/glossary.md`](docs/glossary.md) | — |

到目前最值得看的几个结果：

- 公开的 Player.cs（2018）和现行游戏至少有一处行为不同，正好是 1A 第二房要用的动作。规则只能以模拟器为准。
  （[`results/phase0/reveal.md`](results/phase0/reveal.md)）
- 游戏里浮点运算的舍入方式和直觉不同，贴着边界的判断会因此翻转。（同上）
- 三条契约各对拍 11 万例，与模拟器逐位相同；17 个故意写错的版本全部被抓出。
  （[`results/phase1/report.md`](results/phase1/report.md)）
- 对拍全过之后做盲测，仍然冒出四个没想到的前提。"抽样没见过错"不等于"不会错"。
  （[`results/phase1/blind_reveal.md`](results/phase1/blind_reveal.md)）

## 怎么跑

需要 Python 3（在 3.13 上测过）。

```
pip install z3-solver pytest
python cases/1a_room2_release/model.py     # 最小例子
python -m cases.1a_room2_release.route     # 从运动构造具名条件
python -m cases.corner_2a                  # 固定末速，枚举修正分支
python -m cases.city_chain                  # 三房意图与条件预测；--at 双借 反查依赖
python -m cases.zip9                        # 从目标推距反求触发截止
python -m cases.summit_parent               # 7A 五房；--after 查看揭晓后的查询
python -m pytest -q                        # 全部测试
```

对公开源码核对常数表（可选）：见 [`docs/constants.md`](docs/constants.md)。

## 目录

```
docs/        主材料、方针、来历、口径、常数表、路线、术语表
spec/        可信度规则、小语言草案
ctcl/        Python 包：常数、浮点工具、逐帧的物理规则
contracts/   运动契约（现有三条）和以后的机关关系
cases/       案例：意图、模型、结论
harness/     对拍台（不含模拟器）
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
