"""不需要游戏或历史文件。默认只显示 D0。"""
import argparse
from pathlib import Path

from . import ROUTE


def document(prose=False):
    return ("# 7A · 五房分段稿 D0\n\n"
            "按实际进入顺序，局部坐标，Y 向下。i 含冻结，t 为房内计时。"
            "观测只对应改前单条模拟轨迹；用途是作者假设，不是必要条件。"
            "由 `python -m cases.summit_parent --export` 生成。\n\n"
            + ROUTE.markdown(prose=prose))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prose", action="store_true", help="同一组事实渲染为段落")
    mode.add_argument("--export", action="store_true", help="更新静态分段稿")
    mode.add_argument("--at", help="按段名查询回退关系")
    mode.add_argument("--after", action="store_true", help="含答案：仅揭晓后复算")
    args = parser.parse_args()
    if args.export:
        Path(__file__).with_name("route.md").write_text(document(), encoding="utf-8")
    elif args.at:
        try:
            print(ROUTE.focus(args.at))
        except KeyError:
            parser.error("段名不存在")
    elif args.after:
        from .link import links
        from .hold import drop
        horizontal = [q for q in links() if q.projected_x() >= 324.5]
        print("已知动作族的估计界；不能用于全局剪枝。")
        print(f"最宽松的第一块出梦 Y 上界：{max(l.max_y() for l in horizontal):.4f}")
        for y in (150.4165, 146.5513, 144.8013):
            matches = [(l.jump, l.steps) for l in horizontal if l.accepts(y)]
            short = [(l.jump, l.steps, h) for l in horizontal for h in range(1, l.steps-l.jump+1)
                     if l.accepts(y+drop(l, h))]
            print(f"Y={y} 满跳 (k,n) {matches}；提前松跳 (k,n,h) {short}")
    else:
        print(document(args.prose), end="")


if __name__ == "__main__":
    main()
