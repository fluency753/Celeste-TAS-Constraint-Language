"""契约库。每条契约是一个模块，提供 NAME、TITLE、DOMAIN、generate、predict、MUTANTS，部分还有 real。"""

from . import air_horizontal, dash_horizontal, jump_vertical

ALL = {m.NAME: m for m in (air_horizontal, jump_vertical, dash_horizontal)}
