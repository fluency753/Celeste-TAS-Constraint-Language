"""给智能体用的只读工具包：能组装、不泄漏、自检通过、穷举和逐条硬算一致。"""
import json
import os
import random
import shutil
import stat
import subprocess
import sys
from itertools import product

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_kit  # noqa: E402


@pytest.fixture(scope="module")
def kit(tmp_path_factory):
    out = str(tmp_path_factory.mktemp("kit") / "ctk-kit")
    build_kit.build(out, "2000-01-01")
    sys.path.insert(0, out)
    # 下面有几项会直接导入包里的模块。不关掉缓存，测试自己会在包里留下 __pycache__，后面查目录内容的两项就会失败。
    before, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    yield out
    sys.dont_write_bytecode = before
    sys.path.remove(out)


def run(kit, *args):
    done = subprocess.run([sys.executable, "-B", os.path.join(kit, "run.py"), *args], capture_output=True, text=True, encoding="utf-8")
    return done.returncode, done.stdout


def test_selftest_and_every_example(kit):
    code, out = run(kit, "selftest")
    assert code == 0 and json.loads(out)["failed"] == []
    assert json.loads(out)["cases"] == len(os.listdir(os.path.join(kit, "examples"))) >= 7
    assert run(kit, "no-such-command")[0] == 2
    code, out = run(kit, "air-reach", '{"start": {"px": 0, "vx": 0}, "frames": 500}')
    assert code == 1 and "error" in json.loads(out)


def test_piped_json_is_utf8_even_with_legacy_stdio(kit):
    with open(os.path.join(kit, "examples", "milestones.json"), encoding="utf-8") as f:
        request = json.load(f)
    request["reads"][0]["name"] = "第一处"
    result = subprocess.run([sys.executable, "-B", os.path.join(kit, "run.py"), "milestones", "-"],
                            input=json.dumps(request, ensure_ascii=False), capture_output=True,
                            encoding="utf-8", env=dict(os.environ, PYTHONIOENCODING="ascii"), check=True)
    assert json.loads(result.stdout)["names"][0] == "第一处"


def test_kit_normalizes_checkout_line_endings(kit, tmp_path):
    for path in build_kit.files_of(kit):
        with open(path, "rb") as src:
            assert b"\r" not in src.read()
    source = tmp_path / "mixed.txt"
    target = tmp_path / "copy.txt"
    source.write_bytes("第一处\r\nsecond\n".encode())
    build_kit._copy_text(source, target)
    assert target.read_bytes() == "第一处\nsecond\n".encode()


def test_incomplete_before_hit_is_not_earliest_or_empty(kit, monkeypatch):
    from ctk import air, cli

    actual = air.reach_x
    def bounded(start, n, spec):
        if n == 2:
            raise air.TooMany("limit")
        return actual(start, n, spec)
    monkeypatch.setattr(air, "reach_x", bounded)
    def query(span):
        return cli.cmd_air_reach(dict(start=dict(px=0, vx=0), frames=span))
    unknown = query(2)
    assert unknown["status"] == "unknown" and unknown["first_found"] is None
    result = query([2, 3])
    assert result["status"] == "unknown" and result["earliest"] is None
    assert result["first_found"] == 3 and result["incomplete_frames"] == [2]
    assert query([1, 3])["earliest"] == 1
    assert cli.cmd_air_reach(dict(start=dict(px=0, vx=0), frames=1, x=dict(final=[9, 9])))["status"] == "empty"


