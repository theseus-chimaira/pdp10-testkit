#!/bin/sh
# Exercise the private and Linux libc byte-swap APIs in both include orders.
set -eu
src=${TS10_SOURCE:-$HOME/git/ts10}
cc=${CC:-cc}
tmp=${TMPDIR:-$HOME/tmp}
mkdir -p "$tmp"
work=$(mktemp -d "$tmp/ts10-byteswap-v1.XXXXXXXX")
trap 'rm -rf "$work"' EXIT HUP INT TERM
cat > "$work/check.c" <<'C'
#ifdef SYSTEM_FIRST
#include <byteswap.h>
#endif
#include "emu/defs.h"
#ifndef SYSTEM_FIRST
#include <byteswap.h>
#endif
#include "emu/byteswap.h"

int main(void)
{
    uint16 x = 0x1234U;
    uint32 y = 0x01234567U;
    uint64 z = 0x0123456789ABCDEFULL;
    if (ts10_bswap_16(x++) != 0x3412U || x != 0x1235U)
        return 1;
    if (ts10_bswap_32(y++) != 0x67452301U || y != 0x01234568U)
        return 2;
    if (ts10_bswap_64(z++) != 0xEFCDAB8967452301ULL
        || z != 0x0123456789ABCDF0ULL)
        return 3;
    if (ts10_bswap_16(0) || ts10_bswap_32(0) || ts10_bswap_64(0))
        return 4;
    if (ts10_bswap_16(0xFFFFU) != 0xFFFFU
        || ts10_bswap_32(0xFFFFFFFFU) != 0xFFFFFFFFU
        || ts10_bswap_64(0xFFFFFFFFFFFFFFFFULL) != 0xFFFFFFFFFFFFFFFFULL)
        return 5;
    if (bswap_16(x) != ts10_bswap_16(x)
        || bswap_32(y) != ts10_bswap_32(y)
        || bswap_64(z) != ts10_bswap_64(z))
        return 6;
    return 0;
}
C
for order in system-first ts10-first; do
    set --
    if [ "$order" = system-first ]; then set -- -DSYSTEM_FIRST; fi
    "$cc" -std=gnu99 -fgnu89-inline -O2 -Wall -Wextra -Werror "$@" \
        -I"$src/src" "$work/check.c" -o "$work/check-$order"
    "$work/check-$order"
done
echo 'PASS: TS10 private and libc byte swaps, both include orders'
