#!/bin/sh
set -eu
. "$(dirname "$0")/aap-direct-testlib.sh"
aap_direct_run instruction-reference \
    "$aap/emu/pt.c" "$aap/emu/util.c" "$aap/emu/mem.c" "$aap/emu/threading.c" "$aap/tools/pdp6common.c"
