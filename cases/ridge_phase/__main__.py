"""Use an observed phase window to ask which side to change."""
import argparse

from . import Support


def main():
    ap = argparse.ArgumentParser(description="4A 早出泡诊断，限已核对的更新时钟和原后文。")
    ap.add_argument("--exit", type=int, default=4870, help="指定出泡时刻")
    ap.add_argument("--trigger", type=int, help="观察到的 Moving 起点；缺失时不判断")
    arg = ap.parse_args()
    model = Support()
    valid = model.triggers(arg.exit)
    print(f"出泡 {arg.exit}，已见可接块龄 19..21，反推启动窗口 {valid.start}..{valid.stop-1}")
    try:
        status = model.inspect(arg.exit, arg.trigger)
    except ValueError as exc:
        ap.error(str(exc))
    print({"unknown": "未知：先查块是否真的启动，不从玩家轨迹推断。",
           "behind": "块晚：查入泡前的触发，或给块更多更新再取用。",
           "ahead": "块早：先查过墙时的恢复和刺台位置，不能只看横速。",
           "in_window": "落在已见窗口：试原后文，仍须验证整章。"}[status])
    print("不是硬界。改了泡后动作、冻结或取用位置必须重测。")


if __name__ == "__main__":
    main()
