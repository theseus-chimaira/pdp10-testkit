#!/usr/bin/env sh
# Compile the project C sources to assembly with both PDP-10 compilers.
set -eu
cd "$(dirname "$0")"
exec python3 tools/run-source-tests.py "$@"
