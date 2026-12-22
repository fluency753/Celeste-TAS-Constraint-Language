"""把给智能体用的只读工具包组装出来。

    python tools/build_kit.py --out <输出目录> [--date 2026-12-21]

做四件事：
1. 从 ctcl/ 里取两类模块：核对过的公式（去掉其中没核对过的函数），和只做观测与算术的模块（OBSERVE）。
   把指向仓库其他文件的话换成包内的说法。
2. 加上 kit/ 里的说明、查询命令和例子；由 formulas.json 生成 FORMULAS.md；由例子生成自检用的期望输出。
3. 泄漏检查：包里不能出现房间编号、提交号、仓库地址、案例和结果目录的名字等。有一处就失败。
4. 写 VERSION（日期和内容指纹）。指纹只由包里的文件决定，不含仓库的提交号。

哪些函数算"核对过"以 results/verify/ 为准；这里的清单改动时，那边的表要先改。
"""

import argparse
import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 模块 → 要去掉的名字（"类.方法"或顶层名字）、要替换的原文（必须恰好出现一次，源码改了就会失败，逼着重新看一遍）。
VENDOR = {
    "float32.py": {"replace": [
        ("（阶段 0 实测得出，见 results/phase0/reveal.md）", "（对模拟器实测得出）"),
        ("最初我按\"每一步都舍入\"写，空中松开方向时的每帧减速算成 10.833355，模拟器给的是 10.833354，\n"
         "差在最后一位。改成上面的规则后，人类 1A 整章回放里 900 多帧横向速度逐位相同。\n"
         "这条规则的可信度是\"抽样过\"：只在这一次回放覆盖到的表达式上验证过。",
         "例：按\"每一步都舍入\"算，空中松开方向时的每帧减速是 10.833355，游戏里是 10.833354，差在最后一位。\n"
         "这条规则的可信度是\"抽样过\"。"),
        ("阶段 0 实测：速度 240", "实测：速度 240"),
    ]},
    "physics.py": {},
    "worksheet.py": {},
    "read_window.py": {},
    "shelf.py": {},
    "notebook.py": {},
    "milestones.py": {},
    "translate.py": {},
    "crossing.py": {},
    "surfaces.py": {},
    "constants.py": {"strip": ["SOURCE"], "replace": [
        ("每个数都带出处：开发者 2018 年公开的 Player.cs（NoelFB/Celeste，MIT 许可）。\n"
         "这里只记\"名字、字面值、行号\"，不拷贝源码。公开版是 2018 年的，和现行游戏\n"
         "可能有出入；能不能用于契约，以 docs/constants.md 里\"模拟器验过\"一栏为准。",
         "每个数记的是开发者公开的源码里的名字、字面值和行号。公开版和现行游戏可能有出入，\n"
         "这里只有被核对过的公式用到的那几个数可以直接信，其余仅供参考。"),
        ("真实的每帧时长见 docs/conventions.md。", "真实的每帧时长见 float32.py。"),
    ]},
    "moments.py": {"strip": ["correct_right"]},
    "landing.py": {"replace": [
        ("适用条件和反例见 results/verify/landing.md（对模拟器逐条核对过）。", "适用条件和反例见包根目录的 FORMULAS.md（对模拟器逐条核对过）。"),
        ("只在一个房间核对过，见上面的文档。", "只在一间恒定逆风的房间核对过。"),
    ]},
    "zip_phase.py": {"strip": ["Zip.position", "Zip.delay", "Zip.trigger_by", "Activation", "forecast"], "replace": [
        ("适用条件和反例见 results/verify/zip_phase.md（对模拟器逐帧核对过）。要点：",
         "适用条件和反例见包根目录的 FORMULAS.md（对模拟器逐帧核对过）。要点："),
        ("- position() 是理想式，在坐标很大的地方（核对到的是横坐标七万多的一块）会有一帧差 1 像素；\n"
         "  track() 按单精度一步步累加，核对过的 319 次触发全部逐帧相同。",
         "- track() 按单精度一步步累加，核对过的 319 次触发全部逐帧相同。"),
        ("        \"\"\"和 position() 同样的问题，按单精度一步步累加。\n\n"
         "        和理想式的区别：坐标大到单精度只剩 1/128 像素的分辨率时，目标值会正好落在半像素上，\n"
         "        这时往哪边取整要看上一步停在哪。核对到的例子：从 73704 到 73848 的块，第 19 次更新\n"
         "        理想式给 73732，游戏里是 73731。\n        \"\"\"",
         "        \"\"\"age 是触发之后实际执行的机关更新数（触发的那次是 0）。返回那次更新结束时块的整数位置。\n\n"
         "        只到第一次抵达终点，不含返程。按单精度一步步累加：坐标很大时目标值会正好落在半像素上，\n"
         "        往哪边取整要看上一步停在哪，所以不能用一个封闭的式子代替。\n        \"\"\""),
    ]},
    "bounce_block.py": {"replace": [
        ("适用条件和反例见 results/verify/bounce_block.md（对模拟器逐帧核对过）。", "适用条件和反例见包根目录的 FORMULAS.md（对模拟器逐帧核对过）。"),
    ]},
}

