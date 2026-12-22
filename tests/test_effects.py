from copy import deepcopy

import pytest

from ctcl.effects import page, query, summary


def sample(i, dx=0, dv=0, **changes):
    return dict(dict(tick=i, x=4*i+dx, y=30., vx=240+dv, vy=0., state="Normal",
                     ground=False, dashes=1), **changes)


def data():
    ref = dict(visit="v", revision="old", sampling="after", start=99, entry=sample(0),
               inputs=[""]*6, frames=[sample(i) for i in range(1,7)])
    new = dict(ref, revision="new", start=98, entry=sample(0,-1),
               frames=[sample(i,-1,ground=i==6) for i in range(1,7)])
    probes = [dict(i=3, move="R", frames=ref["frames"][:2]+[sample(i,.8,10) for i in range(3,7)]),
              dict(i=1, move="R", frames=[sample(i,.95,y=40 if i==5 else 30) for i in range(1,6)]),
              dict(i=6, move="L", frames=ref["frames"][:5])]
    return dict(reference=ref,replacement=new,source=page(ref)["source"],probes=probes)


def test_two_uses_one_page_and_costly_extrapolation():
    job = data()
    frozen = deepcopy(job)
    report = query(job)
    assert report["first"]=={"x":0,"ground":6} and report["at"]==5 and report["needed_dx"]==1
    assert report["world"]=="unknown" and report["outcome"]=="replay"
    assert [p["basis"] for p in report["suggestions"]]==["observed","unknown","after_read"]
    assert report["prioritized"]==1
    assert query(dict(job,keep_vx=True))["prioritized"]==0
    relaxed = query(dict(job,extend=True,keep_vx=True,limit=1))
    assert relaxed["prioritized"]==1 and relaxed["omitted"]==2
    first, = relaxed["suggestions"]
    assert first["i"]==1 and first["through"]==4 and first["stop"]==["y"]
    assert first["basis"]=="extrapolated" and first["residual"]==pytest.approx(.05)
    assert not query(dict(job,at=4))["past_break"]
    assert query(dict(job,at=6))["past_break"]
    assert query(dict(job,target_x=19))["prioritized"]==0
    assert "not requirements" in summary(page(job["reference"]))
    assert job==frozen


def test_missing_measurement_entry_break_and_wrong_source():
    job = data()
    job["replacement"]["frames"] = []
    assert query(job)["at"] is None
    assert all(x["basis"]=="unknown" for x in query(job)["suggestions"])
    job["replacement"]["entry"]["dashes"] = 0
    assert query(job)["branch"]==0
    with pytest.raises(ValueError):
        query(dict(job,at=1))
    job["reference"]["revision"] = "different"
    with pytest.raises(ValueError,match="source"):
        query(job)


def test_no_false_confidence_after_truncation_or_changed_vertical_motion():
    job = data()
    job["probes"][1]["frames"] = [sample(1,.9),sample(2,.91)]
    assert query(dict(job,extend=True))["suggestions"][1]["basis"]=="unknown"
    job["probes"][1]["frames"] = [sample(1,.9,vy=10)]
    row = query(dict(job,extend=True))["suggestions"][1]
    assert row["through"]==0 and row["stop"]==["vy"] and "dx" not in row
    job["probes"][1]["frames"] = [sample(1,.9),sample(2,.95),sample(3,.9)]
    assert query(dict(job,extend=True))["suggestions"][1]["basis"]=="unknown"


@pytest.mark.parametrize("change", [
    {"at":0},{"at":True},{"at":7},{"target_x":float("nan")},{"limit":-1},
    {"keep_vx":1},{"extend":"yes"},{"source":None},{"extra":False},
])
def test_reject_bad_query(change):
    with pytest.raises(ValueError):
        query(dict(data(),**change))


def test_alignment_and_probe_identity():
    for field,value in (("visit","other"),("inputs",["R"]*6),("sampling","before")):
        job = data()
        job["replacement"][field] = value
        with pytest.raises(ValueError):
            query(job)
    job = data()
    job["probes"].append(job["probes"][0])
    with pytest.raises(ValueError):
        query(job)
    job = data()
    job["probes"][0]["frames"][0] = sample(1,1)
    with pytest.raises(ValueError,match="prefix"):
        query(job)
