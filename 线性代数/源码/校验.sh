#!/usr/bin/env bash
# 在已有两册、日志和目录的构建目录运行。新课程通常直接用 bash 编译.sh。
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
exec python3 -B "$here/校验.py" "$@"