# 只读数、反推和比较，不含物理结论。包里的说明必须把它们和公式分开写。
OBSERVE = ("translate.py", "crossing.py", "surfaces.py", "shelf.py", "notebook.py", "read_window.py",
           "milestones.py", "worksheet.py")

# 包里任何文件都不许出现的东西。左边是正则，右边是为什么。
FORBIDDEN = [
    (r"(?<![0-9A-Za-z])[1-9][ABC](?![0-9A-Za-z])", "章节编号（如 4A）"),
    (r"(?<![0-9A-Za-z.])[a-z]{1,2}-[0-9]{2}[a-z]?(?![0-9])", "房间编号（如 a-02）"),
    (r"第\s*[0-9]+\s*(房|间房|个房间)", "房间序号"),
    (r"(?<![0-9a-f])(?=[0-9a-f]*[a-f])(?=[0-9a-f]*[0-9])[0-9a-f]{7,40}(?![0-9a-f])", "像提交号的十六进制串"),
    (r"github\.com|githubusercontent|https?://", "网址"),
    (r"(?i)upstream|上游|CelesteTAS|VampireFlower|NoelFB", "上游仓库"),
    (r"(?i)shekong|fluency|claude|fable|opus|gpt|atelier", "人名和模型名"),
    (r"cases/|results/|local/|docs/|harness/|contracts/|proofs/|spec/", "仓库里别的目录"),
    (r"题库|盲测|案例|交接|改进|省了?\s*[0-9]+\s*帧|少\s*[0-9]+\s*帧|(?<![0-9A-Za-z.\x22])[-−][0-9]{1,2}\s?f\b", "题目、案例和已知结果"),
    (r"人类\s*(TAS|稿|回放)|TAS\s*文件|\.tas\b", "人类 TAS"),
    (r"反编译|decompil|dnSpy|ILSpy|Celeste\.exe|\.dll\b", "反编译和程序文件"),
    (r"sim\.py|SimPool|run_many|track_fields|\.ckpt\b|\.state\b", "模拟器的接口"),
]
TEXT = (".py", ".md", ".json", ".txt", "")


def _node_span(node):
    start = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
    return start, node.end_lineno


