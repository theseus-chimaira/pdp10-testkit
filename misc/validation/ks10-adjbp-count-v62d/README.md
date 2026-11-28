# Open KS10 ADJBP count-width defect

This is a manual diagnostic, not an accepted passing matrix test.
Run from the pdp10-testkit root:

    export TMPDIR=${TMPDIR:-$HOME/tmp}
    mkdir -p "$TMPDIR"
    work=$(mktemp -d "$TMPDIR/ks10-adjbp-count-v62d.XXXXXX")
    "$PDP10_PREFIX/bin/p10run" --machine ks10 --mode deposit \
        --exec-mode step --step-limit 1000000 --timeout 15 \
        --workdir "$work" --name adjbp-count-v62d \
        --expect __test_exit=0 \
        --expect positive=331100201000 \
        --expect negative=331100601000 \
        support/crt0-upstream-v1.s \
        misc/validation/ks10-adjbp-count-v62d/probe-v62d.s

The raw starting pointer is 331100001000 (octal): P=27, S=9,
local word address 01000. Each adjustment is +/- 2^18 bytes,
or +/- 2^16 words with four bytes per word. No assembler POINT
expression or compiler optimization is involved.

Observed installed KS10 simulator: both result words are unchanged
(331100001000). Expected positive=331100201000 and
negative=331100601000. The installed simulator fails this diagnostic.

The current sims/PDP10/kx10_cpu.c ADJBP case uses RSIGN and RMASK
to interpret the adjustment accumulator, retaining only an 18-bit
count. DEC Processor Reference Manual (June 1982), sections
2-89 to 2-90, specifies the signed accumulator count, not the
right half. A separate simulator repair needs to examine local and
global pointer forms, sign, count boundaries and the exceptional
minimum signed count before accepting a change.

This is relevant to the isolated KS10 optimized 960321-1.c failure,
but that causal relationship still needs a matched corrected
simulator replay. No simulator or pointer-folding source was
changed in v62d.
