import pytest

from ctcl.continuation import Receipt, evaluate
from ctcl.windows import Exit


CONTROL = Receipt((Exit("b", 9, 20), Exit("c", 53, 64)), "complete", 100)


def test_first_exit_need_not_improve_and_early_death_has_no_gain():
    cases = {
        (): CONTROL,
        ("J",): Receipt((Exit("b", 10, 21), Exit("c", 52, 63)), "complete", 99),
        ("R",): Receipt((Exit("b", 8, 19),), "death"),
        ("L",): Receipt((Exit("b", 9, 20), Exit("c", 52, 63)), "complete", 98),
        ("G",): Receipt((Exit("alt", 9, 20), Exit("c", 50, 61)), "complete", 97),
        ("K",): Receipt((), "exhausted"),
        ("X",): Receipt((Exit("b", 8, 19),), "unknown", reason="unsupported"),
    }
    results = list(evaluate(CONTROL, (), list(cases)[1:], cases.__getitem__))
    assert [r.chapter_gain for r in results] == [1, None, 2, 3, None, None]
    assert [r.shared_gains for r in results] == [(-1, 1), (1,), (0, 1), (), (), ()]


def test_inconsistent_receipts():
    with pytest.raises(ValueError):
        list(evaluate(CONTROL, (), [], lambda _: Receipt((), "death")))
    with pytest.raises(ValueError):
        Receipt((), "death", 20)
    with pytest.raises(ValueError):
        Receipt((), "complete")
    with pytest.raises(ValueError):
        Receipt((), "unknown")
    with pytest.raises(ValueError):
        Receipt(CONTROL.exits, "complete", 62)
    with pytest.raises(ValueError):
        Receipt((Exit("b", 2, 3), Exit("c", 2, 4)), "exhausted")
    with pytest.raises(ValueError):
        Receipt((Exit("b", 2, 3), Exit("c", 3, 2)), "exhausted")
