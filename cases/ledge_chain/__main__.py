"""Change a working assumption without editing the original draft."""
import argparse
import json

from ctcl.read_window import query
from . import reads


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--point", nargs=2, type=float, metavar=("X","Y"))
    parser.add_argument("--omit", action="append", choices=[r["name"] for r in reads()], default=[])
    parser.add_argument("--changed", action="append", choices=["diagonal","jump","second_dash"], default=[])
    args = parser.parse_args()
    points = {"original":[1015.7778,-.9994]}
    if args.point:
        points["candidate"] = args.point
    print(json.dumps(query(dict(reads=reads(),points=points,changed=args.changed,omit=args.omit)),indent=2))


if __name__=="__main__":
    main()
