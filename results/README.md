# 结果与反例索引

[首页](../README.md) · [当前决策与审阅顺序](../docs/roadmap.md) · [可信度规则](../spec/confidence.md)

报告记录当时的判断，不是并行的路线图。按问题查下面三组；原路径、试验顺序和失败记录保留。
这里不存原始逐帧数据或调用私有模拟器的脚本。

## 目前可复算的数学问题

| 要核对的问题 | 入口 | 能说明什么、不能说明什么 |
|---|---|---|
| 怎样用同一份条件找回历史细改？ | [2A 作者工作稿](../cases/ledge_chain/README.md) · [R4n/o/p/r](transfer/ledge-report.md) | 从 0.0485 px 的竖直缺口退回一步；7 份短改、60 份进一步构造的不同见证到同一历史章时。不是新纪录或独立作者效果。 |
| 自动读到的台沿如何失效？ | [R4q](transfer/shelf-report.md) · [合成查询](../kit/examples/notebook.json) | 四章 137 次访问。试按中保持原横移的推论会错，不能因为实测同侧就省去复验。 |
| 换入口后能否沿用试按效果？ | [R4m](transfer/report.md) | 18 组旧稿。唯一排序收益来自启发规则的房间，首轮建表成本超过直接试完。 |
| 旧稿哪些条件能带到新入口？ | [R4l 一稿两问与 4A 对照](translation/reuse-report.md) · [事前规则](translation/reuse-protocol.md) | 占位与末速不是同一要求。换入口后旧成功集合与新集合不交，限给定单步域、出口和后文。 |
| 同样的按键积分会产生同样的位移吗？ | [R4i 途中读数](translation/partition-report.md) · [R4j 分组复核](translation/surface-report.md) · [R4k 生效增量](translation/impulse-report.md) | 只按末状态分组会漏掉补冲、接触和摩擦的变化。修订后仍有低速未知；不据此合并游戏回放。 |
| 局部关系交给另一个作者有用吗？ | [P1 微调试跑](detail_pilot/report.md) · [登记](detail_pilot/protocol.md) | 两名译者的参数均算对九步，三个阅读条件前三均没选到整章解。单题调试，不作增益估计。 |
| 哪些部分可由旧稿先写出来？ | [R4b 十房](translation/report.md) · [R4h 程序判卷](translation/dry-report.md) · [下一步](../docs/translation-pilot.md) | 分段、按键与可见事件可自动标注。特定动作是否生效和后文是否可用仍需验证；十房未做完整独立翻译。 |
| 早一帧下落会不会更好？ | [R4c 单向台](translation/contact-report.md) · [R4d 两时点](translation/timing-report.md) · [R4g 上游冲突](translation/drop-report.md) | 先过上台改变下台时限，固定分支下横向要求冲突。不能推出全房无解。 |
| 出房成功，后面死了怎么办？ | [R4e 接续](translation/transfer-report.md) · [R4f 取消保速](translation/cancel-report.md) · [工作稿](../cases/hotel_edge/README.md) | 112 条失败前缀来自四种可见入口；一处向右即可恢复原章时，不必恢复全部余量。 |
| 不换工具能否修改路线假设？ | [R4a 工作表](worksheet/report.md) · [命令](../kit/README.md) | 同一行保留联合条件，能反求、撤销和查显式依赖。不能自动发现未声明的分支。 |
| 只看玩家状态能否决定续接？ | [R3 相位](phase_use/report.md) · [移时对照](phase_use/shift.md) | 换启动、不换出泡章时仍可改变成败；区间只适用于已测后文。 |
| 入口可以改在哪里？ | [R2 联合区域](regions/report.md) · [反求](../ctcl/regions.py) | 分离两轴的积分，保留同一按法的联合区域。入口净空假设存在漏报。 |
| 提前回冲，应该把后文修到哪？ | [R1 协议](rejoin/protocol.md) · [修订](rejoin/revision.md) · [实录](rejoin/report.md) · [查询](../ctcl/rejoin.py) | `python -m cases.city_rejoin`。原时刻是观测；按抓跳决定是否试下一段比锁死保速恢复更合适。已知开发例，仅对本域。 |
| 这些公式各自在什么条件下能信？ | [核对总览](verify/README.md) · [逐帧规则](verify/physics.md) · [落台](verify/landing.md) · [拉链块](verify/zip_phase.md) · [弹跳块](verify/bounce_block.md) · [理想投影](verify/moments.md) | 每条公式的适用条件、最小反例、错的方向和宁宽勿错的版本。都是抽样核对，没有证过；表里没有的公式算未核对 |
| 高速段怎样压缩，什么条件冲突？ | [松键矩与具名约束](../ctcl/moments.py) · [1A 两墙](../cases/1a_room2_release/README.md) · [阶段 2](phase2/report.md) | 固定动作族内反求 15 种。扩域 78 种也可由保持旧松键数得到，不能单凭对全枚举的加速认定净收益 |
| 墙角和竖直状态怎样影响接续？ | [2A 取整分支](../cases/corner_2a/README.md) · [短脉冲](../ctcl/pulse.py) · [对照](phase2/report.md) | 不能把单轴优势直接推到下房。3A 的高效筛选使用了已知答案选出的目标 |
| 时间缩短时还能落到同一平台吗？ | [协议](contact/protocol.md) · [推导与对照](contact/report.md) · [求解](../ctcl/landing.py) · [自检](../ctcl/flight_check.py) | 能算双轴联合解和模型内入口偏移。存在整窗漏判，适用性检查未获证明 |
| 提前触发能否改变机关位置？ | [首程时间关系](../ctcl/zip_phase.py) · [拉链块对照](calibration/report.md) | `python -m cases.zip9`。只算首程，不能把所有机关当固定延迟；触发与兑现分开 |

