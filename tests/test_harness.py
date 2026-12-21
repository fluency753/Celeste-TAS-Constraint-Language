"""对拍台自己的检查：拿契约当"假模拟器"，看对拍台该报的都报、不该报的不报。"""

import contracts
from harness import bench

SITE = {"name": "纸上场地", "air": {"x0": -320, "y0": -120, "w": 380, "h": 150},
        "ground": {"y": 100, "x_min": -300, "x_max": -200}}
quiet = lambda *a, **k: None  # noqa: E731


class FakeOracle:
    """用某个预测函数冒充模拟器。"""

    def __init__(self, truth, stop="done"):
        self.truth, self.stop = truth, stop

    def sites(self):
        return [SITE]

    def run(self, cases):
        out = []
        for case in cases:
            p = self.truth(case)
            out.append({"rows": p["rows"], "stop": self.stop, "events": [], "end": p["end"]})
        return out


def test_agrees_with_itself_and_catches_every_mutant():
    for contract in contracts.ALL.values():
        s = bench.run(contract, FakeOracle(contract.predict), 300, 3000, seed=1, log=quiet)
        assert s["cases"] == 3300 and s["bit_exact"] == 3300 and s["counterexamples"] == 0 and s["out_of_domain"] == 0
        assert all(m["caught"] for m in s["mutants"].values()), contract.NAME


def test_reports_counterexamples_when_truth_differs():
    for contract in contracts.ALL.values():
        wrong = next(iter(contract.MUTANTS.values()))
        s = bench.run(contract, FakeOracle(wrong), 300, 100, seed=1, log=quiet)
        assert s["counterexamples"] > 0, contract.NAME
        assert s["examples"], contract.NAME


def test_stopped_runs_count_as_out_of_domain_not_counterexamples():
    contract = contracts.ALL["air_horizontal"]
    s = bench.run(contract, FakeOracle(contract.predict, stop="death"), 50, 0, seed=1, log=quiet)
    assert s["out_of_domain"] == 50 and s["counterexamples"] == 0 and s["bit_exact"] == 0
