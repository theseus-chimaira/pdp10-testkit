#!/bin/sh
# Build the public native DAS resident/overlay pair. The source-owned
# packer verifies the final manifest and enforces the native RAM budget.
set -eu
: "${DAS_ROOT:?set DAS_ROOT}"
: "${DAIMOS_REPO:?set DAIMOS_REPO}"
: "${PDP10_PREFIX:?set PDP10_PREFIX}"
: "${TMPDIR:=$HOME/tmp}"
export TMPDIR
mkdir -p "$TMPDIR"
work=$(mktemp -d "$TMPDIR/das-native-overlay-v327.XXXXXXXX")
passed=0
trap 'if [ "$passed" = 1 ] && [ "${KEEP_WORK:-0}" = 0 ]; then rm -rf "$work"; else echo "DAS evidence: $work"; fi' EXIT
trap 'exit 1' HUP INT TERM
make -C "$DAS_ROOT" native PDP10_PREFIX="$PDP10_PREFIX" \
    DAIMOS_REPO="$DAIMOS_REPO" NATIVE_BUILD_DIR="$work"
test -s "$work/das.dxr"
test -s "$work/DOVL02"
"$PDP10_PREFIX/bin/dxrcheck" -q "$work/das.dxr"
# Never accept a resurrected phase chain in place of the public pair.
test ! -e "$work/das1.dxr"
test ! -e "$work/das2.dxr"
test ! -e "$work/das-legacy-driver-v1.dxr"
passed=1
echo 'native DAS resident and verified DOVL02 bundle: PASS'