物理基础：[阶段 0 预测](phase0/predictions.md)与[揭晓](phase0/reveal.md)核对常数、计时和源码差异。
[阶段 1](phase1/report.md)的[三条契约](../contracts/README.md)各 11 万例对拍，仍有
[盲测暴露的前提](phase1/blind_reveal.md)。逐步运动核对通过不代表接触组合已通过。

## 评测材料与对照

| 资料 | 能拿来做什么 | 使用限制 |
|---|---|---|
| [案例设计审查](case_review/report.md) · [实验设计](../docs/design-review.md) | 对比删事件、改顺序、换路、保留或消耗资源；检查局部修复是否挤掉更优方案 | 复核已存历史与失败对照，不是新增实验；提交说明不能当物理判卷 |
| [M1 单房调时](m1/report.md) · [2A 例](../cases/retime_2a/README.md) | [按键调时](../ctcl/retime.py)和[固定出口判据](../ctcl/windows.py) | 老判据先要求本房提早，不能用于跨房剪枝 |
| [M2 历史样例](m2/report.md) · [3A 例](../cases/relay_3a/README.md) | [历史形状](../ctcl/history.py)、[跨冲刺调时](../ctcl/relay.py)，开发反例和动作族覆盖 | 81 项有相关性，非细节优化全集；按键形状不等于路线，原样覆盖不等于求解成功率 |
| [跨房复核](calibration/report.md) | [按后文兑现判卷](../ctcl/continuation.py) | 与 M2 的双房数据重叠。入口重对齐后的 35 例有 19 例首房未领先，不能把两次统计相加 |

## 已归档的选点与交接试验

这些试验保留为静态稿示例和失败诊断。不以作者猜中历史改法的次数评价数学求解器。

- [1A 三房分段](../cases/city_chain/route.md) → [事前判断](../cases/city_chain/README.md) →
  [事后复核](intent/report.md) → [校准](calibration/report.md)。`python -m cases.city_chain`。
  [段落依赖](../ctcl/intent.py)能定位假设，不保证接续。第 9 房早出没有接通 `9b`。
- [7A 五房分段](../cases/summit_parent/route.md) → [事前判断](../cases/summit_parent/README.md) →
  [揭晓后推导](parent_first/report.md)。`python -m cases.summit_parent --after`。
  [排序器](../ctcl/ordering.py)的共同池没有解；揭晓后另换动作域，不能归功于排序。
  高度缺口是条件推导，回冲前花库存只是一种实现。只验至 `c-08`。

新增结果先归入已有问题；结果改变判断时同时更新[路线图](../docs/roadmap.md)。
在旧报告旁加更正，不覆盖试改前预测。每次报告注明来源版本、适用域、失败、对照成本和验证终点。