def strip(source, names):
    """按名字去掉顶层函数、类、赋值，或"类.方法"。其余行原样保留。"""
    tree, spans = ast.parse(source), []
    for name in names:
        owner, _, attr = name.rpartition(".")
        body = tree.body
        if owner:
            cls = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == owner]
            if len(cls) != 1:
                raise SystemExit(f"找不到类 {owner}")
            body = cls[0].body
        hit = [n for n in body
               if getattr(n, "name", None) == attr
               or (isinstance(n, ast.Assign) and any(getattr(t, "id", None) == attr for t in n.targets))]
        if len(hit) != 1:
            raise SystemExit(f"要去掉的 {name} 应当恰好有一处，实际 {len(hit)} 处")
        spans.append(_node_span(hit[0]))
    lines = source.split("\n")
    for start, end in sorted(spans, reverse=True):
        del lines[start - 1:end]
        while start - 2 >= 0 and start - 1 < len(lines) and not lines[start - 2].strip() and not lines[start - 1].strip():
            del lines[start - 1]      # 不留下连续的空行堆
    out = "\n".join(lines)
    left = {n.id for n in ast.walk(ast.parse(out)) if isinstance(n, ast.Name)} \
        | {n.attr for n in ast.walk(ast.parse(out)) if isinstance(n, ast.Attribute)}
    for name in names:
        if name.rpartition(".")[2] in left:
            raise SystemExit(f"{name} 去掉以后还有代码在用它")
    return out


def future_annotations(source):
    """在模块说明之后加一行，让类型标注不在运行时求值（老一些的 Python 也能导入）。"""
    tree = ast.parse(source)
    first = tree.body[1] if isinstance(tree.body[0], ast.Expr) and len(tree.body) > 1 else tree.body[0]
    lines = source.split("\n")
    lines.insert(first.lineno - 1, "from __future__ import annotations\n")
    return "\n".join(lines)


