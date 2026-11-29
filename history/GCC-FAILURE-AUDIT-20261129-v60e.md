# GCC historical failure audit, 2026-11-29 (v60e)

Source: workdir/full-sweep-current, 127267 cells overall, 85799 GCC.
The historical results are not overwritten. Original GCC failures:
2947 run_fail, 244 compile_fail, 65 link_fail, 25 policy_fail,
1 timeout (3282 total).

Exact replay with v60c reproduced all 244 compile failures and
65 link failures. The 17 compile-failing sources break down as:

- 88 cells: 920928-4.c (null-base member offsets), labels-3.c
  (GNU static label differences), 44 each. Compiler investigation
  required; do not weaken the original tests.
- 128 cells: eight kcc-ported inputs using compiler-specific syntax
  or language extensions. Determine equivalent portable coverage
  and ownership explicitly; no exclusion has been made.
- 20 cells: five inputs requiring hosted stdio/math interfaces.
- 8 cells: two C99 compile-only tests with incorrect language mode.
  Fixed by 4b29cf49, exact replay 8/8 PASS.

All 65 reproduced link failures require printf or vprintf. The
current freestanding buffered stdio does not provide these stream
interfaces. No stubs or new library API have been added.

Representative v60c runtime replay: one previously failing cell
per distinct failing source (102). 101 reproduced, one passed
(pdp10-original-prime-interval-v1.c, KS10 Os). This is not a
full runtime replay. GCC bfa8899c / testkit 497ddeac resolve all
44 historical strct-pack-1.c cells. Two new 44-cell regression
programs pass; 556-cell guard and installed 132-cell acceptance
both pass. See pdp10-doc TOOLCHAIN/GCC-PACKED-DOUBLE-TRANSPORT-20261129-V60D.MD.

No new policy/timeout replay, full matrix rerun or claim that all
remaining historical failures still reproduce. No KCC changes.

Evidence: $HOME/tmp/gcc-failure-audit-v60e.lckVueFD, including
compile_fail.tsv, link_fail.tsv, run_fail.tsv, compile-replay,
link-replay, runtime-representatives-v60e, c99-replay-v60e,
packed-stage-v60d-v2, packed-guards-v60d and packed-installed-v60d.
