"""固定旧稿出房格，枚举墙角横向修正量；只是在这一几何分支下的模型。"""

from fractions import Fraction as F

from ctcl.moments import Band, Flight, Linear, correct_right


def branches(open_contact=False):
    # i100..107，或一并开放 i108 的方向。第九步只算自由运动，再单列修正。
    old = (0, 0, 0, 0, 0, 1, 1, 0) + ((1,) if open_contact else ())
    f = Flight(0, F("241.03894"), len(old), tuple(range(len(old))))
    k0 = sum(old)
    shift = f.displacement_change(old)
    # 使用旧稿同事件位置，加上条件假设下的差分。不同入速、不同碰撞需重新建模。
    contact = shift.plus(F("595.5726"))
    exit_x = shift.plus(F("598.40594"))
    for correction, guard in correct_right(contact, clear=592 + 4, max_pixels=4):
        yield correction, f.window(
            Band("末速相同", Linear(0, count=1), k0, k0+1),
            guard,
            Band("出口格 598", exit_x.plus(correction), F("597.5"), F("598.5")),
        )


if __name__ == "__main__":
    for wide in (False, True):
        print("开放 i108" if wide else "固定 i108")
        for j, query in branches(wide):
            print(f"修正 {j} px:", ["".join(map(str, bits)) for bits in query.patterns()])
