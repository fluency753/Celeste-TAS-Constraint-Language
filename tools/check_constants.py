"""把 ctcl/constants.py 里的每个常数对 Player.cs 核对。

用法：
    python tools/check_constants.py 路径/Player.cs

Player.cs 不在本仓库里。来源、提交号和校验值见 ctcl.constants.SOURCE，
取文件的方法见 docs/constants.md。
核对三件事：文件校验值一致；每个常数所在行确实写着"名字 = 原文"；
按原文算出的值等于表里的值。
"""

import hashlib
import re
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ctcl import constants as K  # noqa: E402


def literal(text: str, known: dict) -> Fraction:
    """把源码里的右值算成分数。只认数字字面量、已知常数名和 + - * 。"""
    tokens = re.findall(r"[A-Za-z_]\w*|\d*\.?\d+f?|[+\-*]", text)
    expr = []
    for t in tokens:
        if t in "+-*":
            expr.append(t)
        elif re.fullmatch(r"\d*\.?\d+f?", t):
            expr.append(f"Fraction('{t.rstrip('f')}')")
        elif t in known:
            expr.append(f"Fraction({known[t].numerator}, {known[t].denominator})")
        else:
            raise ValueError(f"不认识的记号 {t!r}（原文 {text!r}）")
    return eval(" ".join(expr), {"Fraction": Fraction})  # 只含上面拼出的记号


def check(path: Path) -> list:
    problems = []
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != K.SOURCE["sha256"]:
        problems.append(f"文件校验值不一致：{digest}")
    lines = data.decode("utf-8", errors="replace").splitlines()
    if len(lines) != K.SOURCE["lines"]:
        problems.append(f"行数不一致：{len(lines)}")
    known = {}
    for c in K.CONSTS:
        src = lines[c.line - 1] if c.line <= len(lines) else ""
        want = f"{c.name} = {c.text};"
        if want not in src:
            problems.append(f"{c.name}: 第 {c.line} 行不是 {want!r}，而是 {src.strip()!r}")
            continue
        got = literal(c.text, known)
        if got != c.value:
            problems.append(f"{c.name}: 按原文算出 {got}，表里是 {c.value}")
        known[c.name] = c.value
    freeze = lines[K.DASH_FREEZE_LINE - 1]
    if "Celeste.Freeze(.05f)" not in freeze:
        problems.append(f"冲刺冻结：第 {K.DASH_FREEZE_LINE} 行不是 Celeste.Freeze(.05f)")
    return problems


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    found = check(Path(sys.argv[1]))
    for p in found:
        print("不一致：", p)
    print(f"核对 {len(K.CONSTS)} 个常数和 1 处冻结时长：", "全部一致" if not found else f"{len(found)} 处不一致")
    sys.exit(1 if found else 0)
