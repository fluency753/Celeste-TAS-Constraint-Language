"""Recompute the crossing and the wall condition without a room simulator."""
import argparse
from collections import Counter
from dataclasses import replace
from itertools import product

from ctcl.physics import move_axis
from ctcl.float32 import approach, f32, per_frame
from ctcl.worksheet import query
from . import HOTEL


def drop_query(ticks):
    """Input i55 through the nominal fast fall. No intervening collision."""
    if type(ticks) is not int or not 1 <= ticks <= 15:
        raise ValueError("expected 1..15 free vertical updates")
    y, cy = -178, f32(-.4141264)
    cap = vy = 160.
    for _ in range(ticks):
        cap = approach(cap, 240., per_frame(300.))
        vy = approach(vy, cap, per_frame(900.))
        y, cy = move_axis(y, cy, vy)
    # Strictly beyond the bottom, i.e. integer feet must be at least bottom+1.
    result = query(dict(values={"dy": 0, "feet": y, "bottom": -132},
                        checks=[dict(name="exit", terms={"feet":1, "dy":1, "bottom":-1},
                                     band=[1,None], source="downward transition, free path",
                                     back="height and speed before descent")],
                        solve=dict(field="dy", range=[-8,8])))
    return y, cy, vy, result["inverse"]["windows"]


def main():
    ap = argparse.ArgumentParser(description="静态台沿与下一面墙。只算本例的条件模型，不给整章可行性结论。")
    ap.add_argument("--dx", type=int, default=0, help="i55 结束时水平平移，单位整像素")
    ap.add_argument("--ticks", type=int, default=14, choices=range(1,16), help="用于反推竖移的更新数")
    ap.add_argument("--wall-by", type=int, default=8, choices=range(1,9), help="下一房持续按左的前缀")
    args = ap.parse_args()
    if abs(args.dx)>4:
        ap.error("只作局部平移（-4..4）")
    model = replace(HOTEL, start=replace(HOTEL.start, pixel=HOTEL.start.pixel+args.dx))
    y, ry, vy, shifts = drop_query(args.ticks)
    print(f"竖直反事实：无阻挡走 {args.ticks} 步，Y={y+ry:.5f}，VY={vy:.3f}。")
    print("若单改起点整数高度，过底线所需 dy（向下为正，仅查 ±8）：", shifts)
    print("改变高度后，穿越台顶的时刻可能改变。下面仍用原竖直时刻。")
    passing = list(model.passing())
    print("i67 前后均不搭台的水平选择：", len(passing), "/", 2**model.steps)
    if not passing:
        return
    fixed = [i+56 for i in range(model.steps) if all(not path[i] for path, _ in passing)]
    print("在这些选择中必须松左的输入：", fixed)
    entries = [model.transfer(state, tail) for _, state in passing for tail in product((-1,0,1),repeat=3)]
    print("后三步另取左右或空，投影的不同 (X,VX)：", len(set(entries)))
    print("下一房开始按左，首次试图越过墙面的更新（同一入口多种按法分别计）：")
    print(dict(Counter(model.wall_step(entry,args.wall_by) or "窗口外" for entry in entries)))
    print("第八步后旧稿松向；窗口外不等于接不上。所有非原入口平移需另验。")


if __name__ == "__main__":
    main()
