"""Change a working assumption without editing the original draft."""
import argparse
import json

from ctcl.notebook import explain
from . import reads
from .freedom import prepare


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--point", nargs=2, type=float, metavar=("X","Y"))
    parser.add_argument("--omit", action="append", choices=[r["name"] for r in reads()], default=[])
    parser.add_argument("--changed", action="append", choices=["diagonal","jump","second_dash"], default=[])
    parser.add_argument("--steps", type=int, choices=range(1,21), help="count free controls after input 55")
    parser.add_argument("--down", action="store_true", help="use the entry measured with down at input 55")
    parser.add_argument("--samples", type=int, default=0, help="show up to this many paired witnesses")
    args = parser.parse_args()
    if args.steps is not None:
        if args.changed or set(args.omit)-{"corner"} or args.point or args.samples<0:
            parser.error("control queries support --down, --omit corner and nonnegative --samples")
        y = (-68,.2504387,240,240) if args.down else (-68,.1671052,234.99998,234.99998)
        result = prepare((1004,.18055625,0), y, args.steps, release_corner=bool(args.omit))
        for axis in ("x","y"):
            if result[axis]:
                for field in ("witnesses","samples"):
                    result[axis].pop(field,None)
        result["witnesses"] = result["witnesses"][:args.samples]
        result["scope"] = "Conditional model, not game feasibility. Individual choices need a complete witness."
        print(json.dumps(result))
        return
    if args.down or args.samples:
        parser.error("--down and --samples require --steps")
    points = {"original":[1015.7778,-.9994]}
    if args.point:
        points["candidate"] = args.point
    print(json.dumps(explain(dict(reads=reads(),points=points,changed=args.changed,omit=args.omit)),indent=2))


if __name__=="__main__":
    main()
