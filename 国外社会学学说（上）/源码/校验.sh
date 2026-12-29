#!/bin/sh
set -eu
exec python3 -B "$(dirname "$0")/校验.py" "$@"
