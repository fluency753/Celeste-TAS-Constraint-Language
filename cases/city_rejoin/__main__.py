"""核对模型内的试跑次序，不运行游戏或读取历史。"""
import argparse

from . import OLD, example, windows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--width", type=int, choices=(1, 2), default=2, help="第一段连续松右的输入数")
    args = parser.parse_args()
    print("旧稿假设（回冲后的输入差、计时差）")
    print(" -> ".join(f"{q.event}({q.inputs},{q.ticks})" for q in OLD.needs))
    print("替换前缀后以 i50 回冲为锚点。可调输入 A、B：", *windows(50))
    first, second = example(args.width)
    grip = [i for i, end in first if end.pixel == 242]
    print("A：抓跳前投影 X=242 的松右起点，按离旧位置的距离排序：", grip)
    print("其余按法仍要保留。")
    if second is not None:
        print("B：只对实测的 A 首选起跳分支，列出前两项及一个反例")
        for i, n, end in second:
            if end.pixel == 269 or (i, n) == (96, 1):
                print(f"i{i} 起松 {n} 步，投影 X={end.pixel}，余量 {end.counter:+.4f}")
        print("离线核对：单松 i96 的分支在 i108 顶角修正，实际 X=269。不能用投影排除。")
    else:
        print("更换 A 后必须重测 B 的起跳状态，不能沿用两步松右的测量。")


if __name__ == "__main__":
    main()
