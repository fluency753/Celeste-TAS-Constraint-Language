"""不需要模拟器、游戏或历史答案。"""
import argparse
from pathlib import Path

from . import BOUNCE, GRAB, HOP, PUSH, ROUTE, approach, finish, top_y


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prose", action="store_true", help="同一分段改为段落形式")
    mode.add_argument("--at", help="按段名查依赖，例：双借")
    mode.add_argument("--export", action="store_true", help="从 D0 数据重建静态稿 route.md")
    args = parser.parse_args()
    if args.export:
        Path(__file__).with_name("route.md").write_text(document(), encoding="utf-8")
        return
    if args.at:
        try:
            print(ROUTE.focus(args.at))
        except KeyError:
            parser.error("段名不存在")
        return
    print(document(prose=args.prose), end="")
    predictions()


def document(*, prose=False):
    return ("# 1A 连续三房 · D0 分段稿\n\n"
            "[口径与改前预测](README.md) · [改键复核与交接 D1](../../results/intent/report.md)\n\n"
            "按 `python -m cases.city_chain --export` 从同一数据生成。"
            "观测为模拟轨迹（内包络，抽样）；用途为解释假设（经验近似，未证）。"
            "输入按房内一基编号，末计时不含冻结。两房之间另计 40 转场。\n\n"
            + ROUTE.markdown(prose=prose))


def predictions():
    print("## 原路线条件预测（经验近似，未验证，不剪枝）\n")
    for label, query in zip(("8 末墙", "8 末墙及出口", "9 冲线"), (*approach(), finish())):
        print(f"- {label}：{sum(query.groups().values())} 种")
    print(f"- 8b 目标墙蹬 t70：翻越 {list(BOUNCE.starts_for(70))}，"
          f"进度起点 {[p for h in BOUNCE.starts_for(70) for p in HOP.starts_for(h)]}")
    print(f"- 8b 保持原跟随，墙蹬 t70 / 71 在 t86 的脚 Y：{float(top_y(70)):.3f} / {float(top_y(71)):.3f}")
    print(f"- 9 目标抓跳 t77：墙蹬 {list(GRAB.starts_for(77))}，"
          f"进度起点 {[p for w in GRAB.starts_for(77) for p in PUSH.starts_for(w)]}")


if __name__ == "__main__":
    main()
