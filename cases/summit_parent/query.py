"""Explore the entry window, changing only one set of route assumptions at a time."""
import argparse
from math import isfinite

from .regions import Passage, region


def main():
    parser = argparse.ArgumentParser(description="连续梦块：查询同一时刻下哪些运动能同时满足净空和横距。")
    parser.add_argument("--start", type=int, default=51, help="第一块出梦计时")
    parser.add_argument("--at", type=int, default=83, help="第二块目标入梦计时")
    parser.add_argument("--x", type=float, default=192.6668434)
    parser.add_argument("--y", type=float, default=150.41657102, help="脚底 Y，向下为正")
    parser.add_argument("--vx", type=float, default=280)
    parser.add_argument("--correction", type=int, default=5, help="出口允许上移的像素（分支假设）")
    parser.add_argument("--single", action="store_true", help="必须恰好一次松向，不含二跳当步")
    args = parser.parse_args()
    if not all(map(isfinite, (args.x, args.y, args.vx))) or args.at <= args.start:
        parser.error("需要有限的位置、速度和递增时钟")
    edge = Passage(328, 64, 96, 80, 88)
    try:
        r = region(edge, args.at-args.start, single=args.single, correction=args.correction, vx=args.vx)
    except ValueError as exc:
        parser.error(str(exc))
    print("经验近似：固定出梦速度分支、按住跳、右上冲继承后平冲。只数计时更新。")
    print("第二块目标（左闭右开）:", edge.target(args.correction))
    print("动作总数:", len(r.branches), "  仅横距够远:",
          sum(args.x >= b.required.left for b in r.branches))
    print("固定起点 X，可接受的起点 Y 区间:")
    spans = r.vertical(args.x)
    if not spans:
        print("  本分支为空，单调高度不够或没有适用动作。")
    for lo, hi in spans:
        print(f"  [{lo:.6f}, {hi:.6f})")
    hits = r.matches(args.x, args.y)
    print("联合命中:", len(hits), "  前三项:", *hits[:3])
    shifts = r.nearest(args.x, args.y)
    print("模型内最近整像素平移 (向右, 向下):", sorted({s for _, s in shifts}))
    if shifts:
        print("第一项见证:", shifts[0])
    print("风险：第 6 步换跳可能没有增速；净空不足会改走碰顶或角修正分支。空集不排除实机按法。")


if __name__ == "__main__":
    main()