def test_no_repress_keeps_control_memory_until_the_end(kit):
    from ctk import air, cli

    start = dict(px=0, py=0, vx=0, vy=-90)
    for n in range(1, 9):
        for held in (True, False):
            expected = {}
            for k in range(n+1 if held else 1):
                y = air.run(start, [(0, i < k) for i in range(n)])[-1]
                end = tuple(y[key] for key in ("py", "cy", "vy", "var_timer"))
                expected[end] = expected.get(end, 0)+1
            result, layers, hits = air.reach_y(start, n, {"initial_held": held})
            assert {s: data[2] for s, data in hits.items()} == expected
            assert result["plans"] == (n+1 if held else 1)
            for state in hits:
                plan = air.backtrack(layers, state)
                assert plan == sorted(plan, reverse=True)
    q = dict(start=dict(start, vy=0, cy=-.0625), frames=2, x=dict(moves=[0]),
             y=dict(final=[1, 1], min_vy=22, max_vy=23))
    assert cli.cmd_air_reach(q)["by_frames"]["2"]["samples"] == [["1", "1,J"]]
    q["y"]["initial_held"] = True
    assert cli.cmd_air_reach(q)["status"] == "empty"
    with pytest.raises(ValueError):
        cli.cmd_air_reach(dict(q, start={"px": 0, "vx": 0}))
    with pytest.raises(ValueError):
        cli.cmd_air_reach(dict(q, x={"moves": [0, 0]}))


def test_large_landing_domain_is_unknown_not_zero(kit):
    from ctk import cli
    query = dict(flight=dict(x=0, vx=400, steps=24), fall=dict(y=0, vy=0),
                 platform=dict(left=20, right=30, top=10))
    result = cli.cmd_landing(query)
    assert result["status"] == "unknown" and result["count"] is None
    query["holds"] = []
    with pytest.raises(ValueError):
        cli.cmd_landing(query)


def test_unverified_functions_are_not_shipped(kit):
    core = os.path.join(kit, "ctk", "core")
    assert sorted(os.listdir(core)) == ["__init__.py", "bounce_block.py", "constants.py", "crossing.py", "float32.py",
                                         "landing.py", "milestones.py", "moments.py", "notebook.py", "physics.py",
                                         "read_window.py", "shelf.py", "surfaces.py", "translate.py", "worksheet.py",
                                         "zip_phase.py"]
    text = {n: open(os.path.join(core, n), encoding="utf-8").read() for n in os.listdir(core)}
    assert "def track" in text["zip_phase.py"] and "def touches" in text["zip_phase.py"]
    for gone in ("def position", "def delay", "def trigger_by", "def forecast", "class Activation"):
        assert gone not in text["zip_phase.py"]
    assert "correct_right" not in text["moments.py"] and "SOURCE" not in text["constants.py"]
    assert not os.path.exists(os.path.join(kit, "ctk", "core", "flight_check.py"))


def test_formulas_and_observations_are_kept_apart(kit):
    with open(os.path.join(kit, "README.md"), encoding="utf-8") as f:
        text = f.read()
    formulas, _, rest = text.partition("**第二部分，只做观测和算术：**")
    table = rest.split("\n## ")[0]
    for name in ("outline", "notebook", "read-window", "milestones", "worksheet"):
        assert f"| `{name}` |" in table and f"| `{name}` |" not in formulas
    for name in ("trace-check", "air-run", "air-reach", "landing", "zip", "bounce"):
        assert f"| `{name}` |" in formulas and f"| `{name}` |" not in table
    core = os.path.join(kit, "ctk", "core")
    with open(os.path.join(core, "__init__.py"), encoding="utf-8") as f:
        intro = f.read()
    with open(os.path.join(kit, "FORMULAS.md"), encoding="utf-8") as f:
        listed = f.read()
    for module in build_kit.OBSERVE:
        assert os.path.exists(os.path.join(core, module)) and module[:-3] in intro
        assert f"core/{module}" not in listed


