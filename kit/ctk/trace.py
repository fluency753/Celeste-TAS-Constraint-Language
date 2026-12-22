"""拿一段逐帧记录对一遍公式：哪些帧公式和记录逐位相同，哪些帧不同、可能是什么原因。

用途：在用 air-* 命令之前，先看旧轨迹哪里符合投影。记录来自精确模拟器，由调用的人自己准备。
"原因"一栏是按现象猜的，只是线索，不是结论。
"""

from .core.float32 import f32
from .core.physics import air_step_x, air_step_y, move_axis


def parse_keys(keys):
    """'R,J' → (横向, 是否按着跳)。同时按左右算不按。J 和 K 都是跳。"""
    held = {k.strip().upper() for k in keys.split(",") if k.strip()} if isinstance(keys, str) else set(keys)
    move = (1 if "R" in held else 0) - (1 if "L" in held else 0)
    return move, bool(held & {"J", "K"}), held


def _state(row):
    return {"px": int(row["px"]), "cx": f32(row.get("cx", 0.0)), "vx": f32(row["vx"]),
            "py": int(row["py"]), "cy": f32(row.get("cy", 0.0)), "vy": f32(row["vy"]),
            "var_timer": None if row.get("var_timer") is None else f32(row["var_timer"]),
            "var_speed": f32(row.get("var_speed", 0.0)), "auto_jump": bool(row.get("auto_jump", False))}


def _same(a, b, tol):
    return a == b if tol == 0 else abs(a - b) <= tol


def _guess(prev, got, want, bad, held):
    """按现象猜原因。返回一句话。"""
    if all(got[k] == prev[k] for k in ("px", "cx", "vx", "py", "cy", "vy")):
        return "这一帧玩家没有更新（冻结帧、暂停、过场或慢动作）"
    if "vx" in bad and got["vx"] == 0 and want["vx"] != 0:
        return "横向撞到了东西，横速清零"
    if "vy" in bad and got["vy"] == 0 and got["cy"] == 0:
        return "落地" if want["vy"] > 0 else "撞到了顶"
    if "vy" in bad and got["vy"] in (-105.0, -160.0):
        return "这一帧起跳或蹬墙"
    if "vy" in bad and got["vy"] > 160:
        return "最大下落速度不是 160（按着下，或别的东西改了它）"
    if bad <= {"vy", "y"} and "vy" in bad and prev["vy"] > 0 and 0 < got["vy"] < want["vy"]:
        return "贴墙下滑：朝身边的墙按着方向，最大下落速度被压低"
    if "vx" in bad and abs(got["vx"]) > abs(want["vx"]) + 20:
        return "横速被直接改写（撞墙后的保速恢复、蹬墙、借速、冲刺等）"
    dx = (got["px"] + got["cx"]) - (want["px"] + want["cx"])
    dy = (got["py"] + got["cy"]) - (want["py"] + want["cy"])
    if bad == {"y"} and abs(dy + 0.6667) < 0.01:
        return "单向台上推：上升中身体和单向台重叠，每帧多上升约 0.667 像素"
    if "x" in bad and "vx" not in bad and got["cx"] == want["cx"] and 1 <= abs(got["px"] - want["px"]) <= 4 and got["vy"] < 0:
        return "顶角修正：上升时头顶蹭到墙角，被整像素挪开"
    if bad <= {"x", "y"} and (abs(dx) > 0.001 or abs(dy) > 0.001):
        if abs(dx - round(dx)) < 1e-4 and abs(dy - round(dy)) < 1e-4:
            return f"被会动的东西整像素带动（横 {round(dx)}，纵 {round(dy)}）"
        return f"有额外的位移（横 {dx:+.4f}，纵 {dy:+.4f} 像素）：可能是风，或被会动的东西带动"
    if "D" in held and "vy" in bad:
        return "按着下：快速下落改了最大下落速度"
    return "没有归因"


def check(start, frames, tol=0.0):
    """逐帧核对。start 是第一帧之前的状态；frames 每项是这一帧按的键和这一帧结束时的状态。"""
    prev, rows, clean, run_start = _state(start), [], [], None
    for i, row in enumerate(frames, 1):
        got = _state(row)
        move, jump, held = parse_keys(row.get("keys", ""))
        vx = air_step_x(prev["vx"], move)
        px, cx = move_axis(prev["px"], prev["cx"], vx)
        timers = [prev["var_timer"]] if prev["var_timer"] is not None else [0.0, f32(0.2)]
        best = None
        for t in timers:      # 没给可变跳计时的话，按"已经到时"和"还在计时"各试一次
            vy, _ = air_step_y(prev["vy"], jump, prev["auto_jump"], t, prev["var_speed"] or prev["vy"])
            py, cy = move_axis(prev["py"], prev["cy"], vy)
            want = {"px": px, "cx": cx, "vx": vx, "py": py, "cy": cy, "vy": vy}
            bad = set()
            if not _same(got["vx"], vx, tol):
                bad.add("vx")
            if not _same(got["vy"], vy, tol):
                bad.add("vy")
            if got["px"] != px or not _same(got["cx"], cx, tol):
                bad.add("x")
            if got["py"] != py or not _same(got["cy"], cy, tol):
                bad.add("y")
            if best is None or len(bad) < len(best[1]):
                best = (want, bad)
        want, bad = best
        if bad:
            rows.append({"frame": i, "differs": sorted(bad), "formula": want,
                         "recorded": {k: got[k] for k in want}, "guess": _guess(prev, got, want, bad, held)})
            if run_start is not None:
                clean.append([run_start, i - 1])
                run_start = None
        elif run_start is None:
            run_start = i
        prev = got
    if run_start is not None:
        clean.append([run_start, len(frames)])
    return {"frames": len(frames), "matching": len(frames) - len(rows), "clean_runs": clean, "mismatches": rows,
            "note": "clean_runs 只表示所给位置与速度在指定容差内吻合。计时缺失时逐步试两种值；"
                    "不保证整段或改键后仍满足前提。guess 只是线索。"}
