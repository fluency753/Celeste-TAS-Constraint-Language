"""不需要模拟器、游戏或历史答案。"""
import argparse

from . import BOUNCE, GRAB, HOP, PUSH, ROUTE, approach, finish, top_y


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prose", action="store_true", help="同一分段改为段落形式")
    parser.add_argument("--at", help="按段名查依赖，例：双借")
    args = parser.parse_args()
    if args.at:
        try:
            print("回看：", "、".join(ROUTE.upstream(args.at)))
            print("改动后复核：", "、".join(ROUTE.affected(args.at)))
        except KeyError:
            parser.error("段名不存在")
        return
    print(ROUTE.markdown(prose=args.prose))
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
