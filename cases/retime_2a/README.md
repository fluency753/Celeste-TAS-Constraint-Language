# 2A `3`：冲刺提前，为什么要先多走一帧？

[测量报告](../../results/m1/report.md) · [时间约束](../../ctcl/retime.py) · [验证和静态说明](../../ctcl/windows.py)

这是给下一位写稿者看的**历史开发题**。输入来自 `VampireFlower/CelesteTAS` 的 `2A.tas`，父提交
`bcca879a40de6d818c2dda00eb77eefc7898fe18`，已知后稿 `1651e8372fe375614216e7161e91f163af67fde3`。
房内输入从 `#lvl_3` 后第一帧算 1，含剧情和冻结，不含末尾 40 转场。计时用 ChapterTime。
关系：输入条件是经验近似，章末见证为模拟器内包络。证据：本房限定域 27 种全部做了局部回放，通过者全部从章首重放。

**要抢的是进梦块，不是发冲。** 旧稿在剧情前已经有 240 横速。把暂停往后挪一输入，跳过剧情后能多带出 4 px。
这让后面的右上冲可以提早开始。在这批改法中，即便有三种不同的起冲时间，成功稿都是第 80 输入进入 `DreamDash`、
第 94 输入恢复 `Normal`。只把冲刺提前一输入也能在第 70 输入发冲，却仍在 81 才进梦块，95 死亡。

| 改法 | 剧情结束输入 / 世界 X | 右上冲开始 | 进梦块 | 出房章时 | 章末 |
|---|---:|---:|---:|---:|---:|
| 原稿 | 52 / 424.39 | 71 | 81 | 1770 | 4993 |
| 只缩短冲前一输入 | 52 / 424.39 | 70 | 81 | 死亡 | 不送验 |
| 准备 +1，冲前 −2，冲刺段不变 | 53 / 428.39 | 70 | 80 | 1769 | 4992 |
| 准备 +1，冲前 −3，冲刺段 +1 | 53 / 428.39 | 69 | 80 | 1769 | 4992 |
| 准备 +1，冲前 −4，冲刺段 +2 | 53 / 428.39 | 68 | 80 | 1769 | 4992 |

最后一行与公开后稿本房逐输入一致。前两种同分改法不是两次独立发现。与成功第一行同样缩短两个输入，
但把多给的一输入从原 16 移到原 54，没能按时出房；原 16 多给两输入、冲前缩短三输入也没接通。
所以这里要暴露给模型的是**哪一段可以付出时间、哪一个后续事件必须提前**，不能把「越早发冲越好」写成硬规则。

## 从原稿生成查询

已有上游完整历史仓库时，从本项目根目录运行，Python 3.10+，不需要模拟器、网络或 Z3：

```sh
python -m cases.retime_2a /path/to/CelesteTAS
python -m cases.retime_2a /path/to/CelesteTAS --compare
```

第一条只读旧稿。全部 27 种（单删 3、两处 15、联动 9），要求跨过旧稿的暂停键后剩 6 种。
第二条生成完才读历史改稿，两组各有一个候选与它相同。这里不核验物理；脚本只解析这两个版本的这个房间。

```python
from cases.retime_2a.__main__ import PARENT, room
from ctcl.retime import Retime
from ctcl.windows import card, measure, relaxations

frames = room("/path/to/CelesteTAS", PARENT)
pauses = tuple(i for i, key in enumerate(frames) if "S" in key)
query = Retime(save=1, max_advance=4, lookback=64, cross=pauses)
for edit in query.proposals(frames):
    candidate = edit.apply(frames)  # 完整房内逐输入序列，原稿不变

# 自备 Replay 适配器和从章首得到的 Finish 对照后：
# results = measure(frames, query, replay, control)
# print(card("2A `3`", PARENT, query, control, results))
# print(relaxations(results))
```

`frames` 是单次访问的逐帧字符串序列，每帧用固定顺序表示同时按下的键，如 `"RJ"` 或 `""`。
调用者负责解开重复、校验对应入口、拒绝不支持的命令。**Python 坐标从 0 开始，报告从 1 开始。**
相同连续输入为一段。`Edit` 的两个坐标取原稿：`before` 是要加长的准备段末尾；`dash` 是目标冲刺键按下点。
复制准备段末输入 `delay` 次，删掉紧邻冲刺前一段的末 `advance` 输入，复制冲刺段首输入 `extend` 次。

```text
advance - delay - extend = save
save <= advance <= min(max_advance, 冲前段长度)
0 <= delay <= advance - save
extend = advance - save - delay
```

这是小整数域，直接消元即可。`advance` 是删掉的数量，实际发冲键净提前 `advance - delay`。
准备段必须含跳、抓或冲，从上一次冲刺键按下段（含）开始找；末尾和目标之间至多隔 `lookback` 输入。
`cross=None` 不限制；给定一组原稿坐标，要求确实加长准备段且两端严格夹住其中至少一个；空元组无候选。
它只描述原稿位置，不保证新稿中事件仍会发生。可用模拟观察到的回冲、离开机关等事件提出同类问题。

保持跳、冲各绑定的按下顺序及同时性、冲刺键按下时的方向、`S/O/N` 键序列，不改含这些菜单或交互键的段。
这是按键骨架，不是实际动作骨架：缓冲、冲刺定向、机关世界状态仍要回放。按候选逐输入去重。
`relaxations` 默认问「准备段不加长」「冲刺段不加长」两个锁。不限 `cross` 的 27 种里，单放开前者就有见证，
不必放开后者。极小指集合包含关系，不是最少编辑距离；没有见证返回空字典，不等于无解。

## 怎样接回放

`Replay.local` 批量从同一检查点重放，按输入顺序给出 `Trial`。`Exit` 是目标房、从入口到首次出房的输入数、
以及该输入后的**章节累计计时帧**。`Replay.chapter` 必须替换同一次访问、保留其余输入，从章首重放，
复核该出口并给出 `Finish`。只有零死到相同终点才能填章末计时；换房后死亡等失败填 `None`。超时、缺模拟支持、
轨迹不全填 `unknown`，不能当作已否决。原稿出口对不上或批量回包缺失时直接报错。

`card` 生成一份静态 Markdown，列出版本、边界、投入和收益、未兑现与未知数。上面的事件解释来自另做的轨迹对照，
不是程序自动识别的因果。每次原稿或入口变化，都要重新校验。公开库只有协议和[合成测试](../../tests/test_windows.py)，
不携带游戏、回放器、原始输入或起始快照。
