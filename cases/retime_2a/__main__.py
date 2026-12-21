"""从本地上游仓库读取一对指定版本。只读、只比较输入，不启动游戏。"""

import argparse
from collections import Counter
import re
import subprocess

from ctcl.retime import Retime

PARENT = "bcca879a40de6d818c2dda00eb77eefc7898fe18"
CHILD = "1651e8372fe375614216e7161e91f163af67fde3"


def room(repo, revision):
    raw = subprocess.check_output(["git", "--no-lazy-fetch", "-C", repo, "show", f"{revision}:2A.tas"])
    lines = [line.strip() for line in raw.decode("utf-8-sig").splitlines() if line.strip()]
    # 只支持这两个版本中的独立数字键片段，不尝试执行任意 TAS 命令。
    start = lines.index("#lvl_3") + 1
    end = lines.index("#lvl_4", start)
    if lines[end-1] != "40":
        raise ValueError("转场边界与指定版本不符")
    frames = []
    for line in lines[start:end-1]:
        if not re.fullmatch(r"[1-9]\d{0,2}(?:,[LRUDJKXCZVGHSON])*", line):
            raise ValueError(f"无法解释的输入：{line}")
        n, *keys = line.split(",")
        frames.extend(["".join(keys)] * int(n))
    return tuple(frames)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", help="本地 VampireFlower/CelesteTAS 历史仓库")
    parser.add_argument("--compare", action="store_true", help="生成完后与已公开历史改稿对照")
    args = parser.parse_args()
    old = room(args.repo, PARENT)
    pauses = tuple(i for i, key in enumerate(old) if "S" in key)
    queries = {"全部": Retime(), "跨暂停键": Retime(cross=pauses)}
    proposals = {name: list(q.proposals(old)) for name, q in queries.items()}
    for name, edits in proposals.items():
        print(name, len(edits), dict(Counter(e.family for e in edits)))
    if args.compare:
        new = room(args.repo, CHILD)
        for name, edits in proposals.items():
            print(name, "逐输入等于历史改稿", sum(e.apply(old) == new for e in edits))
    print("仅比较本房输入；模拟、计时与整章证据见 results/m1/report.md。")


if __name__ == "__main__":
    main()
