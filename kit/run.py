#!/usr/bin/env python3
"""入口：python3 run.py <命令> [JSON 或 @文件]。放在只读目录里也能跑，不写任何文件。"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ctk.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
