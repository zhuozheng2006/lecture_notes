#!/usr/bin/env bash
# 在源码目录（或参数给出的目录）检查两版数集约定。
set -euo pipefail
python3 -B - "$@" <<'PY'
import re
import sys
from pathlib import Path

if len(sys.argv) > 2:
    raise SystemExit("用法　bash 记号检查.sh [源码目录]")
root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
files = [p for p in root.rglob("*.tex") if not any(
    x.startswith((".", "_")) for x in p.relative_to(root).parts)]
if not files:
    raise SystemExit(f"{root} 未找到 TeX 源码")
natural = r"(?:\\N(?![a-zA-Z])|\\mathbb\s*(?:\{N\}|N(?![a-zA-Z]))|ℕ)"
rules = [
    (r"自然数集含 0，去掉下标 0", r"_\s*(?:\{\s*0\s*\}|0(?!\d))"),
    (r"正整数集请写作 \Z_+", r"(?:\^|_)\s*\{?\s*(?:[+*]|\\ast|\\times|>\s*0)"),
    (r"自然数集从 0 开始", r"=\s*\\?\{?\s*1\s*[,，]\s*2"),
]
bad = 0
for f in sorted(files):
    for i, raw in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
        code = re.match(r"(?:\\.|[^\\%])*", raw)[0]
        for note, suffix in rules:
            if re.search(natural+r"\s*"+suffix, code):
                print(f"{f}:{i} {note}　{raw.strip()[:75]}")
                bad += 1
if bad:
    raise SystemExit(f"发现 {bad} 处需核对的数集记号")
print(r"自然数与正整数记号检查通过。")
PY
