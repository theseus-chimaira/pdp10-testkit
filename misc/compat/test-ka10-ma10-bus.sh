#!/bin/sh
# Independent nominal MA10 bus regression; use the actual backing RAM.
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)
: "${TMPDIR:=$HOME/tmp}"
mkdir -p "$TMPDIR"
work=$(mktemp -d "$TMPDIR/ka10-ma10-bus.XXXXXXXX")
rtl=${FPDPGA_ROOT:-$root/../fpdpga}
tools=${DAIMOS_TOOLS_ROOT:-$root/../daimos-tools}
printf 'MA10 bus evidence: %s\n' "$work"
set -- "$root/misc/compat/ka10-ma10-bus.sv" \
    "$tools/rtl/p10perf-ka10-ma10.sv" \
    "$rtl/common/memory_16k.v" "$rtl/rtl/onchip_ram.v"
case ${MA10_TEST_SIMULATOR:-verilator} in
    verilator)
        verilator --binary --timing -Wno-fatal --top-module ka10_ma10_bus_test \
            -j 2 --Mdir "$work/obj" "$@" > "$work/build.log" 2>&1 || { cat "$work/build.log"; exit 1; }
        "$work/obj/Vka10_ma10_bus_test" > "$work/test.log" 2>&1 || { cat "$work/test.log"; exit 1; }
        ;;
    iverilog)
        iverilog -g2012 -s ka10_ma10_bus_test -o "$work/bus" "$@" \
            > "$work/build.log" 2>&1 || { cat "$work/build.log"; exit 1; }
        vvp "$work/bus" > "$work/test.log" 2>&1 || { cat "$work/test.log"; exit 1; }
        ;;
    *) echo 'MA10_TEST_SIMULATOR must be verilator or iverilog' >&2; exit 2;;
esac
cat "$work/test.log"
grep -qx 'MA10 bus: 16/16 PASS' "$work/test.log"
