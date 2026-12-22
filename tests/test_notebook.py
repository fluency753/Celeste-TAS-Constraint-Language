from copy import deepcopy
import json
from pathlib import Path

import pytest

from ctcl.notebook import query


@pytest.fixture
def example():
    path = Path(__file__).resolve().parents[1]/"kit/examples/notebook.json"
    return json.loads(path.read_bytes())


def test_reading_is_independent_of_questions_or_replay(example):
    original = deepcopy(example)
    bare = query(dict(record=example["record"],view="both"))
    result = query(example)
    assert example==original
    assert all(bare[k]==result[k] for k in ("page","text","source"))
    assert result["work"]["window"]["bounds"]["x"]["low"]==9.5
    assert result["audit"]["first_shift_error"] is None
    assert result["audit"]["first_side_change"]==4
    assert result["audit"]["checks"][-1]["changed"]==["y","vy"]
    example["ask"].update(source=bare["source"],stale_from=3)
    trial = query(example)
    assert trial["page"]==bare["page"] and trial["audit"]["first_unknown"]==3
    assert trial["audit"]["first_side_change"]==4
    assert len(trial["work"]["window"]["pending"])==2
    example["record"]["revision"] = "later"
    with pytest.raises(ValueError,match="another source"):
        query(example)


def test_shift_failure_without_side_change_and_missing_suffix(example):
    example["trial"]["frames"][1]["x"] = 12
    example["trial"]["fields"][1]["x"] = 12
    example["trial"]["frames"].pop()
    example["trial"]["fields"].pop()
    audit = query(example)["audit"]
    assert audit["first_shift_error"]==2 and audit["first_side_change"] is None
    assert audit["first_unknown"]==4
    assert audit["checks"][-1]["side"] is None
    example["trial"]["frames"] = []
    example["trial"].pop("fields")
    assert query(example)["audit"]["x"] is None


def test_omission_does_not_change_the_record(example):
    baseline = query(example)
    example["ask"]["omit"] = [r["name"] for r in baseline["work"]["reads"]]
    result = query(example)
    assert result["work"]["window"] is None and not result["audit"]["checks"]
    assert result["page"]==baseline["page"]
    example["ask"]["omit"].append("nonexistent")
    with pytest.raises(ValueError):
        query(example)


def test_input_and_reference_safety(example):
    for k,v in (("visit","other"),("sampling","before")):
        with pytest.raises(ValueError):
            query(dict(example,trial=dict(example["trial"],**{k:v})))
    with pytest.raises(ValueError):
        query(dict(example,record=dict(example["record"],target=4)))
    with pytest.raises(ValueError):
        query(dict(example,trial=dict(example["trial"],fields=[])))
    with pytest.raises(ValueError):
        query(dict(example,ask=dict(start=1,stale_from=1)))
    with pytest.raises(ValueError):
        query(dict(example,ask=dict(start=1,omti=[])))
    with pytest.raises(ValueError):
        query(dict(record=example["record"],trial=example["trial"]))
    with pytest.raises(ValueError):
        query(dict(example,view="all"))
