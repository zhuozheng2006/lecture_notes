#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="/Library/TeX/texbin:/usr/local/bin:$PATH"
bash 记号检查.sh .
python3 -B 源码检查.py
python3 -B 核验.py --installed
if [[ "${1:-}" == "--render" ]]; then
    mkdir -p .build/校样
    for name in 数学分析-讲义 数学分析-复习讲义
    do
        mutool draw -q -w 860 -o ".build/校样/$name-%02d.png" "../../$name.pdf" 1-6
    done
fi