def test_outline_distinguishes_no_observation_from_no_contact(kit):
    from ctk.outline import outline
    with open(os.path.join(kit, "examples", "outline.json"), encoding="utf-8") as f:
        q = json.load(f)
    report = outline(q)
    assert report["coverage"] == {"no_entry":1, "air_x":2, "special_state":1}
    assert report["segments"][1]["controls"]["forced"] == [2]
    assert report["segments"][1]["crossings"][0]["input"] == 3
    boundary, = report["descent"]["boundaries"]
    assert (boundary["input"], boundary["after_overlap"], boundary["clear_left"]) == (3,False,18)
    assert not report["descent"]["has_tiles"]
    info = outline(dict(q, assumed_tops=q["platforms"], platforms=None))
    assert info["descent"]["has_assumed"] and not info["descent"]["has_one_way"]
    assert info["descent"]["boundaries"] == [dict(boundary,kind="assumed")]
    assert info["segments"][1]["crossings"] is None
    tile_only = outline(dict(q, platforms=[], terrain=dict(x=22, y=17, solids=["##"])))
    assert tile_only["descent"]["boundaries"][0]["kind"] == "solid"
    assert outline(dict(q, platforms=[]))["segments"][1]["crossings"] == []
    q["fields"][1]["x"] += 1
    with pytest.raises(ValueError):
        outline(q)
    q.pop("fields")
    assert outline(q)["descent"] is None
    unobserved = outline(q)["segments"][1]
    assert unobserved["controls"] is None and unobserved["crossings"] is None


def test_time_indexed_checks_preserve_multiplicities(kit):
    from ctcl.milestones import query
    with open(os.path.join(kit, "examples", "milestones.json"), encoding="utf-8") as f:
        example = json.load(f)
    code,out = run(kit, "milestones", json.dumps(example))
    assert code == 0 and json.loads(out) == query(example)
    assert json.loads(out)["patterns"] == 11 and json.loads(out)["split"] == 1


@pytest.mark.parametrize("command",["notebook","read-window"])
def test_working_queries_match_public_modules(kit,command):
    from ctcl import notebook

    with open(os.path.join(kit, "examples", command+".json"), encoding="utf-8") as f:
        example = json.load(f)
    code,out = run(kit, command, json.dumps(example))
    query = notebook.query if command=="notebook" else notebook.explain
    assert code==0 and json.loads(out)==json.loads(json.dumps(query(example)))


