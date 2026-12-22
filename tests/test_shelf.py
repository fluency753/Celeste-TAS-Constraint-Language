from dataclasses import asdict

import pytest

from ctcl.crossing import Platform
from ctcl.shelf import bind, inspect, scan, workspace
from ctcl.translate import Observation


def visit():
    samples = [(24,5,60),(21,8,0),(18,8,90),(14,10,105)]
    return dict(frames=[asdict(Observation(i,x+.2,y,-120,v,"Normal",1,i==3))
                        for i,(x,y,v) in enumerate(samples,1)],
                fields=[dict(x=x,y=y,movementCounter=[.2,0]) for x,y,v in samples],
                terrain=dict(x=16,y=8,solids=["##"]),platforms=[])


def test_touch_then_depart_and_turn_off_a_dependency():
    original = visit()
    sheet = inspect(original)
    assert [(r["at"],r["event"]) for r in sheet["reads"]]==[(2,"touch")]
    original["fields"][-1]["x"] = 12
    original["frames"][-1]["x"] = 12.2
    sheet = inspect(original)
    assert [(r["at"],r["event"],r["phase"],r["side"]) for r in sheet["reads"]]==[
        (2,"touch","after","overlap"), (3,"pass","before","overlap"), (4,"pass","after","left")]
    assert sheet["reads"][0]["ground"] is False
    arg = dict(record=original,start=1,points={"shift":[25,None]})
    assert workspace(arg)["window"]["points"]["shift"]["status"]=="outside"
    assert workspace(dict(arg,until=3))["window"]["points"]["shift"]["status"]=="inside"
    assert workspace(dict(arg,stale_from=4))["window"]["points"]["shift"]["status"]=="unknown"
    assert workspace(dict(arg,omit=[sheet["reads"][-1]["name"]]))["window"]["points"]["shift"]["status"]=="inside"
    assert inspect(original)==sheet


def test_two_tops_at_the_same_height_share_the_before_read():
    frames = [Observation(i,18,y,0,60,"Normal",1,False) for i,y in enumerate((8,9),1)]
    fields = [dict(x=18,y=f.y,movementCounter=[0,0]) for f in frames]
    surfaces = [("solid",Platform("a",4,14,8)),("solid",Platform("b",22,30,8))]
    sheet = scan(frames,fields,surfaces)
    assert [r["at"] for r in sheet["reads"]]==[1,1,2,2]
    assert [r["side"] for r in sheet["reads"]]==["right","left"]*2
    assert len(bind(sheet,0,18))==4
    with pytest.raises(ValueError):
        scan(frames,fields,surfaces*2)


def test_missing_is_not_unconstrained():
    v = visit()
    v.pop("fields")
    report = workspace(dict(record=v,start=1))
    assert report["window"] is None and report["observations"]["missing"]==[2,3,4]
    v = visit()
    v.pop("terrain")
    assert not inspect(v)["terrain"] and inspect(v)["platforms"]
    assert workspace(dict(record=v,start=1))["window"] is None
    v["fields"][0]["x"] += 1
    with pytest.raises(ValueError):
        inspect(v)
