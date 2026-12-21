"""提供模拟结果的一方要实现的接口。

本仓库不含模拟器，也不含和具体模拟器通信的代码。要跑对拍，自己写一个类实现下面两个方法，
用 `--oracle 模块名:工厂函数` 交给 harness.bench。

sites() 返回若干"场地"，每个是一个字典：
    name    名字
    air     一块没有任何地形和实体的空矩形 {"x0", "y0", "w", "h"}（像素，y 向下为正）
    ground  一段上方净空至少 64 像素的平地 {"y", "x_min", "x_max"}（y 是站立时的纵坐标）

run(cases) 对每个用例返回一个字典：
    rows    每帧 (x, y, vx, vy, 状态名)，冻结帧也算一帧
    stop    "done" 表示按键正常用完；别的值表示中途停下（死亡、换房等）
    events  推演中发生的事件，空列表表示没有
    end     结束时的整数位置和余量 {"pos": [x, y], "counter": [cx, cy]}
用例的格式见 contracts/common.py。数值要是单精度原值，不能四舍五入过。
"""

from typing import Protocol


class Oracle(Protocol):
    def sites(self) -> list: ...

    def run(self, cases: list) -> list: ...


def load(spec: str):
    """spec 形如 "包.模块:函数"，调用该函数得到一个 Oracle。"""
    import importlib
    module, _, factory = spec.partition(":")
    return getattr(importlib.import_module(module), factory or "make")()