def test_leak_check_catches_planted_text(kit, tmp_path):
    assert build_kit.leak_check(kit) == []
    copy = str(tmp_path / "copy")
    shutil.copytree(kit, copy)
    planted = ["在 4A 那间房", "房间 a-02 里", "提交 ae879f4 之后", "见 results/verify", "这里省 2 帧", "照着人类 TAS 改", "题库里的题"]
    for i, line in enumerate(planted):
        path = os.path.join(copy, f"note{i}.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(line + "\n")
        assert [hit for hit in build_kit.leak_check(copy) if hit[0] == f"note{i}.md"], line
        os.remove(path)
    assert build_kit.leak_check(copy) == []


def test_snapshot_names_remain_forbidden_next_to_attribute_reads(tmp_path):
    path = tmp_path / "fields.py"
    path.write_text('label = "字段", row.state\n', encoding="utf-8")
    assert build_kit.leak_check(str(tmp_path)) == []
    path.write_text('x = row.state, "snapshot.state"  # room.state\n', encoding="utf-8")
    assert len(build_kit.leak_check(str(tmp_path))) == 2
    (tmp_path / "info.json").write_text('{"name": "snapshot.state"}', encoding="utf-8")
    assert len(build_kit.leak_check(str(tmp_path))) == 3


def test_runs_from_a_read_only_directory(kit, tmp_path):
    if os.name == "nt":
        pytest.skip("只在类 Unix 上测只读目录")
    copy = str(tmp_path / "ro")
    shutil.copytree(kit, copy)
    for base, dirs, names in os.walk(copy):
        for n in names:
            os.chmod(os.path.join(base, n), stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
        os.chmod(base, stat.S_IRUSR | stat.S_IXUSR)
    try:
        code, out = run(copy, "selftest")
        assert code == 0 and json.loads(out)["failed"] == []
        assert not any("__pycache__" in base for base, _, _ in os.walk(copy))
    finally:
        for base, dirs, names in os.walk(copy):
            os.chmod(base, stat.S_IRWXU)


def test_enumeration_matches_brute_force(kit):
    """两轴分开、带剪枝的穷举，和把每种按法老老实实算一遍，得到的到达状态和按法数必须一样。"""
    from ctk import air
    rng = random.Random(20261221)
    for _ in range(40):
        n = rng.randint(1, 7)
        start = {"px": rng.randint(-50, 50), "cx": rng.uniform(-0.5, 0.5), "vx": rng.uniform(-330, 330),
                 "py": rng.randint(-50, 50), "cy": rng.uniform(-0.5, 0.5), "vy": rng.uniform(-190, 158),
                 "var_timer": rng.choice([0.0, rng.uniform(0, 0.2)]), "var_speed": -105.0, "auto_jump": rng.random() < 0.3}
        xs, ys = {}, {}
        for moves in product((-1, 0, 1), repeat=n):
            row = air.run(start, [(m, 0) for m in moves])[-1]
            key = (row["px"], row["cx"], row["vx"])
            xs[key] = xs.get(key, 0) + 1
        for held in product((0, 1), repeat=n):
            row = air.run(start, [(0, h) for h in held])[-1]
            key = (row["py"], row["cy"], row["vy"], row["var_timer"])
            ys[key] = ys.get(key, 0) + 1
        target = rng.choice(sorted(k[0] for k in xs)) + rng.randint(-1, 1)
        want = {k: v for k, v in xs.items() if target <= k[0] <= target + 1}
        res, layers, hits = air.reach_x(start, n, {"final": [target, target + 1]})
        assert {k: v[2] for k, v in hits.items()} == want and res["feasible"] == bool(want)
        if want:
            plan = air.backtrack(layers, sorted(hits)[0])
            row = air.run(start, [(m, 0) for m in plan])[-1]
            assert (row["px"], row["cx"], row["vx"]) == sorted(hits)[0]
        else:
            far = max(k[0] + k[1] for k in xs)
            near = min(k[0] + k[1] for k in xs)
            assert res["farthest"] == far and res["nearest"] == near
        res, layers, hits = air.reach_y(start, n, {})
        assert {k: v[2] for k, v in hits.items()} == ys


def test_shipped_formulas_equal_the_repository_ones(kit):
    from ctcl import bounce_block as b0, physics as p0, zip_phase as z0
    from ctk.core import bounce_block as b1, physics as p1, zip_phase as z1
    from ctcl.worksheet import query
    from ctk.core.worksheet import query as shipped
    with open(os.path.join(kit, "examples", "worksheet.json"), encoding="utf-8") as f:
        sheet = json.load(f)
    assert shipped(sheet) == query(sheet)
    rng = random.Random(7)
    for _ in range(2000):
        v, m = rng.uniform(-400, 400), rng.choice((-1, 0, 1))
        assert p0.air_step_x(v, m) == p1.air_step_x(v, m)
        args = (rng.uniform(-200, 200), rng.random() < .5, rng.random() < .3, rng.choice([0.0, 0.1]), -105.0)
        assert p0.air_step_y(*args) == p1.air_step_y(*args)
        pos = (rng.randint(-99999, 99999), rng.uniform(-.5, .5), rng.uniform(-400, 400))
        assert p0.move_axis(*pos) == p1.move_axis(*pos)
    for _ in range(50):
        box = (rng.randint(-80000, 80000), rng.randint(-9000, 9000), 8 * rng.randint(1, 6), 8 * rng.randint(1, 6))
        to = (box[0] + rng.randint(-200, 200), box[1] + rng.choice([0, rng.randint(-200, 200)]) or box[1] + 8)
        if to != box[:2]:
            assert [z0.Zip(*box, *to).track(a) for a in range(38)] == [z1.Zip(*box, *to).track(a) for a in range(38)]
        px = box[0] + rng.randint(-3, box[2] + 3)
        one, two = b0.Block(*box).bounce(px, box[1]), b1.Block(*box).bounce(px, box[1])
        assert one.dir == two.dir and one.last_age == two.last_age
        assert all(one.position(a) == two.position(a) and one.lift(a) == two.lift(a) for a in range(one.last_age + 1))
