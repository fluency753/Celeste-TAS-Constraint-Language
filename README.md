# Celeste TAS Constraint Language（暂名）

把《蔚蓝》现有 TAS 的动作写成带前提的数学关系，回答三个问题：

1. 这段为什么要这么多帧？
2. 少一帧时，哪几个条件互相冲突？
3. 放宽哪个条件、放宽多少才可能有解？

**既给作者读，也让作者用来推演。** 从现稿译出可核对的运动关系，改变假设，比较上游能产生的状态
和下游能接受的状态，定位接续失配。选择新路线仍交给优化者，验收靠模拟器与实机。
当前以有限场景的细节优化为主，不是通用路线求解器。

| 入口 | 看什么 |
|---|---|
| [研究路线：翻译、推演、修复、继承](docs/route-analysis.md) | 为什么做、怎样写译稿、下一轮交付什么、怎样判断是否节省作者时间 |
| [2A 作者工作稿](cases/ledge_chain/README.md) · [计时、回放与对照](results/transfer/ledge-report.md) | 先用两个接触把同一入口夹住，再问少一步差多少、要往前多改哪里，以及哪些位仍可自由选择 |
| [通用读稿和改稿核对](kit/README.md#旧稿里哪一步限制了位置) · [四章反例](results/transfer/shelf-report.md) | `notebook` 与 `read-window` 读出限制项、改条件、标记待复核、区分位移误差与实际侧别变化。不能硬删 |
| [R4l：换入口后，旧成功名单漏掉唯一局部解](results/translation/reuse-report.md) | 4A 两个入口各 273 种单步改法；另从同一份旧稿分开反求逐步占位和末速。程序开发对照，不是新纪录 |
| [P1：两位译者、三位读者的小试](results/detail_pilot/report.md) | 为什么前九步全部算对，三个条件都没选中整章解；怎样从后一次接触反查 |
| [设计审查](docs/design-review.md) · [从微调到换路线](results/case_review/report.md) | 哪些是旧稿选择而非必要条件，历史改稿怎样推翻错误判据，独立翻译前还缺什么 |
| [作者工作稿：下落、过房、修后文](cases/hotel_edge/README.md) | 先读哪几个数，哪条约束可以放开，怎样验证自己的修改 |
| [R4i–k 速度图该在哪里读](results/translation/impulse-report.md) | 相同的松向次数、面积与接触，为什么仍能多走 2.17 像素 |
| [R4b–h 翻译演练](results/translation/dry-report.md) · [独立翻译的准备](docs/translation-pilot.md) | 自动标注能做什么；怎样比较两份分段不同的译稿 |
| [R4a 优化者工作表](results/worksheet/report.md) | 改观测、撤假设、查失配、反求时刻、标出需要重测的字段 |
| [R3 移动块相位](results/phase_use/report.md) | 同一章时离泡，为什么有人能过、有人不能 |
| [R2 联合起点区域](results/regions/report.md) | 早入梦需要多少高度，为什么入口太高仍可能成功 |
| [R1 接续实录：早回冲后怎么改](results/rejoin/report.md) | 从失配反查可调窗口；保速恢复同帧为何反而漏解 |
| [协作者审阅与阶段判据](docs/roadmap.md) | 当前判断、待复核问题、尚未过关的阶段 |
| [结果与反例索引](results/README.md) | 按问题找证据、代码、旧试验和适用范围 |
| [双轴落台查询](results/contact/report.md) | 从旧稿和静态台面求原时限和提前一帧的解集；含漏判和成本对照 |
| [公式核对总览](results/verify/README.md) · [交接记录](docs/handoff.md) | 每条公式什么时候能信、反例是什么；轮流接手时先读交接 |
| [总方针](docs/policy.md) · [可信度](spec/confidence.md) · [计时与浮点](docs/conventions.md) | 哪些结论可用于排除，哪些只能建议先试 |

## 怎么跑

Python 3.13 下测试。以下不需要游戏或私有模拟器：

```sh
pip install z3-solver pytest
python -m cases.ledge_chain --point 1014 -1  # 哪次读数限制 X
python -m cases.ledge_chain --steps 16 --down --samples 1  # 查逐位选择和一条成套见证
python -m cases.hotel_edge --ticks 14       # 少一步能否出房，后文需要在哪次更新取用状态
python -m cases.hotel_edge.drop             # 提前下落与下一个台沿是否相容
python -m cases.hotel_edge.cancel           # 取消保速后还要不要恢复余量
python -m cases.ridge_phase --exit 4870 --trigger 4852
python -m cases.summit_parent.query --at 83
python -m cases.city_rejoin                # 从抓跳前的位置反推松向窗口，核对后文反例
python -m cases.1a_room2_release.route      # 从两墙和右台反求松键范围
python -m cases.corner_2a                   # 固定末速，枚举修正分支
python -m pytest -q tests/test_landing.py   # 双轴计数、入口偏移与边界
python -m pytest -q                        # 全部测试
```

公开代码能复算模型，不能独立复现私有模拟和实机成绩。常数核对需要另备固定版本的
`Player.cs`，见[常数表](docs/constants.md)。有自己的模拟器时参考[对拍接口](harness/README.md)。

## 目录与来历

- `ctcl/`：物理、可组合查询、回放判据及实验辅助模块。`contracts/` 是单项运动契约，
  `harness/` 负责对拍，`tests/` 做回归；`tools/` 与 `proofs/` 用于核对和证明。
- `kit/`：给智能体用的只读工具包的源，只带核对过的公式和查询命令，[打包和部署说明](kit/BUILD.md)。
- `cases/`：具体场景的模型与静态说明；`results/`：结论和反例。历史例子不作为独立盲题。
- `docs/`：[开工前设计](docs/guide.md)、[术语](docs/glossary.md)与研究进度。
  `spec/` 的[语法草案](spec/language-draft.md)不是现有 API。

设想来自 **SheKong**（见[原始设想](docs/origin.md)）。本仓库由 fluency753 发起记录，
和 SheKong 以及其他开发者共同推进。文档和代码由 fluency753 与 Claude Fable 5.2
（Anthropic 的模型）协作完成，后续参与者和实验环境见各报告。

## 证据与发布边界

结论同时标记模型关系和验证程度。只有证过或在指定范围穷举过的精确模型或外包络，
才能在该范围排除候选。局部模拟见证不能代替章末和实机。详见[可信度规则](spec/confidence.md)。

不收录私有模拟器、游戏与反编译代码、快照、存档、人类 TAS 文件、第三方 `Player.cs`
或盲测答案文件。引用上游版本，不拷贝源材料。新成绩公开与否由项目发起人决定。

## 许可

尚未确定。
