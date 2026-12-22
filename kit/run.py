#!/usr/bin/env python3
"""入口：python3 run.py <命令> [JSON 或 @文件]。放在只读目录里也能跑，不写任何文件。"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ctk.cli import main  # noqa: E402

if __name__ == "__main__":
    # Piped JSON must not depend on the host's console code page.
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if stream is not None and not stream.isatty():
            stream.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
