"""只读固定历史版本。生成时只使用旧稿，--compare 才读公开后稿。"""

import argparse
import re
import subprocess

from ctcl.history import describe
from ctcl.relay import relays
from ctcl.retime import Retime

PARENT = "314a42f2d4987acfc2756fc2e09ff9c0b6d27b4e"
CHILD = "43303e287462b7a46a59c940a0b53f3893628326"


def room(repo, revision):
    raw = subprocess.check_output(["git", "--no-lazy-fetch", "-C", repo, "show", f"{revision}:3A.tas"])
    lines = [s.strip() for s in raw.decode("utf-8-sig").splitlines() if s.strip()]
    start = lines.index("#lvl_08-b") + 1
    end = lines.index("#lvl_07-b (1)", start)
    if lines[end-1] != "40":
        raise ValueError("转场不符")
    frames = []
    for line in lines[start:end-1]:
        if not re.fullmatch(r"[1-9]\d{0,2}(?:,[LRUDJKXCZVGHSON])*", line):
            raise ValueError(f"未支持的输入：{line}")
        n, *keys = line.split(",")
        frames.extend(["".join(keys)] * int(n))
    return tuple(frames)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", help="本地 VampireFlower/CelesteTAS 历史仓库")
    parser.add_argument("--compare", action="store_true", help="生成后才与公开后稿对照")
    args = parser.parse_args()
    old = room(args.repo, PARENT)
    groups = {"M1": list(Retime().proposals(old)), "跨冲刺": list(relays(old))}
    for label, proposals in groups.items():
        print(label, len(proposals))
    if args.compare:
        new = room(args.repo, CHILD)
        print(describe(old, new))
        for label, proposals in groups.items():
            print(label, "与历史后稿逐输入一致：", [p for p in proposals if p.apply(old) == new])
    print("只核对输入，不验证物理、实际事件或成绩。")


if __name__ == "__main__":
    main()
