"""按旧稿推距和新通过时刻反查触发截止，不预测能否写出对应输入。"""

from ctcl.zip_phase import Zip


def main():
    block = Zip(3312, -2016, 24, 40, 3448, -2016)
    old_tick, old_x = 62, 3385
    travel = old_x - 4 - block.width - block.x
    due = old_tick-1
    print("旧稿贴块右侧，需要块横移", travel, "px")
    print("希望提前到更新", due, "时已取得该位移，最迟在更新", block.trigger_by(due, travel), "触发")
    for trigger in (39, 38):
        x, _ = block.position(due-trigger)
        print(f"更新 {trigger} 触发：块左沿 X{x}，贴块中心约 X{x+block.width+4}")
    print("只对原推距假设成立。实际脚高、余量、借速、后文仍要复验。")


if __name__ == "__main__":
    main()
