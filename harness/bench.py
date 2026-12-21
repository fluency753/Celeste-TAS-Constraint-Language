"""对拍一条契约。

    python -m harness.bench --contract air_horizontal --n 100000 --boundary 10000 --oracle 包.模块:函数 --out results/phase1/air_horizontal

做三件事：
1. 随机生成用例，契约的预测和模拟结果逐位比较，统计反例；
2. 同一批模拟结果拿去比"故意写错的版本"，每个写错的版本都必须被抓出来；
3. 有实数版的契约，量出实数版和模拟结果的最大偏差（误差带）。
"""

import argparse
import collections
import json
import random
import sys
import time
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import contracts  # noqa: E402
from harness import oracle as oracle_mod  # noqa: E402
from contracts.common import COMMON_DOMAIN  # noqa: E402
from harness.compare import first_difference  # noqa: E402


def _exact(pos, counter):
    return Fraction(pos) + Fraction(counter)


def real_deviation(contract, case, got, acc):
    """把实数版和模拟结果的偏差记进 acc[(名称, 帧数)] = 最大偏差。"""
    start, end = case["set"], got["end"]
    n = len(case["inputs"])
    if contract.NAME == "air_horizontal" and contract.in_fast_form(case):
        dx = abs(_exact(end["pos"][0], end["counter"][0]) - _exact(start["Position"][0], start["movementCounter"][0]))
        v_end = abs(Fraction(got["rows"][-1][2]))
        for ideal in (False, True):
            v, x = contract.real(case, ideal)
            tag = "理想常数" if ideal else "精确常数"
            acc[(f"末速度/{tag}", n)] = max(acc[(f"末速度/{tag}", n)], float(abs(v - v_end)))
            acc[(f"位移/{tag}", n)] = max(acc[(f"位移/{tag}", n)], float(abs(x - dx)))
    elif contract.NAME == "jump_vertical" and case["meta"]["kind"] == "ground":
        rise = _exact(start["Position"][1], start["movementCounter"][1]) - _exact(end["pos"][1], end["counter"][1])
        acc[("上升量/理想常数", n)] = max(acc[("上升量/理想常数", n)], float(abs(contract.real_rise(case) - rise)))
    elif contract.NAME == "dash_horizontal":
        dx = abs(_exact(end["pos"][0], end["counter"][0]) - _exact(start["Position"][0], start["movementCounter"][0]))
        for ideal in (False, True):
            tag = "理想常数" if ideal else "精确常数"
            acc[(f"位移/{tag}", n)] = max(acc[(f"位移/{tag}", n)], float(abs(contract.real_distance(case, ideal) - dx)))


def run(contract, orc, n_random, n_boundary, seed, chunk=4000, log=print):
    rng = random.Random(seed)
    sites = orc.sites()
    stats = collections.Counter()
    by_kind = collections.Counter()
    mutant_caught = collections.Counter()
    examples, env_examples = [], []
    dev = collections.defaultdict(float)
    frames = 0
    todo = [("随机", n_random), ("边界", n_boundary)]
    t0 = time.time()
    for label, total in todo:
        done = 0
        while done < total:
            size = min(chunk, total - done)
            cases = []
            for i, site in enumerate(sites):
                share = size // len(sites) + (1 if i < size % len(sites) else 0)
                cases += contract.generate(rng, site, share, boundary=(label == "边界"))
            results = orc.run(cases)
            for case, got in zip(cases, results):
                pred = contract.predict(case)
                diff = first_difference(pred, got)
                stats["用例"] += 1
                by_kind[(label, case["meta"].get("kind"), case["site"])] += 1
                if diff is None:
                    stats["逐位相同"] += 1
                    frames += len(pred["rows"])
                    real_deviation(contract, case, got, dev)
                    for name, wrong in contract.MUTANTS.items():
                        if first_difference(wrong(case), got) is not None:
                            mutant_caught[name] += 1
                elif diff[0] == "环境":
                    stats["出了适用范围（环境）"] += 1
                    if len(env_examples) < 20:
                        env_examples.append({"case": case, "why": diff[1:]})
                else:
                    stats["数值反例"] += 1
                    stats[f"数值反例/{diff[2]}"] += 1
                    if len(examples) < 40:
                        examples.append({"case": case, "frame": diff[1], "field": diff[2], "predicted": diff[3], "got": diff[4],
                                         "got_rows": got["rows"][max(0, diff[1] - 1):diff[1] + 2]})
            done += size
            log(f"  {contract.NAME} {label} {done}/{total}  反例 {stats['数值反例']}  环境 {stats['出了适用范围（环境）']}  {time.time() - t0:.0f}s")
    by_n = collections.defaultdict(dict)
    for (name, n), value in dev.items():
        by_n[name][n] = value
    return {
        "contract": contract.NAME, "title": contract.TITLE, "clock": contract.CLOCK, "domain": contract.DOMAIN,
        "common_domain": COMMON_DOMAIN,
        "seed": seed, "sites": [s["name"] for s in sites],
        "cases": stats["用例"], "bit_exact": stats["逐位相同"], "frames_bit_exact": frames,
        "counterexamples": stats["数值反例"], "out_of_domain": stats["出了适用范围（环境）"],
        "counterexample_fields": {k.split("/", 1)[1]: v for k, v in stats.items() if k.startswith("数值反例/")},
        "by_kind": {" / ".join(str(x) for x in k): v for k, v in sorted(by_kind.items(), key=str)},
        "mutants": {name: {"caught_in_cases": mutant_caught[name], "caught": mutant_caught[name] > 0} for name in contract.MUTANTS},
        "real_deviation_max": {name: max(d.values()) for name, d in by_n.items()},
        "real_deviation_by_frames": {name: {str(n): d[n] for n in sorted(d)} for name, d in by_n.items()},
        "examples": examples, "out_of_domain_examples": env_examples, "seconds": round(time.time() - t0, 1),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--contract", required=True, choices=sorted(contracts.ALL))
    ap.add_argument("--n", type=int, default=100000)
    ap.add_argument("--boundary", type=int, default=10000)
    ap.add_argument("--seed", type=int, default=20261220)
    ap.add_argument("--oracle", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    orc = oracle_mod.load(a.oracle)
    summary = run(contracts.ALL[a.contract], orc, a.n, a.boundary, a.seed)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    examples = {"counterexamples": summary.pop("examples"), "out_of_domain": summary.pop("out_of_domain_examples")}
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "examples.json").write_text(json.dumps(examples, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("contract", "cases", "bit_exact", "counterexamples", "out_of_domain", "mutants", "real_deviation_max", "seconds")}, ensure_ascii=False, indent=1))
    if hasattr(orc, "close"):
        orc.close()


if __name__ == "__main__":
    main()
