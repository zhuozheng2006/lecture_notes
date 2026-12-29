#!/bin/sh
set -eu
exec python3 -B "$(dirname "$0")/编译.py" "$@"