def vendor(out):
    core = os.path.join(out, "ctk", "core")
    os.makedirs(core)
    with open(os.path.join(core, "__init__.py"), "w", encoding="utf-8", newline="\n") as f:
        names = "、".join(n[:-3] for n in OBSERVE)
        f.write(f'"""两类模块。\n\n只做观测和算术，不是物理结论：{names}。\n"""\n'
                "# 其余是核对过的公式，每条的适用条件见包根目录的 FORMULAS.md。\n")
    for name, rule in VENDOR.items():
        with open(os.path.join(ROOT, "ctcl", name), encoding="utf-8") as f:
            text = f.read()
        for old, new in rule.get("replace", []):
            if text.count(old) != 1:
                raise SystemExit(f"{name}：要替换的原文应当恰好出现一次，实际 {text.count(old)} 次：{old[:30]}…")
            text = text.replace(old, new)
        if rule.get("strip"):
            text = strip(text, rule["strip"])
        text = future_annotations(text)
        compile(text, name, "exec")
        with open(os.path.join(core, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)


def formulas_md(data):
    out = ["# 每条公式什么时候能信", "", data["about"], "", "## 几个词", ""]
    out += [f"- **{k}**：{v}" for k, v in data["terms"].items()]
    out += ["", "## 数的约定", ""] + [f"- {x}" for x in data["conventions"]]
    for x in data["formulas"]:
        out += ["", f"## {x['title']}（`{x['id']}`）", "", f"- 状态：{x['status']}", f"- 在哪：{x['where']}",
                f"- 回答什么：{x['answers']}", f"- 证据：{x['evidence']}", "", "**适用条件**（全部满足时和游戏逐位一致）", ""]
        out += [f"- {c}" for c in x["holds_when"]]
        if x.get("facts"):
            out += ["", "**用得上的事实**", ""] + [f"- {c}" for c in x["facts"]]
        out += ["", "**已知对不上的情形**", "", "| 情形 | 取到的规模 | 错的方向 | 原因 | 怎么办 |", "|---|---|---|---|---|"]
        out += [f"| {b['when']} | {b['seen']} | {b['direction']} | {b['cause']} | {b['do']} |" for b in x["breaks_when"]]
        out += ["", f"**宁宽勿错的版本**：{x['envelope']}"]
        if x.get("unverified"):
            out += ["", "**还没核对的**：" + "；".join(x["unverified"]) + "。"]
    return "\n".join(out) + "\n"


def files_of(out):
    for base, dirs, names in os.walk(out):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for name in sorted(names):
            yield os.path.join(base, name)


def _state_attributes(text):
    """Only real Python attribute reads, never file names in strings or comments."""
    lines = text.splitlines(keepends=True)
    starts = [0]
    for line in lines:
        starts.append(starts[-1]+len(line))
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return set()
    ends = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr == "state" and isinstance(node.ctx, ast.Load):
            i = node.end_lineno-1
            # AST offsets count UTF-8 bytes; the scanner matches Unicode characters.
            prefix = lines[i].encode("utf-8")[:node.end_col_offset].decode("utf-8")
            ends.add(starts[i]+len(prefix))
    return ends


def leak_check(out):
    found = []
    for path in files_of(out):
        if os.path.splitext(path)[1] not in TEXT:
            found.append((path, "不认识的文件类型", ""))
            continue
        with open(path, encoding="utf-8") as f:
            text = f.read()
        attrs = _state_attributes(text) if path.endswith(".py") and ".state" in text else set()
        for pattern, why in FORBIDDEN:
            for m in re.finditer(pattern, text):
                if m.group() == ".state" and m.end() in attrs:
                    continue
                found.append((os.path.relpath(path, out), why, text[max(0, m.start() - 12):m.end() + 12].replace("\n", " ")))
    return found


def fingerprint(out):
    h = hashlib.sha256()
    for path in files_of(out):
        if os.path.basename(path) == "VERSION":
            continue
        h.update(os.path.relpath(path, out).replace(os.sep, "/").encode() + b"\0")
        with open(path, "rb") as f:
            h.update(f.read() + b"\0")
    return h.hexdigest()


def _copy_text(src, dst):
    """Make a checkout with CRLF and one with LF produce the same shipped bytes."""
    with open(src, encoding="utf-8") as source, open(dst, "w", encoding="utf-8", newline="\n") as dest:
        shutil.copyfileobj(source, dest)
    shutil.copymode(src, dst)
    return dst


def build(out, date):
    if os.path.exists(out):
        if os.listdir(out):
            raise SystemExit(f"输出目录不是空的：{out}")
    else:
        os.makedirs(out)
    kit = os.path.join(ROOT, "kit")
    for name in ("README.md", "run.py", "formulas.json"):
        _copy_text(os.path.join(kit, name), os.path.join(out, name))
    for name in ("examples", "ctk"):
        shutil.copytree(os.path.join(kit, name), os.path.join(out, name), copy_function=_copy_text,
                        ignore=shutil.ignore_patterns("__pycache__"))
    vendor(out)
    with open(os.path.join(out, "formulas.json"), encoding="utf-8") as f:
        data = json.load(f)
    with open(os.path.join(out, "FORMULAS.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(formulas_md(data))
    cases = []
    for name in sorted(os.listdir(os.path.join(out, "examples"))):
        cmd = name.split(".")[0]
        with open(os.path.join(out, "examples", name), encoding="utf-8") as f:
            arg = json.load(f)
        run = subprocess.run([sys.executable, "-B", os.path.join(out, "run.py"), cmd, json.dumps(arg)],
                             capture_output=True, text=True, encoding="utf-8")
        if run.returncode != 0:
            raise SystemExit(f"例子 {name} 跑不通：{run.stdout}{run.stderr}")
        cases.append({"name": name, "cmd": cmd, "arg": arg, "expect": json.loads(run.stdout)})
    with open(os.path.join(out, "selftest.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(cases, f, ensure_ascii=False, indent=1)
    leaks = leak_check(out)
    if leaks:
        for path, why, around in leaks:
            print(f"泄漏检查不过：{path}：{why}：…{around}…", file=sys.stderr)
        raise SystemExit(1)
    with open(os.path.join(out, "VERSION"), "w", encoding="utf-8", newline="\n") as f:
        f.write(f"打包日期 {date}\n内容指纹 sha256 {fingerprint(out)}\n")
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--date", required=True, help="写进 VERSION 的日期，如 2026-12-21")
    a = p.parse_args()
    build(os.path.abspath(a.out), a.date)
    print("做好了：", os.path.abspath(a.out))
