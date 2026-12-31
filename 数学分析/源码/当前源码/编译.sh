#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="/Library/TeX/texbin:/usr/local/bin:$PATH"
bash 记号检查.sh .
python3 -B 源码检查.py
python3 -B 双册.py
if [[ "${1:-}" = "--final" ]]; then python3 -B 终稿复编.py; fi
python3 -B 核验.py
