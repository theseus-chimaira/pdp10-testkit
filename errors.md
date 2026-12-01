# PDP-10 outstanding compiler matrix errors

Audit v1, 2026-11-30. **REPLAY COMPLETE**.

Scope: historical matrix failures and incomplete cells, not a new full sweep.
No source, oracle, compiler binary or matrix change was made during this audit.
Status is an observation, not a root-cause attribution. Assembler/compiler defects take precedence.

## Repair order and native KCC memory constraint (2026-11-30)

Repair KCC before GCC. Resolve compilation and link failures first,
then code-generation and diagnostic policy failures. Leave guest runtime
failures and execution timeouts until last. Prioritize actual assembler
and compiler defects over missing hosted-library facilities and invalid
test assumptions. Preserve all registered unsupported KCC cells and the
original audit evidence; never count unsupported cells as passing.

Do not revert or undo the ongoing native compiler phase memory work.
Each phase must ultimately operate within 65536 36-bit words, including
code, data, BSS, stack, heap, allocation overhead and buffers, with the
actual load layout and OS reservation accounted for. The documented 56K
static working target remains in effect; 60K static is only a milestone.
Measure image plus BSS for native-affecting repairs, keep phase-specific
pruning and compact/streamed representations, and verify peak live memory
on the 64K target separately. Static size alone is not proof of fit.

Reference: pdp10-doc/TOOLCHAIN/KCC-KIR-STREAM-20261129-V65B.MD,
compiler 26471a9 (ancestor of the audit compiler e3d97f9).
Documented image+BSS words: KCC/KCPP 34952, KPARSE 61059,
KGEN 61203, KOPT 28547. These are historical measurements, not a new
measurement of e3d97f9. Native execution on a 256K configuration passed
the documented limited probes; 64K execution and peak memory are open.

## Repair increment v65d (2026-11-30)

The audit below and its original manifests are a frozen baseline.
KCC link replay: 40 exact cells, 32 pass, 8 link_fail. The standalone
test runner now selects real console output providers and compiles the
adapter with the same compiler/ABI as the formatter. No original
runtime-failure cohort was replayed. The KCC vprintf const declaration
was corrected in KCC 5d461d9; no compiler-phase implementation changed.
22 KCC and 44 GCC console regression cells passed with exact console
transcripts; 320 prototype checks passed, including on the installed
header. GCC implementation and existing GCC matrix cells are unchanged.
All previously unsupported cells remain unsupported.

Remaining historical KCC failures: 484 (82 compile, 8 link, 260 policy,
133 runtime, 1 timeout). GCC baseline remains 2280; combined 2764.
The remaining link errors are stdout (4), stderr (2), and
__builtin_printf (2). The 44 symbolic integer initializer compile
failures require full-word relocation support; retain the diagnostics
until that support exists. No native compiler rebuild or new native
memory measurement was performed for this header/testkit-only repair.

Transition manifest: manifests/PDP10-KCC-LINK-REPLAY-20261130-v65d.tsv.
Local evidence: $TMPDIR/kcc-link-console-v65d.RI9VyL41/ (replay-v1,
oracle-v2, gcc-guard-v1, prototypes-v1.log, install-v65d).
The replay used the source-matched e3d97f9 staged executable; only
the corrected header was installed into PDP10_PREFIX, not a new binary.
See pdp10-doc/TOOLCHAIN/KCC-STANDALONE-CONSOLE-20261130-V65D.MD.

## Repair increment v65e (2026-11-30)

The active DAIMOS integrated DOBJ1 reader/writer lacked the v61q
relocation-kind checks present in the retired standalone tools.
DAIMOS 445b65c9 restores host and native validation (kinds 1..4 only).
Host replay: 58 checks passed; the old integrated tools accepted 28
invalid consumer/record combinations. Native reader: 8/8 CPU/mode
runs passed; the old reader failed the first negative control.
The registered tests now target the active DAIMOS toolchain.

KCC ec8d297 fixes Unix-hosted filename parsing through dot-containing
directories, including ./ and ../, discovered during native reader
testing. Ten path cases and three missing-module guards passed; five
old cases failed. All 22 console transcript regression cells passed.
The installed host binary was updated; native phase sources/images
are unchanged by the HOST_UNIX-only fix.

No new historical matrix failures are marked repaired; the v65d
remaining KCC count is still 484. No unsupported cells changed.
The 44 full-word symbolic initializer cases remain blocked. The
existing DXR1/2 right-half map and MRES1 independent halfword map
cannot express full-word addition; fixed-base linking is a separate
contract. The current MRES link path also emits an auxiliary DXR, so
a blanket rejection of LH18 relative DXR output was not applied.
See pdp10-doc/TOOLCHAIN/KCC-RELOCATION-PREREQUISITES-20261130-V65E.MD.
Evidence: $TMPDIR/dobj-relocation-v65e.kILPufoI/.

## Repair increment v65f (2026-11-30)

DAIMOS dff27f86 implements DOBJ3 kind 7 (WORD36) fixed-base
relocation in host and native DLINK, archive and object readers.
58 host checks and eight native linker configurations passed; 53
host and eight native DOBJ1 regression configurations also passed.
The native linker was exercised with controlled word-file I/O,
not a complete DAIMOS guest session. No new persistent native
relocation storage; three extra stack words for veneer reference
tracking plus bounded parser locals. KCC phase code unchanged.
DAS emission, rebase/MRES maps, optimizer handling and KCC
initializer generation remain open. No original matrix failure
marked repaired; 484 KCC cells remain. Evidence:
$TMPDIR/dobj3-v65f.uHjjSO82/.

## Repair increment v65g (2026-11-30)

DAS d7e24b5 implements explicit %WORD36(anchor,addend) in host
and native object emission, with full 36-bit addend and separate
anchor. DOBJ3 output normalizes relocation site order; native
writer scans existing scratch records by section. Host exact
records, six linked images, eight negative tests, legacy fast
suite and native writer host-I/O test passed. Native images built:
DAS1 code/BSS 14656/787, DAS2 13327/589. DAS1 remains over the
historical 16K process target including stack; native DAS guest
execution not verified. KCC initializer emission, rebasing/MRES
and optimizer support remain open. No matrix status or unsupported
cell changed. Evidence: $TMPDIR/das-word36-v65g.pbk9gu1V/.

## Repair increment v65h (2026-11-30)

KCC b3b705c supports GNU GAS-mode word-sized integer initializers
with a direct static symbol address cast to integer and a chain of
word-sized constant additions/subtractions. Retain the KIR tree,
transport the finalized symbol and modular addend in KPCODED v22.
WORD36 preserves pointer P/S bits and full carry/borrow. All 44
original compile failures (20010327-1 and 20011114-1) pass in
two fresh exact replays. See
manifests/PDP10-KCC-WORD36-REPLAY-20261130-v65h.tsv.
16 linked executions, 80 independent linked-word checks, 56
rejection checks pass. Extended integrated/split-phase suite
(82 cases) passed, including exact WORD36 records in both modes.
16 external-void executions, 80 rejection checks and 72
label-difference checks passed. Native KCC rebuilt: KCC/KCPP 34967,
KPARSE 61222, KGEN 61440, KOPT 28612 image+BSS words.
Peak runtime memory and guest execution of new phases not proven.
A pre-existing runtime integer-address fold defect also reproduced
on the prior compiler: (unsigned long)&word+0777777UL becomes
MOVEI word+0777777, and subtraction of 0400000000000UL likewise
loses full-word arithmetic. The initializer oracle independently
loads volatile raw addresses, and compares linked words to the
symbol map. Runtime fold repair remains OPEN; do not mark it fixed.
Remaining historical KCC failures: 440 (38 compile, 8 link,
260 policy, 133 runtime, 1 timeout). All 2008 unsupported cells
unchanged; no historical runtime cohort replayed.
Evidence: $TMPDIR/kcc-word36-v65h.DxvCkaCk/.

## Repair increment v65i (2026-11-30)

KCC de735e5 restricts truncating effective-address arithmetic folds
to operations with a typed local word-pointer proof. Full-word integer
arithmetic must retain 36-bit carry/borrow; the transient proof bit is
consumed before finalized PCODE. KIR7/KPCODED v22 are unchanged.
New regression: 32/32 candidate executions PASS; baseline 16/32
PASS (eight optimized full fixtures fail RH18 linking and eight
isolated optimized subtraction fixtures execute with wrong results).
82 integrated/split-phase identities PASS. The same 392 historical
policy guard cells yield 132 PASS/260 policy_fail on both binaries,
with identical failing keys/statuses. WORD36 16 executions, 80
independent linked-word checks, 56 rejections and 72 label-difference
checks PASS. Host installed through local.tar.gz; prior binary backed
up. Native phase image+BSS words:
KCC/KCPP 35284 (+317), KPARSE 61523 (+301), KGEN 61766 (+326),
KOPT 28721 (+109) compared with v65h. KGEN exceeds the intermediate
60K static milestone by 326 words. Preserve the 56K target and do
not claim 64K runtime fit. Native guest execution remains open.
No original historical failure cohort was marked repaired by this
new regression. Remaining KCC 440 (38 compile, 8 link, 260 policy,
133 runtime, 1 timeout); all 2008 unsupported cells unchanged.
Evidence: $HOME/tmp/kcc-ea-proof-v65i.S0qzQeLd/.

## Repair increments v65j/v65k (2026-11-30)

KCC 3f9e768 decouples KOPT finalized-block capacity and indexing from
the KGEN ring. Three hosted KOPT builds (MAXCODE 16/64/256) pass 15
valid and 18 malformed stream checks; v65i fails the independent
capacity control. KPCODED v22 unchanged. KOPT BSS unchanged, image
22 words smaller. KCC d99dd7e finalizes initialized producer slots
before advancing mincode, drains before reserving a new slot, and
preserves incoming skip information across deleted slots. The
ring-dependent foldtrna call is now in producer finalization, not
in the output writers. Four focused cases pass on each of the 64
and experimental 16 entry rings; the old version fails wraparound.
The 82-case integrated/split-phase suite passes for both increments.
All 32 v65i execution regressions pass on v65k. The 392 policy guard
cells remain 132 pass/260 policy_fail with identical failing keys.
Native image+BSS words at v65k: KCC/KCPP 35284, KPARSE 61523,
KGEN 61773, KOPT 28699. Host v65k installed via local.tar.gz; native
images rebuilt, not installed. No native peak-memory or guest run
claimed. The historical 440 KCC failures and 2008 unsupported cells
remain unchanged; no full historical replay was performed.
Evidence: $HOME/tmp/kcc-finalized-v65j.j3OAekiZ/ and
$HOME/tmp/kcc-finalizer-v65k.3KBHw0lT/.

## Repair increment v65l (2026-11-30)

KCC 51cb6f6 introduces KPCODED v23 streaming finalized regions at
producer ring overflow. Explicit flushes, including empty flushes,
close the region. KOPT uses bounded 256-slot windows and its existing
record-storage union, without crossing semantic barriers. Deleted
PCODE slots serialize canonically, without stale symbol operands.
Real producer/consumer regression: 520 slots, ring 64 and 16,
cross-drain folds, capacity/skip boundaries, hard/empty barriers,
2 PDP-6 executions and 10 malformed-stream rejections PASS.
82 phase cases, 32 address executions, v65j/v65k regressions and
KPCODE format tests PASS. All 392 policy guard keys/statuses remain
unchanged (132 pass, 260 policy_fail). Native image+BSS words:
KCC/KCPP 35284, KPARSE 61523, KGEN 61805 (+32), KOPT 28743 (+44).
Native guest execution and dynamic memory remain unverified. Host
installed via local.tar.gz. Old native phases must not be mixed with
v23 streams. No historical failure cells reclassified; KCC 440 and
2008 unsupported unchanged. Evidence: $HOME/tmp/kcc-cont-v65l.NsEWoKla/.

## Repair increment v65m (2026-11-30)

KCC 60a85bb removes the allocator-dependent foldtrna routine and
moves conservative unconditional-skip elimination into the finalized
KOPT pass and integrated reference backend. KPCODED v24. The new
matcher deletes an unconditional TRNA and its unreachable single-word
successor only with a known predecessor and consistent skip metadata.
Unknown incoming edges, simulated instructions, conditional chains,
and ambiguous capacity cutoffs remain unchanged. Noopt emits the
original instructions. 88 guest execution checks (11 cases, two
optimization modes, four CPU models), 82 phase cases, 32 address
executions, the historical DAIMOS conditional-TRNA check, and earlier
PCODE/format tests PASS. All 392 policy guard keys/statuses unchanged
(132 pass, 260 policy_fail). Native image+BSS words: KCC/KCPP 35284,
KPARSE 61523, KGEN 61716 (-89), KOPT 28923 (+180); BSS unchanged.
Host installed via local.tar.gz. Native images linked, not installed;
native guest execution and dynamic memory remain unverified. No
historical failure cells reclassified; KCC 440, unsupported 2008.
Evidence: $HOME/tmp/kcc-trna-v65m.Bm0dt9tw/.

## Repair increment v65n (2026-11-30)

KCC e08e4cf moves explicit-flush identities and physical branch fusion
to finalized KOPT, including overflow output. The early generator
shares the branch matcher; producer label-reference deletion remains
in KGEN. Removes the destructive CAM-to-SUB fold: three backend-level
live-AC scenarios reproduce wrong results on optimized v65m on four
CPU models, but pass on v65n. All 88 candidate execution checks, 82
phase cases, 74 C control-flow cells (also green on v65m), 32 address
executions, previous PCODE tests and historical DAIMOS conditional
TRNA regression pass. The 392 policy guard keys/statuses are unchanged
(132 pass, 260 policy_fail). KPCODED v25, KIR7 unchanged. Native
image+BSS words: KCC/KCPP 35284, KPARSE 61524, KGEN 61571 (-145),
KOPT 29208 (+285); BSS unchanged. Host installed via local.tar.gz.
Native images linked and validated, not installed or executed. No
historical failure cohort reclassified; KCC 440, unsupported 2008.
Evidence: $HOME/tmp/kcc-final-cleanup-v65n.5wVDiwJm/.

## Repair increment v65o (2026-11-30)

KCC a4641f0 consolidates signed/unsigned wide comparison generation
and removes unreachable fallback code. The resident and spill paths
and label sequences are preserved. Of 288 differential compilations,
280 emit byte-identical assembly and eight retain existing rejections.
The 564 wide semantic cells are unchanged (466 pass, 98 compile_only);
82 phase checks pass and all 392 policy guard keys/statuses agree.
Native image+BSS words: KCC/KCPP 35284, KPARSE 61524, KGEN 61003
(-568), KOPT 29208. Production ring remains 64; KOPT window 256.
Host installed via local.tar.gz. Native images linked and validated,
not executed. Historical failure cohort unchanged (440/2008).
Evidence: $HOME/tmp/kcc-stable-v65o.mv5Aaoxx/; differential and wide
source manifests are in manifests/.

## Repair increment v65p (2026-11-30)

KCC b4e9fee shares the wide add/subtract and bitwise register-resident
and spill paths. The 288 differential compilations retain 280 identical
assembly outputs and eight existing rejections. All 564 wide semantic
cells match v65o (466 pass, 98 compile_only), 82 phase checks pass and
392 policy guards retain identical keys/statuses. Native image+BSS:
KCC/KCPP 35284, KPARSE 61524, KGEN 60890 (-113), KOPT 29208.
Production ring 64, KOPT window 256. KIR7/KPCODED v25 unchanged.
Host installed via local.tar.gz; native images linked and validated,
not executed. Historical failure cohort unchanged (440/2008).
Evidence: $HOME/tmp/kcc-stable-v65p.hhWvESxk/.

## Repair increment v65q (2026-11-30)

KCC b5cf3a7 transfers terminal return folds to KOPT with explicit normal
C ABI result-register counts on POPJ (KPCODED v26, KIR7 unchanged).
Generic/skipped returns cannot prove temporary death. Preserved ACs,
multiword results and explicit operand/AC-memory dependencies are
retained. Six backend-level cases reproduce incorrect optimized
execution on v65p (24 failures, 24 unoptimized passes); all 128 v65q
executions and three malformed-proof rejections pass. Six live slots
survive capacity-only drains within the existing 256-entry KOPT window;
the producer ring stays 64. Expanded continuation/TRNA gates pass,
including across old capacity boundaries. All 82 phase checks, 466
wide execution/98 compile-only cells, 32 address executions, prior
finalizer/block/branch checks pass. Differential corpus: 278 identical,
two smaller optimized outputs, eight unchanged rejections.

The 392 policy guard cells now yield 140 pass, 252 policy_fail.
Eight exact historical keys recover (optimized cheap-optimizer-final.c
and terminal-commutative-ac1-codegen.c on four CPUs); no new failures.
See manifests/PDP10-KCC-POLICY-REPLAY-20261130-v65q.tsv.
Remaining historical KCC failures: 432 (38 compile, 8 link, 252 policy,
133 run, 1 timeout); unsupported 2008 unchanged. No runtime cohort
reclassification. Native image+BSS: KCC/KCPP 35284, KPARSE 61524,
KGEN 60614 (-276), KOPT 29682 (+474); no BSS change. Host installed
via local.tar.gz; native images linked and validated, not executed.
Evidence: $HOME/tmp/kcc-return-live-v65q.Dk7M1mxW/.

## GCC repair increment timeout-v1 (2026-11-30)

GCC-only repair order: timeout, compiler policy, compilation errors,
signedness/test-oracle discrepancies, then other runtime failures.
The sole GCC timeout, 960521-1.c / PDP-6 / O0, was reproduced in
isolation at 100000000 steps. A breakpoint at foo confirmed a=0,
b=1 (after increment), n=0100000 octal: both malloc calls failed.
The unconfigured original requests 65536 payload words against a
4096-word test heap and dereferences null. No compiler defect found.
The GCC runner now selects the upstream STACK_SIZE=16000 target
byte budget (2000 words per array, 96 words reserved for allocator
overhead). The original source, matrix, KCC configuration and step
budget are unchanged. The configured original passes strict replay;
the independent 4096-word-per-array companion passes all four GCC
PDP-6 optimization profiles. Historical raw timeout remains recorded;
the configured pass is not proof of the unconfigured allocation.
Remaining GCC actionable cells: 2279 (16 policy, 20 compilation,
296 signedness/oracle, 1947 other runtime); no remaining timeout in
the configured GCC cohort. No other historical cells replayed.
Evidence: $HOME/tmp/gcc-timeout-v1.5971pvLU/; transition manifest
manifests/PDP10-GCC-TIMEOUT-REPLAY-20261130-v1.tsv.
See pdp10-doc/TOOLCHAIN/GCC-960521-HEAP-BUDGET-20261130-V1.MD.

## GCC repair increment vla-switch-v1 (2026-11-30)

All 16 GCC policy_fail cells are repaired in the C frontend. The
tree-based switch path bypassed the older RTL scope-entry check.
Binding levels now track the latest variably modified identifier
declaration, and switches capture a declaration frontier and function
identity. Case/default/range labels cannot enter a newer active VM
scope; completed scopes and switches wholly inside VM scopes remain
legal. No PDP-10 backend, runtime, matrix or KCC changes.

Original compiler: 16/16 policy_fail; installed corrected compiler:
16/16 PASS, with source-located VM scope diagnostics. The focused
test has 256 valid and 352 invalid compilations (four CPUs, four
optimization levels, GNU89/GNU99); old compiler 352 failures,
corrected compiler 608/608 PASS. Existing VLA/scope/goto/static
guards: 108/108 PASS before and after, 76/76 assembly files identical.
Installed cc1 SHA256:
2cf25d9cdcf75ac6a3a475cdd2d9b55baf0fffe0f85888d3f53e2975a3c9010d.
Remaining GCC actionable cells: 2263 (20 compilation, 296
signedness/oracle, 1947 other runtime); timeout and policy stages
complete. No remaining runtime cohort has been repaired or reclassified.
Evidence: $HOME/tmp/gcc-vla-switch-v1.7CQPfQp8/; transition manifest
manifests/PDP10-GCC-POLICY-REPLAY-20261130-v1.tsv.
See pdp10-doc/TOOLCHAIN/GCC-VLA-SWITCH-SCOPE-20261130-V1.MD.

## GCC repair increment compile-v1 (2026-11-30)

All 20 original GCC compile_fail cells replayed on the installed
toolchain: 15 PASS, 5 run_fail, zero compile/link failures. The
three stream clients use a real GCC-only standalone console FILE
adapter and explicit header overlay. No hosted file/input API is
claimed. The optional GCC libp10math-v1.a supplies independent floor,
pow and errno members. Corrected the D-format DBL_MIN decimal literal
in GCC's float.h source and its C++ limits counterpart; installed
float.h now encodes 000400000000,,000000000000 (two words).
The original five test sources remain unchanged. Two new GCC-only
matrix rows: console-streams and finite math, each 44/44 PASS.
44/44 exact stream transcripts; existing console guard 44/44 PASS
with identical expected transcripts. Math archive extraction: 4/4
PASS, including separate floor/errno and application-owned errno.
Pow uses bounded finite-format arithmetic, not a correctly rounded
general libm; no IEEE special values or full hosted library support.
The five optimized stdio runtime failures are newly exposed and
remain open (stdio-opt-1 O2/Os; stdio-opt-3 O1/O2/Os on PDP-6).
Original matrix rows and KCC configuration are unchanged.
Remaining GCC actionable cells: 2248 (296 signedness/oracle,
1952 other runtime). Timeout, compiler policy and compile stages
are complete. No new full sweep performed.
Transition manifest: manifests/PDP10-GCC-COMPILE-REPLAY-20261130-v1.tsv.
Evidence: $HOME/tmp/gcc-streams-v1.3KU00TUt/ and
$HOME/tmp/gcc-math-v1.RGTD4L62/.
See pdp10-doc/TOOLCHAIN/GCC-STANDALONE-STREAMS-20261130-V1.MD
and GCC-FINITE-MATH-20261130-V1.MD.

## GCC repair increment signedness-v1 (2026-11-30)

All 296 historical signedness/oracle cells reproduced with the
original sources on the installed GCC. The first failing values
are exactly the documented unsigned conversions: char6 -31 -> 33
(216 cells), char6 -7 -> 57 (36 cells), and plain char -49 -> 463
(44 struct-return cells). Seven shared fixtures now use explicit
signed int6 for their signed six-bit cases, retaining every original
negative-value assertion. The struct-return fixture now expects
unsigned nine-bit plain char, matching both existing target defaults.
KCC's int6 and char6 fixture typedefs are both signed; no KCC
implementation or configuration changes and no KCC replay.

Exact corrected replay: 294 PASS, 2 run_fail. The two remaining
cells (runtime-array-subword-ref.c, KS10 native O2/Os) reach the
signed short18 assertion 0351. A store of -012345 (octal) through
p+11 leaves the observed value -07654 (octal). This is a separate
runtime failure; the assertion is unchanged and its root cause is
not yet established. New GCC-only character-signedness regression:
44/44 PASS, checking volatile signed/unsigned six-bit and nine-bit
loads, including native unsigned char6 and plain char boundaries.
Installed cc1 unchanged from the preceding increment.

Remaining GCC actionable cells: 1954 runtime only (1947 original
runtime cells not replayed in this campaign, five exposed stdio
failures, two exposed halfword-store failures). No new full sweep.
All four preliminary repair stages complete; 326 of 2280 original
failure cells resolved. The original audit remains immutable.
Exact transition manifest:
manifests/PDP10-GCC-SIGNEDNESS-REPLAY-20261130-v1.tsv.
Consolidated runtime selection:
manifests/PDP10-GCC-RUNTIME-REMAINING-20261130-v1.tsv.
Evidence: $HOME/tmp/gcc-signedness-v1.8QAfHzUs/.
See pdp10-doc/TOOLCHAIN/GCC-CHARACTER-SIGNEDNESS-20261130-V1.MD.

## GCC runtime classification v2 (2026-11-30)

Source and archived guest-result review only; no failure is marked
resolved by classification. All 1954 runtime cells and 56 sources
are assigned exactly once in
manifests/PDP10-GCC-RUNTIME-CLASSIFIED-20261130-v2.tsv.
The TSV retains the v1 selection fields and adds investigation
group, mechanism, owner, confidence, first-failure context,
current source SHA256, observed historical guest words and report
SHA256. The seven post-correction cells refer to their replay
manifests rather than treating obsolete audit reports as current.

| Group | Investigation | Sources | Cells |
|---|---|---:|---:|
| A01 | Further signedness oracle mismatches | 4 | 144 |
| A02 | Fixed-width target-model assumptions | 4 | 176 |
| A03 | Missing profiling invocation | 1 | 44 |
| A04 | Recursion stack capacity | 1 | 33 |
| A05 | Wide physical-word oracle | 2 | 72 |
| A06 | Random arithmetic oracle review | 1 | 33 |
| B01 | Boolean initialization | 1 | 44 |
| B02 | Byte and halfword addressing | 7 | 250 |
| B03 | Aggregate layout and copy | 6 | 211 |
| B04 | Unaligned complex fields | 2 | 60 |
| B05 | Bitfield promotion | 1 | 44 |
| B06 | Wide arithmetic and rotate | 2 | 60 |
| B07 | Wide literal construction | 2 | 88 |
| B08 | Legacy varargs traversal | 7 | 308 |
| B09 | Aggregate variadic arguments | 3 | 82 |
| B10 | String builtin optimization | 8 | 264 |
| B11 | Stdio builtin optimization | 3 | 8 |
| B12 | Nested calls and live fields | 1 | 33 |
| Total | | 56 | 1954 |

First handle A01-A03: 144 additional char6 first-assertion
mismatches, 176 cells with incompatible 32/64-bit source
assumptions (not necessarily the first abort), and 44 profiling
cells compiled without -finstrument-functions. Then establish
A04-A06 ownership before modifying compiler code. These six
groups total 502 cells; the other 1452 are compiler investigation
families, not proven independent root causes. Within B, prioritize
_Bool, subword addressing and aggregate layout/copy before the
dependent aggregate ABI cases. Investigate legacy scalar varargs
independently of ANSI aggregate varargs. String and stdio builtin
cases deliberately abort on residual calls when optimized; the
existing safe c_getstr guard for packed nine-bit constants explains
why some folds are unavailable, not proof of wrong normal runtime
library results. Do not remove the abort or reenable unsafe host
string interpretation to pass these tests.

Failure cells by optimization: O0 372, O1 526, O2 528, Os 528.
By CPU: PDP-6 341, KA10 511, KI10 550, KS10 552. These are counts
of outstanding cells, not failure rates; profile admissions differ.
The v1 selection and frozen failure audit are unchanged. No new
compiler or simulator execution was performed for this review.

## GCC runtime oracle and environment repair v2 (2026-11-30)

Groups A01-A03 of the v2 classified queue were replayed before
and after correction. All 364 original failures were reproduced;
292 now pass, and 72 remain genuine runtime failures at later,
unchanged assertions. No GCC compiler change was made.

| Group | Reproduced | Pass | Remaining |
|---|---:|---:|---:|
| A01 Additional signedness | 144 | 72 | 72 |
| A02 Fixed-width assumptions | 176 | 176 | 0 |
| A03 Profiling invocation | 44 | 44 | 0 |
| Total | 364 | 292 | 72 |

A01 uses explicit signed int6 in four shared fixtures, preserving
their negative-value expectations. runtime-return-promote and
runtime-subword-stack pass all 36 cells each. The two remaining
sources advance to distinct subword pointer-store assertions:
runtime-struct-pointer-fields (01111, observed 0176 instead of
-12 decimal) and runtime-struct-subword (036, observed 0177777
instead of -10 decimal). All 72 cells move to B02; their cause
remains unproven. An intermediate fixture-edit error in the
return-promote generated function name was corrected and all
36 cells replayed successfully; the intermediate link failures
are not counted as compiler defects.

A02 corrects unsigned native-width device-number encoding in
980526-2.c, independently derived signed 52/53-bit values in
991118-1.c and bf64-1.c, and target-range bitfield promotion
expectations in bf-sign-2.c. The original source snapshots and
all test conditions are retained in the evidence directory.
A03 adds the source-specific GCC -finstrument-functions option
for eeprof-1.c; both __cpfn and __cpfx calls are present in all
44 passing assembly outputs. The profiling source is unchanged.

Remaining: 1662 cells across 49 sources, including 138 preliminary
investigations (A04-A06) and 1524 compiler investigation cells.
B02 now contains 322 cells. Total resolved since the frozen audit:
618 of 2280. The v2 classification is unchanged; the new v3 queue
excludes precisely the 292 verified passing cells and records the
new report hashes and failure contexts for the 72 residual cells.

Transition manifest: manifests/PDP10-GCC-ORACLE-ENV-REPLAY-20261130-v2.tsv.
Remaining queue: manifests/PDP10-GCC-RUNTIME-CLASSIFIED-20261130-v3.tsv.
Evidence: $HOME/tmp/gcc-runtime-oracles-v2.Kl2vD04E/.
See pdp10-doc/TOOLCHAIN/GCC-RUNTIME-ORACLES-20261130-V2.MD.
No KCC replay, full sweep, or DAIMOS changes in this increment.

## GCC runtime oracle and environment repair v3 (2026-11-30)

Groups A04-A06: all 138 original cells reproduced, 105 now PASS,
33 remain run_fail and move to compiler investigation group B13.

| Group | Reproduced | Pass | Remaining |
|---|---:|---:|---:|
| A04 Recursion stack capacity | 33 | 33 | 0 |
| A05 Wide physical-word oracles | 72 | 72 | 0 |
| A06 Random arithmetic | 33 | 0 | 33 |
| Total | 138 | 105 | 33 |

A04: the original nestfunc-4.c executes a 1000-call chain;
the 512-word default test stack was insufficient. Select the
4096-word startup only for GCC's original recursion fixture.
All 33 cells PASS without source changes or reduced depth.
No production stack or default test startup growth.

A05: in normalized signed 71-bit mode, the second physical
word has 35 payload bits and a copy of the high-word sign.
The bitwise fixture supplied three noncanonical input pairs;
the signed division fixture supplied noncanonical negative input
pairs and expected words. Independent host-integer division
and remainder calculations verify the original numeric results;
only the redundant sign positions are corrected. Both sources
retain complete physical-word comparisons. All 72 cells PASS.

A06: original arith-rand.c unchanged. All 33 original optimized
cells reproduce. Instrumented copies of all 33 show iteration 0,
signed-short assertion 6: x=1023, y=-16384, quotient=0, remainder
1023. This case is defined and the arithmetic result is correct.
The independent gcc-signed-short-magnitude-compare-v1.c reducer
isolates the comparison ABS(r) >= (unsigned short)ABS(y): the
condition incorrectly evaluates true in all 22 O1/O2 cells;
22 O0/Os cells pass. Original Os failures remain, so the
smaller reducer does not establish a common Os root cause.
Representative O2 output uses CAIG where skipping on less-than
is required. Investigate comparison/branch lowering and optimizer
transformations before modifying arithmetic helpers. The original
generator's eight-bit-width assumption and possible later signed
absolute-value overflow remain historical limitations; neither
explains the defined first failure. Keep the existing independent
native-width random oracle for subsequent guard replay.

All preliminary groups are now classified. Historical remaining
queue: 1557 cells across 46 sources. New reducer adds 22 separate
known failing guard cells, not included in the original audit count.
723 of 2280 historical failure cells resolved. No GCC compiler,
KCC implementation, or DAIMOS changes; no KCC or full sweep.

Transition manifest: manifests/PDP10-GCC-ORACLE-ENV-REPLAY-20261130-v3.tsv.
Remaining queue: manifests/PDP10-GCC-RUNTIME-CLASSIFIED-20261130-v4.tsv.
New guard: manifests/PDP10-GCC-SHORT-MAGNITUDE-REPRO-20261130-v1.tsv.
Evidence: $HOME/tmp/gcc-runtime-oracles-v3.CLfUGlpC/.
See pdp10-doc/TOOLCHAIN/GCC-RECURSION-WIDE-ORACLES-20261130-V3.MD.

## GCC Boolean static storage repair v1 (2026-11-30)

B01 closed: all 44 original bool-semantics.c cells reproduced
with exit 3 and now pass against the installed compiler. The
source and assertions are unchanged. Static Boolean conversion
already normalized nonzero constants to one, but the backend's
object declaration hook omitted BOOLEAN_TYPE when right-justifying
standalone narrow scalar initializers. Use the Boolean mode's
storage width (9 bits), not its one-bit precision, for that padding.
Arrays and record constructors retain their original packing.

Every original assembly pair differs only in the sb5 initializer
word (01000000000 -> 1). No target instruction, data-word count,
ABI, runtime helper or library change. New GCC-only regression
gcc-bool-static-storage-v1.c: 0/44 before, 44/44 staged and installed.
It checks volatile scalar, real and pointer initializers, indirect
loads, a local static, packed arrays and adjacent non-Boolean types.
248 existing guards retain identical assembly: 176 pass and 72
compile_only. Three baseline compile timeouts during concurrent
execution pass isolated retry; retain the initial logs. No new
guard failure. Existing GCC host-build warnings remain.

Installed cc1 SHA256:
94d31868c3a2c5a8880e0a5556f570a185ead14f875baceb80d6aaf28ccd87f5.
Historical queue: 1513 cells across 45 sources; 767 of 2280 resolved.
The 22 known failing short-magnitude regression cells remain separate.
Transition manifest: manifests/PDP10-GCC-BOOL-REPLAY-20261130-v1.tsv.
Remaining queue: manifests/PDP10-GCC-RUNTIME-CLASSIFIED-20261130-v5.tsv.
Evidence: $HOME/tmp/gcc-bool-v1.tmFOEZCj/.
See pdp10-doc/TOOLCHAIN/GCC-BOOL-STATIC-STORAGE-20261130-V1.MD.
No KCC replay, DAIMOS changes or full sweep. Next: B02.

## GCC mixed array member addressing repair v1 (2026-11-30)

B02 increment 1: all 322 original outstanding cells reproduced.
108 now pass both staged and installed; 214 remain run_fail on
the staged binary, which is byte-identical to installed cc1.
Three unchanged sources each pass all 36 cells:
runtime-struct-pointer-fields.c, runtime-struct-subword.c and
runtime-reduce-struct-c8-arrayptr.c.

The address-taking record walker summed preceding scalar payload
widths instead of respecting the declared array-field coordinate.
For mixed narrow fields this lost alignment padding, leading to
incorrect pointer selectors and stores into the wrong location.
Use the declared offset for array members in the shared backend
record-coordinate helper; retain the legacy scalar-field path.
Do not infer a logical S=1 bit pointer merely from a non-nine-bit
coordinate of an ordinary native array element. Retain the packed
record condition in the static and dynamic address paths.

New GCC-only gcc-mixed-array-field-address-v1.c: 0/44 before,
44/44 staged and installed. Static pointer initializers, local and
global records, dynamic subscripts, indirect stores and neighboring
fields are checked. All 108 repaired linked image and BSS word
counts are unchanged (dxrcheck). Existing 568 guard cells retain
byte-identical assembly: 566 pass and two pre-existing KS10 failures
remain. No new guard failure or runtime dependency.

Remaining B02: base_switch_byteptr_live.c 44, mixed_nested_fields_func.c
44, 20021127-1.c 44, 20021127-2.c 44, runtime-qimem-corners.c 36,
runtime-array-subword-ref.c 2. In the last source KS10 O2/Os
still writes the left half with HRLM and reads the right half;
the owning RTL transformation remains to be isolated. No repair
to that path claimed in this increment.

Installed cc1 SHA256:
f6c1c8b6ef9244a6b9e89a87a27ed9532d7fbbf5e6c946df351751d7f63bc7ef.
Historical queue: 1405 cells across 42 sources; 875 of 2280 resolved.
The 22 known failing short-magnitude regression cells remain separate.
Transition manifest: manifests/PDP10-GCC-SUBWORD-REPLAY-20261130-v1.tsv.
Remaining queue: manifests/PDP10-GCC-RUNTIME-CLASSIFIED-20261130-v6.tsv.
Evidence: $HOME/tmp/gcc-subword-v1.NY9NuNDT/.
See pdp10-doc/TOOLCHAIN/GCC-MIXED-ARRAY-MEMBER-ADDRESS-20261130-V1.MD.
No KCC replay, DAIMOS changes or full sweep.

## GCC constant halfword-store selector repair v1 (2026-11-30)

B02 increment 2: both remaining KS10 O2/Os historical
runtime-array-subword-ref.c cells reproduce at assertion 0351.
RTL combine and final assembly annotated with -dp identify
storehi, not the scalar-store peephole. The memory operand
already carries the correct local POINT 18 right-half selector
(symbol global_s18 plus 0x12000005). pdp10_output_movhi decodes
constant native byte pointers for loads only; the store fallback
tests an extended/global selector rather than the local P/S.
Extend the local selector-aware path to stores, choosing HRLM
or HRRM for aligned 18-bit fields and DPB for exact16 fields.
The extended-mode store path is unchanged.

Original source unchanged. Full source replay 36/36 staged and
installed, including both historical failures. Exactly four
instruction substitutions (signed/unsigned HRLM -> HRRM at
KS10 O2/Os); 34 other assembly files unchanged. All 36 DXR image
and BSS word counts unchanged against the preceding increment's
identical baseline compiler. New GCC-only reduced halfword
fixture gcc-constant-halfword-store-v1.c adds a neighboring-element
check: 42/44 before, 44/44 staged and installed. An initial simpler
diagnostic lacked the startup exit symbol and was not a valid
runtime test; the accepted reducer reproduces assertion 0351.
Combined 404-cell guard comparison: 402 prior passes remain
byte-identical and two new reducer failures become PASS.

Remaining B02 diagnostic findings, not yet fixed: instrumented
PDP6 base O0/O2 copies of 20021127-1.c pass all three member
address comparisons, then fail assertion 5 (bar(&x,1): 2 instead
of 4). Indexed native record load loses the record coordinate.
20021127-2.c fails case 4 (1 instead of 0) in both profiles;
its emitted two-character record is flushed to a word, then
followed by .space 2. DXR inspection shows four words rather
than two consecutive record words: 001000000000, 0,
000001000000, 0. Repair static constructor layout separately.
Do not treat these four diagnostic copies as original replay cells.

Installed cc1 SHA256:
18c0311f799dc932e40e775e9b5fd7b135b54c04643beff13c56d81bf1d073c8.
Historical queue: 1403 cells across 41 sources, 877 of 2280 resolved;
B02 212 across five sources. The 22 known failing short-magnitude
guard cells remain separate. No KCC replay, DAIMOS change or full sweep.
Transition manifest: manifests/PDP10-GCC-HALFWORD-REPLAY-20261130-v1.tsv.
Guard manifest: manifests/PDP10-GCC-HALFWORD-GUARDS-20261130-v1.tsv.
Remaining queue: manifests/PDP10-GCC-RUNTIME-CLASSIFIED-20261130-v7.tsv.
Evidence: $HOME/tmp/gcc-halfword-v1.mbC3yVTh/.
See pdp10-doc/TOOLCHAIN/GCC-CONSTANT-HALFWORD-STORE-20261130-V1.MD.

## GCC native static record padding repair v1 (2026-11-30)

B02 increment 3: all 44 historical 20021127-2.c cells reproduced
and now pass staged and installed. The native scalar record
constructor previously flushed its partial word before emitting
tail padding as .space, allocating another whole word. Use
declared field coordinates and the existing native padding stream
for ordinary nonpacked records containing native 9/18/36-bit
scalar integer fields with matching declared width and alignment.
Keep the other specialized constructor paths. Establish nine-bit
packing units for declared-layout construction and restore the
enclosing unit width afterward. The initial candidate omitted
that last step and corrupted high bits in nested character fields;
its superseded guard run was stopped and it was never installed.

Original test source unchanged. All 44 assembly pairs differ
only by removing two .space 2 directives. DXR image decreases
by two words per cell, BSS unchanged. Two new GCC-only regressions
gcc-native-record-tail-padding-v1.c and
gcc-native-nested-static-padding-v1.c each go 0/44 -> 44/44.
Their images decrease by 14 and 3 words respectively in all
profiles, BSS unchanged. Independent physical layout checker
tools/check-gcc-native-record-layout-v1.py checks linked data
words against host-integer expectations and all object extents;
132/132 pass staged and installed. The initial standalone raw
link experiment lacked __main; use the actual matrix images.
Existing 636 guards (600 PASS and 36 compile_only) retain
byte-identical assembly and identical status. No new failures.

All 212 outstanding B02 cells replayed on the final staged
compiler; 44 pass, 168 remain run_fail. The installed binary
is byte-identical to that candidate; the 168 residuals have not
been replayed a second time. No B03 closure claimed.
Historical queue: 1359 cells across 40 sources; 921 of 2280
resolved. B02: 168 cells across four sources. The separate 22
known failing narrow-comparison guard cells remain unchanged.
Installed cc1 SHA256:
73cafbe344e95e54d794bac1b5a13099e0c29cb3955134e25c2c6fdea64a0f10.
Transition manifest: manifests/PDP10-GCC-RECORD-INIT-REPLAY-20261130-v1.tsv.
Guard manifest: manifests/PDP10-GCC-RECORD-INIT-GUARDS-20261130-v1.tsv.
Remaining queue: manifests/PDP10-GCC-RUNTIME-CLASSIFIED-20261130-v8.tsv.
Evidence: $HOME/tmp/gcc-record-init-v1.ufoZpV1x/.
See pdp10-doc/TOOLCHAIN/GCC-NATIVE-RECORD-TAIL-PADDING-20261130-V1.MD.
No KCC replay, DAIMOS modification or full sweep.

## GCC indirect indexed native record repair v1 (2026-11-30)

B02 increment 4: all 44 historical 20021127-1.c cells reproduced
and now pass staged and installed. Address-taking already retained
the record stride; generic inner-reference load/store expansion
converted that stride into the selected member's narrower units.
Extend the shared native subword MEM expansion in gcc/expr.c to
ordinary indirect word-stride record arrays with a dynamic index
and native 9/18-bit members. Reuse the target's actual member
address, explicit LDB/DPB patterns, and signed result extension.
Volatility and single index evaluation are retained; packed and
exact16 paths are not redirected by the new member case.

A mixed char/short probe failed on both the baseline and first
candidate because address construction placed the short at bit 9
instead of declared bit 18. Share the native scalar record layout
predicate from the previous static constructor repair across
varasm, expression offsets and backend member addresses. The first
candidate was not installed; its superseded guard replay was stopped.
The expanded GCC-only gcc-indirect-record-index-v1.c fixture includes
mixed alignment, signed/unsigned and volatile reads/writes, constant
indices, side-effecting subscripts and neighboring field checks.
0/44 before, 44/44 final staged and installed. All 692 prior guard
cells pass with byte-identical assembly. No new guard failure.

Original 44 linked image deltas: -11 words (10 cells), -4 (10),
-3 (20), +3 (3), +5 (1). The four increases are native KS10;
BSS unchanged in every cell. Expanded new regression saves 134-232
image words per cell, BSS unchanged. No general speed benchmark.

All 168 remaining B02 cells replayed on the final staged binary:
44 pass and 124 remain. All 44 mixed_nested_fields_func.c cells
now pass assertions 1-3 and fail assertion 4: 337 rather than 333.
Independent diagnostic copies on PDP6 O0/O2 show more[0] remains
40 rather than 35 after the final update. Other corruption is not
excluded. The dynamic scalar member-array path remains to be fixed.
The remaining 44 base_switch_byteptr_live and 36 qimem cells are
not resolved. Residuals are staged evidence, not a second installed
replay. Only the 44 corrected original and 44 regression cells
were rerun after installation.

Installed cc1 SHA256:
9ca10cff84b6d1fe44966da8420f7afc82df48656435b3a5a22d2eec4882614b.
Historical queue: 1315 cells across 39 sources; 965 of 2280 resolved.
B02: 124 cells across three sources. Separate 22 known failing
narrow-comparison guard cells remain outside the historical count.
Transition manifest: manifests/PDP10-GCC-INDEXED-RECORD-REPLAY-20261130-v1.tsv.
Guard manifest: manifests/PDP10-GCC-INDEXED-RECORD-GUARDS-20261130-v1.tsv.
Remaining queue: manifests/PDP10-GCC-RUNTIME-CLASSIFIED-20261130-v9.tsv.
Evidence: $HOME/tmp/gcc-indexed-record-v1.itqBFswQ/.
See pdp10-doc/TOOLCHAIN/GCC-INDIRECT-INDEXED-RECORD-20261130-V1.MD.
No KCC replay, DAIMOS modification or full sweep.

## GCC dynamic scalar member array repair v1 (2026-11-30)

B02 increment 5: all 124 outstanding B02 cells reproduce against
the previous installed compiler. All 44 mixed_nested_fields_func.c
cells now pass staged and installed. The generic inner-reference
path for p->more[i] combined word offsets with halfword pointer
arithmetic, selecting incorrect storage and emitting unnecessary
logical-bit-pointer handling. Extend the existing shared native
subword MEM path in gcc/expr.c to dynamically indexed, aligned
native 9/18-bit scalar array members of ordinary indirect records.
Use the target member address before applying the index; preserve
volatility and use the same address for explicit loads and stores.
Packed and exact16 paths retain their existing handling.

Original source unchanged. New GCC-only regression
gcc-dynamic-scalar-member-v1.c: 0/44 before, 44/44 staged and
installed. Covers signed halfwords, unsigned characters, volatile
access, compound assignments, post-incrementing indices and
adjacent-field preservation. All 736 existing guards pass with
byte-identical assembly, compared with the preceding increment's
verified compiler identity and unchanged guard source hashes.
Original linked image savings: 144-149 words per profile; new
regression savings: 297-313 words. All 88 BSS sizes unchanged.
No new runtime dependencies or guard failures.

Remaining B02: 44 base_switch_byteptr_live.c and 36
runtime-qimem-corners.c cells. The former still fails assertion 1
with got=109 rather than 29. Instrumented PDP6 O0/O2 copies show
gi[0].data[2,3,8] contain 52,53,58 instead of 12,13,18, and
gi[1].data[3] is zero instead of 23. Independent two-index probe
demonstrates incorrect address-taking, read 13 instead of 23,
and store of 77 into record 0 while record 1 retains 23. The
outer record coordinate is lost before switch execution. No
repair of that two-index path or packed qimem access claimed.

Installed cc1 SHA256:
49149eecf0d86f66acdb6380ea9c4bbf95dbca55229dd7cf4144e5a4fe6de896.
Historical queue: 1271 cells across 38 sources; 1009 of 2280 resolved.
B02: 80 across two sources. Separate 22 known failing narrow-
comparison regression cells remain outside the historical count.
Transition manifest: manifests/PDP10-GCC-SCALAR-MEMBER-REPLAY-20261130-v1.tsv.
Guard manifest: manifests/PDP10-GCC-SCALAR-MEMBER-GUARDS-20261130-v1.tsv.
Remaining queue: manifests/PDP10-GCC-RUNTIME-CLASSIFIED-20261130-v10.tsv.
Evidence: $HOME/tmp/gcc-member-array-v1.H3mJJgsR/.
See pdp10-doc/TOOLCHAIN/GCC-DYNAMIC-SCALAR-MEMBER-20261130-V1.MD.
No KCC replay, DAIMOS modification or full sweep. Residual evidence
is from the final staged binary, installed byte-for-byte; only the
44 repaired original and 44 new regression cells were replayed
after installation.

## GCC two-index member array repair v1 (2026-11-30)

B02 increment 6: all 80 outstanding cells reproduce. All 44
base_switch_byteptr_live.c cells now pass staged and installed.
The initializer gi[i].data[j] lost the outer record coordinate;
address-taking, reads and stores shared the defect. Generalize
the existing extended native coordinate walker in the target to
handle local scalar member arrays of dynamically indexed ordinary
word-stride records. Keep record displacement in word units and
the member index in native byte units. Use the same address for
native load/store lowering, preserving volatility and subscript
evaluation. Packed and exact16 layouts retain their own paths.

New GCC-only gcc-two-index-member-array-v1.c goes 0/44 to 44/44
staged and installed. Includes static, automatic and indirect
records, character/halfword members, pointer equality, compound
assignments and side-effecting subscripts. A separate constant-
column address probe goes FAIL to PASS on PDP6 O0. The first
candidate changed 44 already-passing constant-column guard
assemblies, with growth up to 45 image words. The revised candidate
retains their existing direct load/store lowering while keeping
the corrected address-taking path. First candidate never installed.
All 780 previous guard cells pass with byte-identical assembly
on the final candidate (prior compiler and source hashes verified).
Original image delta -4 to +2 words; new regression saves 138-157
words. All 88 BSS extents unchanged. No general speed benchmark.

Remaining B02: runtime-qimem-corners.c, 36 cells, assertion 0100.
Independent packed Qint probe on PDP6 O0/O2 shows collapsed
constant-index stores and incorrect whole-word reads. No packed
QI repair claimed. Residual evidence is from the final staged
binary installed byte-for-byte, not a second installed replay.

Installed cc1 SHA256:
ca3c7300c773f8e621a96977643121fdf6b110f17742b3ce2d953b16578d7215.
Historical queue: 1227 cells across 37 sources; 1053 of 2280 resolved.
B02: 36 cells across one source. Separate 22 known failing
narrow-comparison regression cells remain outside historical count.
Transition manifest: manifests/PDP10-GCC-TWO-INDEX-REPLAY-20261130-v1.tsv.
Guard manifest: manifests/PDP10-GCC-TWO-INDEX-GUARDS-20261130-v1.tsv.
Remaining queue: manifests/PDP10-GCC-RUNTIME-CLASSIFIED-20261130-v11.tsv.
Evidence: $HOME/tmp/gcc-two-index-v1.3j4VcDrg/.
See pdp10-doc/TOOLCHAIN/GCC-TWO-INDEX-MEMBER-ARRAY-20261130-V1.MD.
No KCC replay, DAIMOS modification, extended-section execution or
full-matrix sweep.

## GCC packed QI member arrays and B02 closure (2026-11-30)

B02 increment 7: all 36 outstanding runtime-qimem-corners.c cells
reproduced before repair, and now pass staged and installed. The
native subword expander excluded packed native-nine-bit member
arrays of indirect byte-addressed records. Generic lowering lost
the incoming selector and collapsed constant-index stores. Extend
the existing scalar member array path to these packed references,
including constant indices. Require an aligned declared member
coordinate and a native nine-bit record pointer, and retain the
separate continuous-record and exact16 handling. Explicit native
LDB/DPB patterns preserve byte position and signed extraction.

New GCC-only gcc-packed-qi-array-v1.c: 0/44 before, 44/44 staged
and installed. Checks nonzero record byte positions, signed and
unsigned QI values, volatile accesses, raw byte readback, compound
assignments, pointer stores and adjacent record preservation.
Original test source unchanged. Image sizes increase by 46-112
words in the original fixture and 30-63 in the new regression;
BSS unchanged in all 80 profiles. No new runtime dependency.
Correct separate byte accesses replace the incorrect collapsed
ones; no execution-speed benchmark performed.

All 824 accumulated runtime guards pass with byte-identical
assembly. An additional 68 packed-memory guards retain 32 PASS
and 36 compile_only with identical assembly. Combined guard
manifest includes these 892 existing cells and 44 new passes.

Complete B02 closure: all 322 original historical B02 cells
across nine sources pass a fresh installed-compiler replay.
Original source hashes match the v5 queue. All 44 new regression
cells also pass installed. Only cc1 installed; SHA256:
f4ceac97e9f8d95d796a9872bb22fa6d87b35753759dc45e07a62c9cfa2aab07.
Historical queue: 1191 cells across 36 sources, 1089 of 2280
resolved. B02 zero; B03 next, 211 cells across six sources.
Separate 22 known failing narrow-comparison guards remain outside
the historical queue. No KCC replay, DAIMOS modification,
extended-section execution or full-matrix sweep.
Transition manifest: manifests/PDP10-GCC-PACKED-QI-REPLAY-20261130-v1.tsv.
Guard manifest: manifests/PDP10-GCC-PACKED-QI-GUARDS-20261130-v1.tsv.
Closure manifest: manifests/PDP10-GCC-B02-CLOSURE-20261130-v1.tsv.
Remaining queue: manifests/PDP10-GCC-RUNTIME-CLASSIFIED-20261130-v12.tsv.
Evidence: $HOME/tmp/gcc-packed-qi-v1.TAIm19Di/.
See pdp10-doc/TOOLCHAIN/GCC-PACKED-QI-MEMBER-ARRAY-20261130-V1.MD.

## GCC native array-field initialization repair v1 (2026-11-30)

B03 increment 1: fresh replay of all 211 historical B03 cells
found 80 already passing with the preceding installed compiler:
44 byte_short_global_init_copy_more.c and 36
runtime-reduce-struct-blt-mixed-store.c. Do not attribute these
recoveries to the new patch. The remaining 131 failures reproduced.

All 44 global_packed_init_copy_more.c cells now pass. Generalize
pdp10_native_scalar_record_p to include arrays of native integer
fields with declared aligned positions and extents divisible by
their element widths. This shares the existing declared-layout
constructor and address paths rather than the old separate byte
stream. The original source is unchanged; every assembly pair
differs only by removal of one surplus .space 1 directive before
the final integer. Original images save one word, and new GCC-only
gcc-native-array-field-init-v1.c saves two words per profile.
New regression: 0/44 before, 44/44 staged and installed. Includes
sparse array initializers, high nine-bit values, physical byte
readback, pointer equality and aggregate copies. Independent
tools/check-gcc-native-array-field-init-v1.py checks exact linked
physical words and final image extents: 88/88 staged and installed.
BSS unchanged throughout the 211 original and 44 new cells.

All 936 existing guards retain identical assembly and status
(900 PASS, 36 compile_only). All 322 original B02 cells also
pass with byte-identical assembly compared with the previous
installed replay; these cohorts overlap. Prior compiler identity
and source hashes verified. No new failures or runtime dependencies.

Installed replay of all 211 B03 cells: 124 PASS, 87 run_fail.
Remaining: packed_struct_return_array_arg_deeper.c 44,
runtime-reduce-struct-assign-small.c 27, 20010518-2.c 16.
Diagnostic PDP6 O0/O2 copies of the nested-record fixture show
the incorrect sum (octal 67441) before and after the first copy.
Nested tiny sums are octal 32161, 55, 0 instead of decimal
27, 87, 147. Outer lead, marker, sh values and tail endpoints
read correctly. Investigate nested construction/addressing first;
this evidence does not establish a remaining copy defect.

Installed cc1 SHA256:
04ba7fad4736bd9ce5fec123e5daaee22a02b98a7bd297f4fd5abb036cc75635.
Historical queue: 1067 cells across 33 sources; 1213 of 2280
resolved. B03 87 cells across three sources. Separate 22 known
failing narrow-comparison guards remain outside that count.
Transition manifest: manifests/PDP10-GCC-ARRAY-FIELD-INIT-REPLAY-20261130-v1.tsv.
Guard manifests: manifests/PDP10-GCC-ARRAY-FIELD-INIT-GUARDS-20261130-v1.tsv
and manifests/PDP10-GCC-ARRAY-FIELD-INIT-B02-GUARDS-20261130-v1.tsv.
Remaining queue: manifests/PDP10-GCC-RUNTIME-CLASSIFIED-20261130-v13.tsv.
Evidence: $HOME/tmp/gcc-aggregate-init-v1.ELGKdZc3/.
See pdp10-doc/TOOLCHAIN/GCC-NATIVE-ARRAY-FIELD-INIT-20261130-V1.MD.
No KCC replay, DAIMOS modification, extended-section execution,
full-matrix sweep or execution-speed benchmark.

## GCC nested native record-array stride repair v1 (2026-11-30)

B03 increment 2: all 87 remaining B03 failures reproduced.
All 44 packed_struct_return_array_arg_deeper.c cells now pass
staged and installed. The dynamic member-array address helper
advanced a record element by one native pointer byte rather
than the entire declared record extent. In this fixture an
18-bit pointer selects a two-word record. Derive the index
scale from the complete nonpacked record extent in bits divided
by the pointer byte width, and reuse the existing whole-word
stride optimization. Scalar and explicitly packed record paths
remain unchanged. No copy or aggregate-return changes required.

New GCC-only gcc-native-nested-record-stride-v1.c: 0/44 before,
44/44 staged and installed. Covers global and automatic objects,
indirect nested record addressing, constant/dynamic address
equality, post-incrementing index and neighboring fields.
Original test source unchanged. Original linked image deltas
range from -22 to +2 words (40 smaller, one unchanged, three
larger). New regression deltas -26 to +1 (40 smaller, four
larger). BSS unchanged across all 131 original and regression
cells. No runtime dependency or speed benchmark.

All 980 prior guards retain byte-identical assembly and status
(944 PASS, 36 compile_only). All 124 previously recovered B03
cells also pass with byte-identical assembly. The first attempt
to select the 124 guards using pass statuses was rejected by the
runner; replay used their original historical failure keys.
Installed replay of the 87 remaining B03 cells: 44 PASS,
43 run_fail. The new regression also passes 44/44 installed.

Remaining runtime-reduce-struct-assign-small.c (27 cells) and
20010518-2.c (16 cells). For the former, PDP6 base O1 RTL
contains the initial source-field zero_extract stores (insns
314, 319, 324); the addressof pass changes their destinations
to temporary registers and the life pass removes them. O2
assembly omits the corresponding source first-word stores,
while copy_mixed retains its two-word copy. Disabling strict
aliasing, GCSE, scheduling or expensive optimizations separately
did not resolve this in PDP6 O2 diagnostic probes. One attempted
unsupported flag and an initial RTL dump missing an include
directory were rejected; neither is acceptance evidence. The
precise address-of lowering defect still needs investigation.

Installed cc1 SHA256:
7c8b23f478b05d038ced36e628cd94b662a32a0fcc3641d60d8f3d4faf92d212.
Historical queue: 1023 cells across 32 sources; 1257 of 2280
resolved. B03 43 cells across two sources. Separate 22 known
failing narrow-comparison guards remain outside that count.
Transition manifest: manifests/PDP10-GCC-NESTED-STRIDE-REPLAY-20261130-v1.tsv.
Guard manifests: manifests/PDP10-GCC-NESTED-STRIDE-GUARDS-20261130-v1.tsv
and manifests/PDP10-GCC-NESTED-STRIDE-B03-GUARDS-20261130-v1.tsv.
Remaining queue: manifests/PDP10-GCC-RUNTIME-CLASSIFIED-20261130-v14.tsv.
Evidence: $HOME/tmp/gcc-nested-stride-v1.9Mc4rsX5/.
See pdp10-doc/TOOLCHAIN/GCC-NATIVE-NESTED-RECORD-STRIDE-20261130-V1.MD.
No KCC replay, DAIMOS modification, extended-section execution
or full-matrix sweep.

## GCC addressable partial-store repair v1 (2026-11-30)

B03 increment 3: all 43 remaining cells reproduced. In
runtime-reduce-struct-assign-small.c, purge_addressof_1 in
gcc/function.c treated the containing memory of a partial store
as a read when its mode differed from the underlying addressable
object. The destination became a temporary register and lifetime
analysis removed the store. Resolve the real storage before
inserting the field; retain unaffected bits. RTL insns 314, 319
and 324 now survive address-of expansion and lifetime analysis
as memory stores. No aggregate-copy or ABI change.

Original fixture: 0/27 before, 27/27 staged and installed.
New GCC-only gcc-addressable-partial-store-v1.c: 11/44 before,
44/44 staged and installed. Covers initialized signed/unsigned
subwords, compound assignments, copies and adjacent fields.
Image increases: original 13-15 words, new optimized regression
15-17 words; O0 regression unchanged. BSS unchanged across all
87 cells. All 1024 existing guards (988 PASS, 36 compile_only)
and all 168 previously recovered B03 cells retain their status
and byte-identical assembly. No new runtime dependency.

Installed replay: 27 PASS, 16 run_fail. The 16 remaining
20010518-2.c cells have byte-identical assembly. PDP6 O0/O2
diagnostic copies show the first halfword reads zero rather than
one immediately after compound literal assignment, before memcpy.
Root cause of this separate defect is not yet established.

Installed cc1 SHA256:
ac599b054f351ea2b6fb31cde59422456c2a480a9ca93c1676b1221500e0f23d.
Historical queue: 996 cells across 31 sources; 1284 of 2280
resolved. B03 16 cells across one source. Separate 22 known
failing narrow-comparison guards remain outside that count.
Transition manifest: manifests/PDP10-GCC-PARTIAL-STORE-REPLAY-20261130-v1.tsv.
Guard manifests: manifests/PDP10-GCC-PARTIAL-STORE-GUARDS-20261130-v1.tsv
and manifests/PDP10-GCC-PARTIAL-STORE-B03-GUARDS-20261130-v1.tsv.
Remaining queue: manifests/PDP10-GCC-RUNTIME-CLASSIFIED-20261130-v15.tsv.
Evidence: $HOME/tmp/gcc-partial-store-v1.00cng8g4/.
See pdp10-doc/TOOLCHAIN/GCC-ADDRESSABLE-PARTIAL-STORE-20261130-V1.MD.
No KCC replay, DAIMOS modification, extended-section execution,
full-matrix sweep or speed benchmark.

## GCC misaligned packed-record repair and B03 closure (2026-11-30)

B03 increment 4: all 16 remaining 20010518-2.c cells reproduced.
A packed record with a word-multiple extent can still contain a
misaligned word field. The previous continuous-record classifier
missed this case. Recognize such declared field coordinates in
pdp10_continuous_record_p. The first candidate corrected the
pointer representation but still failed all 16 cells because
volatile references bypassed the continuous packed scalar path.
The second candidate also accepts volatile indirect continuous
records and preserves MEM_VOLATILE_P during physical accesses.
Other volatile layouts retain their previous lowering.

Original fixture: 0/16 before, 16/16 staged and installed.
New GCC-only gcc-packed-mixed-align-v1.c: 0/44 before,
44/44 staged and installed. Includes a packed record at a nonzero
incoming byte position, volatile reads and stores, signed
halfwords, unaligned words, raw physical byte readback and
preservation of surrounding fields. A mistaken raw-byte oracle
digit (0377 instead of 0177) in the initial new regression was
corrected; both baseline and candidate were replayed with the
final source. Original source unchanged. Neither first candidate
nor the erroneous regression replay is acceptance evidence.

Original images grow by 29-71 words; new regression image changes
range from -90 to +106 words. All 60 BSS extents unchanged. No
new runtime dependency. The pointer classification is corrected
for the affected packed layout; mixed old/new object compatibility
and extended-section execution are not claimed. No speed benchmark.

All 1068 accumulated guards retain status and byte-identical
assembly (1032 PASS, 36 compile_only). All 195 previous B03
recoveries likewise retain identical assembly. Complete original
B03 cohort, all 211 cells across six unchanged sources, passes
staged and installed. New 44-cell regression passes installed.
Baseline compiler identity, original source hashes, exact cell
keys and linked report hashes verified in the manifests.

Installed cc1 SHA256:
4010f4c840ae7248baa7fe00f0d317ada757c3e37182f72027495b2aacff90fc.
Historical queue: 980 cells across 30 sources; 1300 of 2280
resolved. B03 zero. B05 (44 cells) next, followed by B04
(60 cells), per the earlier triage order. Separate 22 known
failing narrow-comparison guards remain outside that count.
Transition manifest: manifests/PDP10-GCC-PACKED-MIXED-ALIGN-REPLAY-20261130-v1.tsv.
Guard manifest: manifests/PDP10-GCC-PACKED-MIXED-ALIGN-GUARDS-20261130-v1.tsv.
Closure manifest: manifests/PDP10-GCC-B03-CLOSURE-20261130-v1.tsv.
Remaining queue: manifests/PDP10-GCC-RUNTIME-CLASSIFIED-20261130-v16.tsv.
Evidence: $HOME/tmp/gcc-packed-mixed-align-v1.89zqrTkf/.
See pdp10-doc/TOOLCHAIN/GCC-PACKED-MIXED-ALIGN-20261130-V1.MD.
No KCC replay, DAIMOS modification or full-matrix sweep.

## GCC explicit bitfield cast promotion repair and B05 closure (2026-12-01)

All 44 B05 cells in the unchanged upstream bitfld-1.c reproduced.
The C frontend discarded a same-type cast of a bit-field, then
default_conversion promoted the field as though it had not been
cast. Explicit unsigned-int remainder consequently used signed
division. Preserve the scalar/non-lvalue result of the cast in
build_c_cast and test the original expression in default_conversion
before applying bit-field-specific promotion. No PDP-10 backend,
arithmetic helper, runtime or library changes.

Original test: 0/44 before, 44/44 staged and installed. New GCC-only
gcc-bitfield-cast-promotion-v1.c: 0/44 before, 44/44 staged and
installed. Checks signed and unsigned remainder against an independent
36-bit constant oracle, narrow and full-width fields, explicit casts,
volatile references and single evaluation of a pointer side effect.
Original image grows by 42-79 words; new regression by 61-65 words.
All 88 BSS extents unchanged. No execution-speed measurement.

All 1112 accumulated guard cells retain status and byte-identical
assembly (1076 PASS, 36 compile_only). All 596 dedicated bit-field
guard cells pass before and after with byte-identical assembly.
Installed cc1 SHA256:
bf268435ebc18cf5950f4ba2876d0d2e1e7290fb427c13bfec6b33a7e25331bc.
Baseline backed up; no KCC replay, DAIMOS modification or full sweep.

Historical queue: 936 cells across 29 sources, 1344 of 2280
resolved. B05 zero. The separate 22 narrow-comparison failures
remain outside the historical count. All 60 B04 cells reproduced
on the B05 candidate. Preliminary B04 RTL/assembly shows direct
packed complex stores ignoring the intra-word position and indirect
loads treating byte coordinates as word displacements; no B04 fix
claimed. Next: B04.

Transition manifest: manifests/PDP10-GCC-BITFIELD-CAST-REPLAY-20261201-v1.tsv.
Guard manifest: manifests/PDP10-GCC-BITFIELD-CAST-GUARDS-20261201-v1.tsv.
Remaining queue: manifests/PDP10-GCC-RUNTIME-CLASSIFIED-20261201-v17.tsv.
Evidence: $HOME/tmp/gcc-bitfield-promotion-v1.9MrY4C5v/.
See pdp10-doc/TOOLCHAIN/GCC-BITFIELD-CAST-PROMOTION-20261201-V1.MD.

## GCC packed complex physical-word repair and B04 closure (2026-12-01)

All 60 B04 cells reproduced on the preceding B05 compiler.
The packed reference recognizer excluded SCmode. Generic direct
stores lost the intra-word origin and generic indirect loads used
word displacements for byte coordinates. Extend the existing
packed physical-word path to SCmode, keeping the real and imaginary
SFmode words independent of D-format and integer conversions.
Preserve both source components before storing either, and use the
same coordinate handling for nonconstant runtime constructors.

The first candidate passed all 60 original cells and the initial
44-cell regression, but the expanded regression exposed incorrect
component lvalue stores in all 44 cells. Do not accept that first
candidate. The final implementation recognizes REALPART_EXPR and
IMAGPART_EXPR of packed SCmode references and transfers only their
selected physical word, with the original dynamic displacement and
volatile attributes. The other component and adjacent fields are
preserved. Existing D-format transport remains unchanged.

Original 20020227-1.c: 0/44 before, 44/44 staged and installed.
Original pdp10-packed-unaligned-complex-v1.c: 0/16 before,
16/16 staged and installed. New GCC-only gcc-packed-complex-words-v1.c:
0/44 before and first candidate with final source, 44/44 final
staged and installed. Covers all four incoming byte positions,
nonzero imaginary values, volatile whole and component stores,
dynamic indexing, assignment values, packed-to-packed transfer,
runtime initialization, independent DEC SF raw word encodings
and neighboring bytes. Original fixture sources unchanged.
Original images grow by 4-25 words; new final regression by
155-399 words. BSS unchanged across all 104 cells. No new runtime
dependency or execution-speed measurement.

All 1796 accumulated guards retain status and byte-identical
assembly (1760 PASS, 36 compile_only). All 192 floating-point
guards pass before and after with identical assembly, including
the packed D-format and ordinary complex tests. Final staged and
installed replay assembly is identical.
Installed cc1 SHA256:
b8eef010d6dc7f1cd85ed0536518516dfbd7218c0f27e33673da867cec754b3e.
Previous compiler backed up. No KCC replay, DAIMOS modification,
extended-section execution, address-of-component coverage or full sweep.

Historical queue: 876 cells across 27 sources; 1404 of 2280 resolved.
B04 zero. Separate 22 narrow-comparison failures remain outside the
historical count. Preliminary B13 inspection of the PDP6 base O2
reducer shows the final RTL *CAI_reg pattern compares the masked
register as the left operand, whereas emitted CAI places that
operand in the effective-address field without swapping the
relational condition. The related *CAI_const_plus_reg pattern also
requires review. No B13 repair or new B13 execution claimed.

Transition manifest: manifests/PDP10-GCC-PACKED-COMPLEX-REPLAY-20261201-v1.tsv.
Guard manifest: manifests/PDP10-GCC-PACKED-COMPLEX-GUARDS-20261201-v1.tsv.
Remaining queue: manifests/PDP10-GCC-RUNTIME-CLASSIFIED-20261201-v18.tsv.
Evidence: $HOME/tmp/gcc-packed-complex-v1.5NiCIl79/.
See pdp10-doc/TOOLCHAIN/GCC-PACKED-COMPLEX-PHYSICAL-WORDS-20261201-V1.MD.

## GCC indexed CAI comparison repair and B13 closure (2026-12-01)

Both *CAI_reg and *CAI_const_plus_reg in gcc/config/pdp10/pdp10.md
placed the masked index expression in the effective-address operand
and the other operand in the accumulator, but emitted the original
RTL relation. Exchange the relation using swap_condition before
selecting the direct skip or its negation for skip-over-JRST. Use
the PDP-10 signed comparison predicate and a local operand copy.
No additional target instructions or runtime dependencies.

Original arith-rand.c: 0/33 before, 33/33 staged and installed,
including Os. Original signed-short magnitude reducer: 22/44 before,
44/44 staged and installed. New gcc-indexed-cai-relations-v1.c:
11/44 before, 44/44 staged and installed. All six relations,
plain and displaced indices, 18-bit wrapping, negative comparands,
high-word bits and both branch lengths are covered. An initial
off-by-one expected value at the wrap boundary was corrected and all
12 oracle entries checked independently on the host before final replay.
All 121 replay images and BSS extents retain their original sizes;
installed assembly equals staged assembly. All 2092 accumulated
guards (2056 runtime, 36 compile_only) and 568 comparison guards
(496 runtime, 72 compile_only) retain status and byte-identical
assembly. Guard selections can overlap. No speed measurement.

Installed cc1 SHA256:
5b7dd862bc6e4322118093b909bd4881a08ea21f7c4da3ad31599964ccb4b455.
Previous compiler backed up. Historical queue: 843 cells across
26 sources, 1437 of 2280 resolved. B13 zero; the separate 22 failing
magnitude reducer cells are also resolved. All 60 B06 cells reproduce
on the B13 candidate. A diagnostic copy of 20020226-1.c first fails
assertion 10 (constant-count wide right rotation expression) on PDP-6
O0/O2/Os. No B06 repair claimed. No full sweep, KCC replay, extended
section verification or DAIMOS modification.

Transition manifest: manifests/PDP10-GCC-INDEXED-CAI-REPLAY-20261201-v1.tsv.
Guard manifest: manifests/PDP10-GCC-INDEXED-CAI-GUARDS-20261201-v1.tsv.
Remaining queue: manifests/PDP10-GCC-RUNTIME-CLASSIFIED-20261201-v19.tsv.
Evidence: $HOME/tmp/gcc-indexed-cai-v1.C9zwgVz9/.
See pdp10-doc/TOOLCHAIN/GCC-INDEXED-CAI-RELATIONS-20261201-V1.MD.

## GCC native wide arithmetic and rotation repair (2026-12-01)

B06: 60/60 historical failures now pass, staged and installed.
Generic rotation recognition assumed a contiguous 72-bit value.
Preserve shift expressions for normalized 71-bit DImode. Native
umulsidi3 uses 35-bit nonnegative payload products, corrects the
high limb and replicates the sign. Preserve physical full-word
extractions and native extensions through combine and gen_lowpart.
Restrict the single-LSHC right shift shortcut to counts >=36.

Two generated independent physical-word oracles (88 cells) fail
on the previous compiler and pass on the final compiler. Intermediate
candidates which passed the original cases were rejected by the new
shift boundary and extension cases. Original test sources unchanged.

All 148 installed replay cells pass with staged-identical assembly.
3489 unique guards: 3273 runtime pass, 216 compile_only, no status
changes. 3383 assembly-identical, 106 changed across five sources.
BSS unchanged across replay and runtime guards. Historical image
deltas: rotation -10..+14, Karatsuba +5..+38 words. Runtime guard
image deltas: 3219 unchanged, 6 -1, 41 +2, 3 +3, 4 +5 words.
No new runtime dependency; peak stack and speed not measured.

Installed cc1 SHA256:
af51b823ac1e66fa5fc188c1f78bdc5260a7ad884d635619b53812140218e512.
Previous compiler backed up. Historical GCC queue: 783 cells across
24 sources; 1497 of 2280 resolved. B06 zero. Next B07 wide-character
literal construction. No full sweep, separate raw-72-bit runtime,
extended-section verification, KCC replay or DAIMOS modification.

Transition manifest: manifests/PDP10-GCC-NATIVE-WIDE-OPS-REPLAY-20261201-v1.tsv.
Guard manifest: manifests/PDP10-GCC-NATIVE-WIDE-OPS-GUARDS-20261201-v1.tsv.
Remaining queue: manifests/PDP10-GCC-RUNTIME-CLASSIFIED-20261201-v20.tsv.
Evidence: $HOME/tmp/gcc-wide-rotate-v1.byLsnWur/.
See pdp10-doc/TOOLCHAIN/GCC-NATIVE-WIDE-OPS-20261201-V1.MD.

## GCC wide-character literal storage repair (2026-12-01)

B07: 88/88 historical failures now pass, staged and installed.
Wide STRING_CST elements use five host octets with explicit storage
metadata. Separate host lengths, target address units and logical
element counts; retain all 36 escape bits, signed wide character
values and the ninth bit of concatenated narrow elements. Correct
array bounds, exact initializer extents, automatic-array copying
and constant pooling. Target GNU89 accepts C99 universal character
names as an extension; strict C89 diagnostics remain.

Two new GCC-only oracles pass 88/88 cells (0/88 before). All 176
installed replay cells match staged assembly. Additional controls:
396 exact assembly-data objects, 32 execution checks across string
modes and eight diagnostic checks. Original historical sources
unchanged.

4877 unique guard cells retain status: 4265 runtime pass, 60 codegen
pass, 288 compile_only and 264 existing B10 run_fail. Assembly is
identical in 4833; only 44 widechar-1.c codegen cells change.
All 4265 runtime guard images and BSS sizes are unchanged. Replay
image deltas: historical wide literal +70..+110, wchar_t +3..+5,
new word oracle +23..+58, new bit oracle -199..-196 words.
Replay BSS unchanged. No new runtime dependency; peak stack and
speed not measured.

Installed cc1 SHA256:
6fc5848a951ec53ab3526d216b0c228b706b28665673b5b726e7bd30cbbd9641.
Previous compiler backed up. Historical GCC queue: 695 cells across
22 sources; 1585 of 2280 resolved. B07 zero.

B08 diagnostic experiment only: home remaining incoming register
words and adjust the va_list starting offset. 176/308 pass
(va-arg-3, va-arg-7, va-arg-16 and va-arg-19); 132 remain failing
(991216-3, va-arg-15 and va-arg-17). Multiword argument register
and stack ordering require further investigation. Experiment not
accepted or installed. Source restored and rebuilt byte-identical
to verified B07 compiler. All 308 B08 historical cells remain open.
Experimental evidence: B08-diagnostic-v1/ under the evidence root.

No full sweep, raw-72-bit runtime, extended-section verification,
KCC replay or DAIMOS modification.

Transition manifest: manifests/PDP10-GCC-WIDE-LITERALS-REPLAY-20261201-v1.tsv.
Guard manifest: manifests/PDP10-GCC-WIDE-LITERALS-GUARDS-20261201-v1.tsv.
Remaining queue: manifests/PDP10-GCC-RUNTIME-CLASSIFIED-20261201-v21.tsv.
Evidence: $HOME/tmp/gcc-wide-literals-v1.uBTXp1oG/.
See pdp10-doc/TOOLCHAIN/GCC-WIDE-LITERALS-20261201-V1.MD.

## GCC legacy varargs cursor repair (2026-12-01)

B08: all 308 historical failures pass unchanged, staged and installed.
Home unused incoming registers in native word order and retain the
original caller stack boundary. A tagged one-word va_list represents
the remaining register window and stack position; split multiword
values use an aligned temporary, complete register values remain
in native memory order. Fixed-size stack-only aggregates account for
both logical slots and physical stack words. ANSI lists remain
ordinary stack cursors. A conservative whole-tree proof retains
direct stack lowering for private local cursors; copies and escapes
use the general path. External calling convention unchanged.

Two new GCC-only regressions pass 88/88 cells (0/88 before).
All 396 installed replay cells match staged assembly. 5053 prior
guard cells recompiled using 2858 unique original commands; all
assembly-identical, not a fresh simulator replay. 1553 additional
guard cells replayed: 1435 pass, 36 compile_only, 82 existing B09
run_fail, no status changes. Both mixed KCC/GCC variadic compatibility
scripts pass. BSS unchanged across replay and executed passing guards.
Guard image deltas -1..+229 words; historical B08 image deltas
-1..+489 words. Generic cursor paths increase code and may need
stack temporaries; peak stack and speed unmeasured. No new runtime
dependency. GCC compiler-private va_list interchange across old/new
compiler versions not validated; recompile code exchanging lists.

Installed cc1 SHA256:
d825a30bca1bc8a7708e6c5c5f42e017dedc71f098acb4a7396c56456836f40f.
Previous compiler backed up. Historical queue: 387 cells across 15
sources, 1893/2280 resolved. B08 zero. B09 still 82 failures.
Preliminary tmp.c optimized aggregate-copy inspection identifies
a raw stack pointer left-half count used in a byte-pointer selector
test; no B09 repair claimed. Legacy variable-sized aggregates,
extended sections, raw-72-bit mode and full sweep unverified.
No DAIMOS modification.

Transition manifest: manifests/PDP10-GCC-LEGACY-VARARGS-REPLAY-20261201-v1.tsv.
Guard manifest: manifests/PDP10-GCC-LEGACY-VARARGS-GUARDS-20261201-v1.tsv.
Remaining queue: manifests/PDP10-GCC-RUNTIME-CLASSIFIED-20261201-v22.tsv.
Evidence: $HOME/tmp/gcc-legacy-varargs-v1.s9jhMMAV/.
See pdp10-doc/TOOLCHAIN/GCC-LEGACY-VARARGS-20261201-V1.MD.

## GCC aggregate varargs and narrow-register repair (2026-12-01)

B09: 82/82 historical failures now pass. All 104 cells in the three
original sources pass; the 22 previously passing cells remain green.
Materialize frame-relative addresses before byte-pointer conversion,
retain word alignment of aggregate slots, correct dynamic outgoing
argument size and word-offset calculations, and use byte pointers
for the variable-sized memcpy interface. Combine must not assume
upper physical AC bits are zero after narrow integer operations.

Two new GCC-only regressions pass 88/88 cells (11 pass, 33 run_fail,
44 compiler_ice before). All 192 installed replay cells match
staged assembly. 7002 accumulated guard cells recompiled using
3947 distinct original commands: 6652 assembly-identical, 350
changed cells replayed (258 previous pass, 82 B09 recoveries,
10 compile_only). No regression. 264 B10 failures remain unchanged.
The guard manifest excludes 104 overlapping replay keys.

BSS unchanged across all 340 freshly executed runtime guards and
all replay cells with a previous linked image. Historical image
deltas: tmp.c -19..-11, va-arg-22.c -253..-112, 20020412-1.c
+10..+94 words. New narrow-register test 0..+2; variable-sized
aggregate regression has no baseline image (compiler ICE).
No new runtime dependencies. Peak stack and speed not measured.

Installed cc1 SHA256:
d7e5942ad7c807ab39254f40d659bb95a3e98c79885766f32bef0bfdb93f0fa5.
Previous compiler backed up. Historical queue: 305 cells across
12 sources; 1975/2280 resolved. B09 zero. B10 264, B11 8, B12 33.
No full sweep, raw-72-bit or extended-section validation, KCC
replay or DAIMOS modification. Variable-sized legacy va_list
traversal not separately validated.

Transition manifest: manifests/PDP10-GCC-AGGREGATE-VARARGS-REPLAY-20261201-v1.tsv.
Guard manifest: manifests/PDP10-GCC-AGGREGATE-VARARGS-GUARDS-20261201-v1.tsv.
Remaining queue: manifests/PDP10-GCC-RUNTIME-CLASSIFIED-20261201-v23.tsv.
Evidence: $HOME/tmp/gcc-aggregate-varargs-v1.0Z4o1g1i/.
See pdp10-doc/TOOLCHAIN/GCC-AGGREGATE-VARARGS-20261201-V1.MD.

## GCC target-character string builtin repair (2026-12-01)

B10: all 264 historical failures repaired; 352/352 original
source cells pass. Bounded logical target-character reading
replaces host string searches for 9-bit literals. Preserve all
nine bits, target character offsets, embedded NUL semantics,
argument side effects and runtime fallbacks. Reject writable
literal and wide-string data as immutable narrow string values.
Empty/single-character and span transformations and bounded
append reductions use the existing library declarations.

Three new GCC-only regressions pass 132/132 cells (66 pass,
66 run_fail before). All 484 installed acceptance cells match
staged assembly. 7090 accumulated guard cells recompiled using
3995 distinct original commands: 6749 assembly-identical,
341 changed cells replayed (264 B10 recoveries, 77 previous
pass). No regressions. Guard manifest excludes 352 overlapping
acceptance cells. Historical changed image deltas -107..+287
words; 77 BSS increases of one word, due to linking the
existing bundled string fragment containing strtok state.
No new runtime helpers or library modifications; smaller
archive-member granularity deferred as a separate RAM task.
Peak stack and execution speed not measured.

Installed cc1 SHA256:
f6c6e45aa6c4dfb4bed45649b812626b2dafaba45d6bcb70e186f454d2753513.
Previous compiler backed up. Transition manifest:
manifests/PDP10-GCC-STRING-BUILTINS-REPLAY-20261201-v1.tsv.
Guard manifest: manifests/PDP10-GCC-STRING-BUILTINS-GUARDS-20261201-v1.tsv.
B10 closure queue: manifests/PDP10-GCC-RUNTIME-CLASSIFIED-20261201-v24.tsv.
Evidence: $HOME/tmp/gcc-string-builtins-v1.OOREQSPR/.
See pdp10-doc/TOOLCHAIN/GCC-STRING-BUILTINS-20261201-V1.MD.

## GCC B12 incidental recovery verification (2026-12-01)

All 33 historical optimized nested-call/live-field failures
already pass with the pre-B10 compiler. Full original-source
replay: 44/44 on both pre-B10 and installed B10, identical
assembly. All 33 original audit report and source hashes
verified. Saved PDP6 base O2 snapshots immediately before and
after the addressable partial-store repair reproduce fail then
pass. Four previously missing character-field initializations
are present after that repair. Earlier member-array work also
changed the assembly but did not yet repair the failure.
No additional B12 compiler change was needed.
Historical optimized image deltas -2..+6 words; BSS unchanged.

Transition manifest:
manifests/PDP10-GCC-NESTED-LIVE-FIELDS-REPLAY-20261201-v1.tsv.
Remaining queue: manifests/PDP10-GCC-RUNTIME-CLASSIFIED-20261201-v25.tsv.
Eight B11 stdio cells remain, all reproduced on the installed
compiler. 2272/2280 historical cells resolved. Evidence:
$HOME/tmp/gcc-string-builtins-v1.OOREQSPR/B12-*/.
See retrospective section in
pdp10-doc/TOOLCHAIN/GCC-ADDRESSABLE-PARTIAL-STORE-20261130-V1.MD.
No full sweep, extended sections, alternate string-byte-size
sweep, KCC replay or DAIMOS modification claimed.

## 1. Evidence and provenance

- Testkit: 7cc54461b29218673dc2c0c4672dfa5f84301141.
- GCC: a52f132108e3616f78d99206ff42f299acb7126a, installed cc1 SHA256 06d8e0b91a310f4cce0c2375eed841e886d17ae37386c8aeb1a8af8d2fd23386.
- KCC: e3d97f98c39fb0cd10e503201ace1f5bff265b86, source-matched staged binary SHA256 1b0aa682f3d2783536de823f34f0c7908566e6c0e7491234a3f5ca4056f60fd7.
- Installed KCC SHA256 98c6baf40d1b7641561f0a05e90e8509e8990fecd9dc18a40083dfe0666b4799 is older and not replaced.
- GCC and staged KCC use identical installed DAS, DLINK and P10RUN binaries and compiler-owned runtime archive SHA256 a76e9515d70d365b6c1c8f96a5642b58713128400b7cbf5b3667d511c22bb26c.
- Local evidence: workdir/failure-audit-v1-20261130.UYjIt8Rg/ (gitignored). Selection, per-cell outcomes, diagnostics, raw checkpoints, logs, origins and setup logs retained there.
- Matrix SHA256: b967a1d9087ce875b8298af91551247fc2ab0b365d8ee968fee9abe1c388a41d.

## 2. Historical sweep results

| Run | Selected | PASS | Compile only | Failed |
|---|---:|---:|---:|---:|
| 2026-11-27 full sweep | 127267 | 118088 | 3144 | 6035 |
| KCC v61b replay | 1042 | 606 | 0 | 436 |
| KCC v61c replay | 1042 | 606 | 0 | 436 |

Full sweep original GCC: 244 compile, 65 link, 2947 run, 25 policy, 1 timeout.
Full sweep original KCC: 2196 compile, 38 link, 249 run, 258 policy, 12 timeout.
The two partial replays and older manifests overlap; never add their failure counts.
485 compatible initial reports (including the initial tracked manifest) and 163 additional tracked manifests were inspected.
Intentional mutation/injected/negative-control path names were excluded from scratch report discovery; other scratch experiments may still be represented.
Only fresh current matrix results decide active-cell status.
Deduplication key: test path, machine, compiler, profile, kind. 9219 active and 1324 inactive unique keys.
152 additional selections were marked not_run (incomplete observations, not proof of failure).

## 3. Fresh replay results

| Outcome | GCC | KCC | Total |
|---|---:|---:|---:|
| pass | 4007 | 2326 | 6333 |
| compile_only | 0 | 90 | 90 |
| compile_fail | 20 | 82 | 102 |
| link_fail | 0 | 40 | 40 |
| run_fail | 2243 | 133 | 2376 |
| timeout | 1 | 1 | 2 |
| policy_fail | 16 | 260 | 276 |
| Selected | 6287 | 2932 | 9219 |

Completed: 9219; passed: 6333; compilation-only: 90; observed failures: 2796; incomplete: 0.
A compilation-only result is not proof of correct guest execution. A passing historical incomplete selection is not a proven repaired failure.
No inactive or incomplete cell is counted as repaired.
Previously observed failures (excluding incomplete-only historical keys): 9067; current pass/ok 6181, compile-only 90, failure 2796, pending 0.
Previously observed compiler ICE keys still active: 561; current ICE 0, pass/ok 517, compile-only 0, other failure 44, pending 0.

### Original full sweep transition (6035 original failed cells)

| Current status | GCC | KCC | Total |
|---|---:|---:|---:|
| compile_fail | 20 | 82 | 102 |
| inactive | 8 | 1162 | 1170 |
| link_fail | 0 | 40 | 40 |
| pass | 994 | 1091 | 2085 |
| policy_fail | 16 | 244 | 260 |
| run_fail | 2243 | 133 | 2376 |
| timeout | 1 | 1 | 2 |

## 4. Remaining observed failures, ordered by triage priority

Groups use compiler, source, kind, current stage and normalized diagnostic. They are symptom groups, not unique proven defects. Counts are exact cells; machine/profile identities and raw evidence are in the remaining TSV. Guest assertion values are octal as printed by P10RUN.

| Category | Cells | Groups |
|---|---:|---:|
| P1 compilation rejection | 78 | 6 |
| P1 missing header / hosted interface | 24 | 7 |
| P1 missing symbol / runtime interface | 40 | 10 |
| P2 runtime assertion or guest exit | 2080 | 61 |
| P2 timeout (cause unverified) | 2 | 2 |
| P3 code generation / diagnostic policy | 276 | 86 |
| Test oracle / unsigned character contract | 296 | 8 |

### P1 compilation rejection

#### KCC

| Test | Cells | Observed diagnostic |
|---|---:|---|
| `tests/codegen/upstream-gcc/compile/20010327-1.c` | 22 | "tests/codegen/upstream-gcc/compile/20010327-1.c", line 4: Integer constant required as initializer \| ? KCC - 1 error detected |
| `tests/codegen/upstream-gcc/compile/20011114-1.c` | 22 | "tests/codegen/upstream-gcc/compile/20011114-1.c", line 3: Integer constant required as initializer \| ? KCC - 1 error detected |
| `tests/codegen/upstream-gcc/compile/920625-2.c` | 22 | "tests/codegen/upstream-gcc/compile/920625-2.c", line 103: Symbol "freeReturnStruct" previously declared with different type "" \| ? KCC - 1 error detected |
| `tests/semantic/upstream/wide-int/ashldi-1.c` | 2 | "tests/semantic/upstream/wide-int/ashldi-1.c", line 23: Integer constant overflow \| "tests/semantic/upstream/wide-int/ashldi-1.c", line 26: Integer constant overflow \| "tests/semantic/upstream/wide-int/ashldi-1.c", line 30: Integer constant overflow \| "tests/semantic/upstream/wide-int/ashldi-1.c", line 31: Integer constant overflow |
| `tests/semantic/upstream/wide-int/ashrdi-1.c` | 2 | "tests/semantic/upstream/wide-int/ashrdi-1.c", line 94: Integer constant overflow \| "tests/semantic/upstream/wide-int/ashrdi-1.c", line 95: Integer constant overflow \| "tests/semantic/upstream/wide-int/ashrdi-1.c", line 96: Integer constant overflow \| "tests/semantic/upstream/wide-int/ashrdi-1.c", line 97: Integer constant overflow |
| `tests/todo/generic/builtin-noret-1.c` | 8 | "tests/todo/generic/builtin-noret-1.c", line 64: Symbol "_exit" previously declared with different type "" \| ? KCC - 1 error detected |

### P1 missing header / hosted interface

#### GCC

| Test | Cells | Observed diagnostic |
|---|---:|---|
| `tests/semantic/upstream/extensions/stdio-opt-1.c` | 4 | tests/semantic/upstream/extensions/stdio-opt-1.c:17: 'FILE' undeclared (first use in this function) \| tests/semantic/upstream/extensions/stdio-opt-1.c:17: (Each undeclared identifier is reported only once \| tests/semantic/upstream/extensions/stdio-opt-1.c:17: for each function it appears in.) \| tests/semantic/upstream/extensions/stdio-opt-1.c:17: 's_array' undeclared (first use in this function) |
| `tests/semantic/upstream/extensions/stdio-opt-3.c` | 4 | tests/semantic/upstream/extensions/stdio-opt-3.c:9: syntax error before '*' token \| tests/semantic/upstream/extensions/stdio-opt-3.c:14: 'FILE' undeclared (first use in this function) \| tests/semantic/upstream/extensions/stdio-opt-3.c:14: (Each undeclared identifier is reported only once \| tests/semantic/upstream/extensions/stdio-opt-3.c:14: for each function it appears in.) |
| `tests/todo/generic/980709-1.c` | 4 | tests/todo/generic/980709-1.c:1:18: math.h: No such file or directory |
| `tests/todo/generic/990826-0.c` | 4 | tests/todo/generic/990826-0.c:12:18: math.h: No such file or directory |
| `tests/todo/generic/gofast.c` | 4 | tests/todo/generic/gofast.c:51: 'stderr' undeclared (first use in this function) \| tests/todo/generic/gofast.c:51: (Each undeclared identifier is reported only once \| tests/todo/generic/gofast.c:51: for each function it appears in.) |

#### KCC

| Test | Cells | Observed diagnostic |
|---|---:|---|
| `tests/todo/generic/980709-1.c` | 2 | "tests/todo/generic/980709-1.c", line 3: Can't open include file, last tried "/usr/local/lib/kcc/include/math.h" \| ? KCC - 1 error detected |
| `tests/todo/generic/990826-0.c` | 2 | "tests/todo/generic/990826-0.c", line 14: Can't open include file, last tried "/usr/local/lib/kcc/include/math.h" \| ? KCC - 1 error detected |

### P1 missing symbol / runtime interface

#### KCC

| Test | Cells | Observed diagnostic |
|---|---:|---|
| `tests/semantic/upstream/extensions/stdio-opt-1.c` | 2 | dlink: undefined symbol: stdout \| p10run: link failed |
| `tests/semantic/upstream/extensions/stdio-opt-2.c` | 2 | dlink: undefined symbol: printf \| p10run: link failed |
| `tests/semantic/upstream/extensions/stdio-opt-3.c` | 2 | dlink: undefined symbol: stdout \| p10run: link failed |
| `tests/semantic/upstream/extensions/va-arg-21.c` | 2 | dlink: undefined symbol: vprintf \| p10run: link failed |
| `tests/todo/generic/20020406-1.c` | 2 | dlink: undefined symbol: printf \| p10run: link failed |
| `tests/todo/generic/920501-8.c` | 2 | dlink: undefined symbol: printf \| p10run: link failed |
| `tests/todo/generic/941014-2.c` | 2 | dlink: undefined symbol: printf \| p10run: link failed |
| `tests/todo/generic/arith-ll.c` | 22 | dlink: undefined symbol: printf \| p10run: link failed |
| `tests/todo/generic/gofast.c` | 2 | dlink: undefined symbol: stderr \| p10run: link failed |
| `tests/todo/generic/pdp10/strct-varg-1b.c` | 2 | dlink: undefined symbol: printf \| p10run: link failed |

### P2 runtime assertion or guest exit

#### GCC

| Test | Cells | Observed diagnostic |
|---|---:|---|
| `tests/semantic/base/base_switch_byteptr_live.c` | 44 | FAIL: __test_exit: got 000000000001 expected 000000000000 \| FAIL: fail_id: got 000000000001 expected 000000000000 |
| `tests/semantic/kcc-ported/bool-semantics.c` | 44 | FAIL: __test_exit: got 000000000003 expected 000000000000 |
| `tests/semantic/regression/byte_short_global_init_copy_more.c` | 44 | FAIL: __test_exit: got 000000000001 expected 000000000000 \| FAIL: fail_id: got 000000000001 expected 000000000000 |
| `tests/semantic/regression/global_packed_init_copy_more.c` | 44 | FAIL: __test_exit: got 000000000001 expected 000000000000 \| FAIL: fail_id: got 000000000001 expected 000000000000 |
| `tests/semantic/regression/kcc-wide-literal-v36b.c` | 44 | FAIL: __test_exit: got 000000000002 expected 000000000000 |
| `tests/semantic/regression/mixed_nested_fields_func.c` | 44 | FAIL: __test_exit: got 000000000001 expected 000000000000 \| FAIL: fail_id: got 000000000001 expected 000000000000 |
| `tests/semantic/regression/packed_struct_return_array_arg_deeper.c` | 44 | FAIL: __test_exit: got 000000000001 expected 000000000000 \| FAIL: fail_id: got 000000000001 expected 000000000000 |
| `tests/semantic/regression/pdp10-original-wide-karatsuba-v1.c` | 12 | FAIL: __test_exit: got 000000000001 expected 000000000000 \| FAIL: fail_id: got 000000000001 expected 000000000000 |
| `tests/semantic/regression/pdp10-original-wide-karatsuba-v1.c` | 4 | FAIL: __test_exit: got 000000000001 expected 000000000000 \| FAIL: fail_id: got 000000000002 expected 000000000000 |
| `tests/semantic/regression/pdp10-packed-unaligned-complex-v1.c` | 16 | FAIL: __test_exit: got 000000000001 expected 000000000000 \| FAIL: fail_id: got 000000000002 expected 000000000000 |
| `tests/semantic/runtime/runtime-qimem-corners.c` | 36 | FAIL: __test_exit: got 000000000100 expected 000000000000 \| FAIL: semantic_fail_id: got 000000000100 expected 000000000000 |
| `tests/semantic/runtime/runtime-reduce-dimode-bitwise-basic.c` | 36 | FAIL: semantic_fail_id: got 000000003061 expected 000000000000 |
| `tests/semantic/runtime/runtime-reduce-dimode-divmod-arbitrary.c` | 36 | FAIL: semantic_fail_id: got 000000007121 expected 000000000000 |
| `tests/semantic/runtime/runtime-reduce-struct-assign-small.c` | 27 | FAIL: __test_exit: got 000000002030 expected 000000000000 \| FAIL: semantic_fail_id: got 000000002030 expected 000000000000 |
| `tests/semantic/runtime/runtime-reduce-struct-blt-mixed-store.c` | 36 | FAIL: __test_exit: got 000000002501 expected 000000000000 \| FAIL: semantic_fail_id: got 000000002501 expected 000000000000 |
| `tests/semantic/runtime/runtime-reduce-struct-c8-arrayptr.c` | 36 | FAIL: __test_exit: got 000000002127 expected 000000000000 \| FAIL: semantic_fail_id: got 000000002127 expected 000000000000 |
| `tests/semantic/runtime/runtime-return-promote.c` | 36 | FAIL: __test_exit: got 000000000230 expected 000000000000 \| FAIL: semantic_fail_id: got 000000000230 expected 000000000000 |
| `tests/semantic/runtime/runtime-struct-pointer-fields.c` | 36 | FAIL: __test_exit: got 000000001100 expected 000000000000 \| FAIL: semantic_fail_id: got 000000001100 expected 000000000000 |
| `tests/semantic/runtime/runtime-struct-subword.c` | 36 | FAIL: __test_exit: got 000000000002 expected 000000000000 \| FAIL: semantic_fail_id: got 000000000002 expected 000000000000 |
| `tests/semantic/runtime/runtime-subword-stack.c` | 36 | FAIL: __test_exit: got 000000000001 expected 000000000000 \| FAIL: semantic_fail_id: got 000000000001 expected 000000000000 |
| `tests/semantic/upstream/extensions/20010518-2.c` | 16 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/semantic/upstream/extensions/20020227-1.c` | 44 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/semantic/upstream/extensions/eeprof-1.c` | 44 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/semantic/upstream/extensions/stdio-opt-2.c` | 3 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/semantic/upstream/extensions/string-opt-1.c` | 33 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/semantic/upstream/extensions/string-opt-10.c` | 33 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/semantic/upstream/extensions/string-opt-11.c` | 33 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/semantic/upstream/extensions/string-opt-12.c` | 33 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/semantic/upstream/extensions/string-opt-2.c` | 33 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/semantic/upstream/extensions/string-opt-3.c` | 33 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/semantic/upstream/extensions/string-opt-4.c` | 33 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/semantic/upstream/extensions/string-opt-9.c` | 33 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/semantic/upstream/generic/20021127-1.c` | 44 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/semantic/upstream/generic/20021127-2.c` | 44 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/semantic/upstream/generic/bitfld-1.c` | 44 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/semantic/upstream/generic/nestfunc-4.c` | 33 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/semantic/upstream/pdp10/pdp10/tmp.c` | 33 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/semantic/upstream/wide-int/20020226-1.c` | 44 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/semantic/validation-gcc/abi2/abi2_nested_calls_live_fields.c` | 33 | FAIL: __test_exit: got 000000000001 expected 000000000000 \| FAIL: fail_id: got 000000000001 expected 000000000000 |
| `tests/todo/generic/20020412-1.c` | 16 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/todo/generic/980526-2.c` | 44 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/todo/generic/991118-1.c` | 44 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/todo/generic/991216-3.c` | 44 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/todo/generic/arith-rand.c` | 33 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/todo/generic/bf-sign-2.c` | 44 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/todo/generic/bf64-1.c` | 44 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/todo/generic/generic/wchar_t-1.c` | 44 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/todo/generic/varargs/va-arg-15.c` | 44 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/todo/generic/varargs/va-arg-16.c` | 44 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/todo/generic/varargs/va-arg-17.c` | 44 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/todo/generic/varargs/va-arg-19.c` | 44 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/todo/generic/varargs/va-arg-22.c` | 33 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/todo/generic/varargs/va-arg-3.c` | 44 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/todo/generic/varargs/va-arg-7.c` | 44 | FAIL: __test_exit: got 000000000001 expected 000000000000 |

#### KCC

| Test | Cells | Observed diagnostic |
|---|---:|---|
| `tests/semantic/upstream/extensions/eeprof-1.c` | 22 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/todo/generic/960521-1.c` | 1 | FAIL: low-core break reached PC 000020 \| FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/todo/generic/980526-2.c` | 22 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/todo/generic/991014-1.c` | 22 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/todo/generic/991118-1.c` | 22 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/todo/generic/bf-sign-2.c` | 22 | FAIL: __test_exit: got 000000000001 expected 000000000000 |
| `tests/todo/generic/bf64-1.c` | 22 | FAIL: __test_exit: got 000000000001 expected 000000000000 |

### P2 timeout (cause unverified)

#### GCC

| Test | Cells | Observed diagnostic |
|---|---:|---|
| `tests/todo/generic/960521-1.c` | 1 | FAIL: SIMH output contains: Step expired \| FAIL: __test_exit: got 000000000001 expected 000000000000 |

#### KCC

| Test | Cells | Observed diagnostic |
|---|---:|---|
| `tests/todo/generic/960521-1.c` | 1 | FAIL: SIMH exited with status 124 \| FAIL: __test_exit: no readable examine output |

### P3 code generation / diagnostic policy

#### GCC

| Test | Cells | Observed diagnostic |
|---|---:|---|
| `tests/codegen/kcc-ported/vla-vla-switch-in-negative.c` | 16 | negative compile policy failures: source was not rejected (status=pass) |

#### KCC

| Test | Cells | Observed diagnostic |
|---|---:|---|
| `tests/codegen/kcc-ported/abi-first-call-lifetime.c` | 2 | forbidden_regex_matches=(?ims)^later:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:move\s+1[01],1\s*$) |
| `tests/codegen/kcc-ported/abs-query-movm-extended.c` | 4 | forbidden_regex_matches=(?ims)^lt:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*(?:skip\|jump\|cam\|jrst)[a-z]*\s+) \| (?ims)^le:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*(?:skip\|jump\|cam\|jrst)[a-z]*\s+) \| (?ims)^gt:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*(?:skip\|jump\|cam\|jrst)[a-z]*\s+) \| (?ims)^ge:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*(?:skip\|jump\|cam\|jrst)[a-z]*\s+) \| (?ims)^zgt:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*(?:skip\|jump\|cam\|jrst)[a-z]*\s+) \| (?ims)^zge:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*(?:skip\|jump\|cam\|jrst)[a-z]*\s+) \| (?ims)^zlt:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*(?:skip\|jump\|cam\|jrst)[a-z]*\s+) \| (?ims)^zle:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*(?:skip\|jump\|cam\|jrst)[a-z]*\s+) \| (?ims)^arr:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*(?:skip\|jump\|cam\|jrst)[a-z]*\s+) \| (?ims)^member:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*(?:skip\|jump\|cam\|jrst)[a-z]*\s+) \| missing_required_regex=(?ims)^lt:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*movm\s+) \| (?ims)^le:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*movm\s+) \| (?ims)^gt:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*movm\s+) \| (?ims)^ge:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*movm\s+) \| (?ims)^zgt:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*movm\s+) \| (?ims)^zge:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*movm\s+) \| (?ims)^zlt:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*movm\s+) \| (?ims)^zle:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*movm\s+) \| (?ims)^arr:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*movm\s+) \| (?ims)^member:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*movm\s+) \| (?ims)^arrms:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*movms\s+) |
| `tests/codegen/kcc-ported/abs-query-movm.c` | 1 | forbidden_regex_matches=(?ims)^f:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*(?:jumpge\|jumpl\|jrst)\s+) \| (?ims)^g:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*(?:jumpge\|jumpl\|jrst)\s+) \| missing_required_regex=(?ims)^f:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*movm\s+) \| (?ims)^g:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*movm\s+) |
| `tests/codegen/kcc-ported/abs-store-movm.c` | 1 | forbidden_regex_matches=(?ims)^ms_used:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*movem\s+) \| (?ims)^ms_discard:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*movem\s+) \| (?ims)^ptr_load:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*(?:skipl\|jump\|jrst)\s+) \| (?ims)^ptr_mm:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*move\s+[^\n]*,1$) \| (?ims)^ptr_ms:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*movem\s+) \| missing_required_regex=(?ims)^mm:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*movmm\s+) \| (?ims)^ms_used:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*movms\s+) \| (?ims)^ms_discard:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*movms\s+) \| (?ims)^ptr_load:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*movm\s+1,) \| (?ims)^ptr_mm:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*movmm\s+1,) \| (?ims)^ptr_ms:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*movms\s+) |
| `tests/codegen/kcc-ported/adjbp-helper-shared-scratch.c` | 1 | missing_required_regex=(?ims)\A(?:(?!^\s*PUSHJ\s*17,%ADJBPH).)*^\s*PUSHJ\s*17,%ADJBPH[^\n]*\n(?:(?!^\s*PUSHJ\s*17,%ADJBPH).)*^\s*PUSHJ\s*17,%ADJBPH[^\n]*\n(?:(?!^\s*PUSHJ\s*17,%ADJBPH).)*\Z \| (?ims)\A(?:(?!^\s*PUSH\s*17,13).)*^\s*PUSH\s*17,13[^\n]*\n(?:(?!^\s*PUSH\s*17,13).)*\Z \| (?ims)\A(?:(?!^\s*PUSH\s*17,14).)*^\s*PUSH\s*17,14[^\n]*\n(?:(?!^\s*PUSH\s*17,14).)*\Z \| (?ims)\A(?:(?!^\s*PUSH\s*17,15).)*^\s*PUSH\s*17,15[^\n]*\n(?:(?!^\s*PUSH\s*17,15).)*\Z \| (?ims)\A(?:(?!^\s*POP\s*17,13).)*^\s*POP\s*17,13[^\n]*\n(?:(?!^\s*POP\s*17,13).)*\Z \| (?ims)\A(?:(?!^\s*POP\s*17,14).)*^\s*POP\s*17,14[^\n]*\n(?:(?!^\s*POP\s*17,14).)*\Z \| (?ims)\A(?:(?!^\s*POP\s*17,15).)*^\s*POP\s*17,15[^\n]*\n(?:(?!^\s*POP\s*17,15).)*\Z |
| `tests/codegen/kcc-ported/adjbp-helper-shared-scratch.c` | 1 | missing_required_regex=(?ims)\A(?:(?!^\s*PUSH\s*17,13).)*^\s*PUSH\s*17,13[^\n]*\n(?:(?!^\s*PUSH\s*17,13).)*\Z \| (?ims)\A(?:(?!^\s*PUSH\s*17,14).)*^\s*PUSH\s*17,14[^\n]*\n(?:(?!^\s*PUSH\s*17,14).)*\Z \| (?ims)\A(?:(?!^\s*PUSH\s*17,15).)*^\s*PUSH\s*17,15[^\n]*\n(?:(?!^\s*PUSH\s*17,15).)*\Z \| (?ims)\A(?:(?!^\s*POP\s*17,13).)*^\s*POP\s*17,13[^\n]*\n(?:(?!^\s*POP\s*17,13).)*\Z \| (?ims)\A(?:(?!^\s*POP\s*17,14).)*^\s*POP\s*17,14[^\n]*\n(?:(?!^\s*POP\s*17,14).)*\Z \| (?ims)\A(?:(?!^\s*POP\s*17,15).)*^\s*POP\s*17,15[^\n]*\n(?:(?!^\s*POP\s*17,15).)*\Z |
| `tests/codegen/kcc-ported/adjbp-helper.c` | 1 | structured_check_failures=expected one call to ADJBPH \| subone still calls ADJBPH \| subone missing HRRZ \| castaddone does not keep direct IBP in AC1 |
| `tests/codegen/kcc-ported/adjbp-small-constant-pdp6.c` | 1 | forbidden_regex_matches=%ADJBPH \| missing_required_regex=(?ims)\A(?:(?!^\s*ibp\s).)*^\s*ibp\s[^\n]*\n(?:(?!^\s*ibp\s).)*^\s*ibp\s[^\n]*\n(?:(?!^\s*ibp\s).)*\Z |
| `tests/codegen/kcc-ported/adjbp-small-negative-ka10.c` | 1 | forbidden_regex_matches=(?ims)^m1:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?%ADJBPH \| (?ims)^m2:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?%ADJBPH \| (?ims)^m3:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?%ADJBPH \| (?ims)^m4:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?%ADJBPH \| (?ims)^m5:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?%ADJBPH \| missing_required_regex=(?ims)^m1:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hrrz\s+16,0\(17\) \| (?ims)^m2:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hrrz\s+16,0\(17\) \| (?ims)^m3:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hrrz\s+16,0\(17\) \| (?ims)^m4:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hrrz\s+16,0\(17\) \| (?ims)^m5:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hrrz\s+16,0\(17\) |
| `tests/codegen/kcc-ported/adjbp-small-negative-ki10.c` | 1 | forbidden_regex_matches=(?ims)^m1:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?%ADJBPH \| (?ims)^m2:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?%ADJBPH \| (?ims)^m3:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?%ADJBPH \| (?ims)^m4:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?%ADJBPH \| (?ims)^m5:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?%ADJBPH \| missing_required_regex=(?ims)^m1:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hrrz\s+16,0\(17\) \| (?ims)^m2:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hrrz\s+16,0\(17\) \| (?ims)^m3:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hrrz\s+16,0\(17\) \| (?ims)^m4:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hrrz\s+16,0\(17\) \| (?ims)^m5:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hrrz\s+16,0\(17\) |
| `tests/codegen/kcc-ported/adjbp-small-negative-pdp6.c` | 1 | forbidden_regex_matches=(?ims)^m1:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?%ADJBPH \| (?ims)^m2:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?%ADJBPH \| (?ims)^m3:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?%ADJBPH \| (?ims)^m4:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?%ADJBPH \| (?ims)^m5:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?%ADJBPH \| missing_required_regex=(?ims)^m1:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hrrz\s+16,0\(17\) \| (?ims)^m2:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hrrz\s+16,0\(17\) \| (?ims)^m3:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hrrz\s+16,0\(17\) \| (?ims)^m4:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hrrz\s+16,0\(17\) \| (?ims)^m5:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hrrz\s+16,0\(17\) |
| `tests/codegen/kcc-ported/aoja-fold.c` | 1 | missing_required_regex=(?im)^\s*aoja\s+1,%L[0-9]+ |
| `tests/codegen/kcc-ported/bitwise-literal.c` | 1 | forbidden_regex_matches=(?im)^\s*movei\s+[0-9]+,(0?123456\|0?777\|0?123)\s*$ \| missing_required_regex=(?im)^\s*iori\s+1,0?123456 \| (?im)^\s*andi\s+1,0?777 \| (?im)^\s*xori\s+1,0?123 \| (?im)^\s*tlo\s+1,0?123456 |
| `tests/codegen/kcc-ported/cheap-optimizer-1-6.c` | 4 | structured_check_failures=addarg: missing ^\s*add\s+1,2 \| addarg: forbidden ^\s*move\s+3,2 \| andarg: missing ^\s*and\s+1,2 \| bitzero: missing ^\s*trn[en]\s+1,0?777 \| bithigh: missing ^\s*tln[en]\s+1,0?777000 \| storezero: missing ^\s*setzb\s+1, \| storeones: missing ^\s*setob\s+1, \| storeones: forbidden ^\s*seto\s+1 \| complement: missing ^\s*setcm\s+1,0\(1\) \| complement: forbidden ^\s*move\s+[0-9]+,0\(1\) |
| `tests/codegen/kcc-ported/cheap-optimizer-1-6.c` | 4 | structured_check_failures=addarg: missing ^\s*add\s+1,2 \| andarg: missing ^\s*and\s+1,2 \| addone: missing ^\s*addi\s+1,1 \| addone: forbidden ^\s*movei\s+[0-9]+,1 \| bitzero: missing ^\s*trn[en]\s+1,0?777 \| bithigh: missing ^\s*tln[en]\s+1,0?777000 \| storezero: missing ^\s*setzb\s+1, \| storeones: missing ^\s*setob\s+1, \| complement: missing ^\s*setcm\s+1,0\(1\) \| twice not folded to one-register doubling |
| `tests/codegen/kcc-ported/cheap-optimizer-final.c` | 4 | structured_check_failures=eqc: missing ^\s*cai[a-z]*\s+[0-7]+,7 \| eqc: forbidden ^\s*(?:movei\|movni)\s+[0-7]+,7 \| nec: missing ^\s*cai[a-z]*\s+[0-7]+,7 \| nec: forbidden ^\s*(?:movei\|movni)\s+[0-7]+,7 \| ltc: missing ^\s*cai[a-z]*\s+[0-7]+,7 \| ltc: forbidden ^\s*(?:movei\|movni)\s+[0-7]+,7 \| csub: missing ^\s*movn\s+1,1 \| csub: missing ^\s*addi\s+1,7 \| csub: forbidden ^\s*sub\s+ \| idx1: missing ^\s*move\s+1,1\([0-7]+\) \| idx3: missing ^\s*move\s+1,3\([0-7]+\) \| asgn: missing ^\s*movem\s+2,0\(1\) \| asgn: missing ^\s*move\s+1,2 \| asgn: forbidden ^\s*move\s+1,3 \| asadd: missing ^\s*movem\s+[0-7]+,0\(1\) \| dupidx: missing ^\s*lsh\s+1,1 \| cmp_sc: missing ^\s*move\s+2,0?10 \| cmp_sc: missing ^\s*lsh\s+2,0?33 \| cmp_sc: missing ^\s*ash\s+2,-0?33 \| casadd: missing ^\s*addb\s+2,0\(1\) \| casadd: missing ^\s*move\s+1,2 \| casadd: forbidden ^\s*move\s+3,2 \| casand: missing ^\s*andb\s+2,0\(1\) \| casand: missing ^\s*move\s+1,2 \| casand: forbidden ^\s*move\s+3,2 \| casor: missing ^\s*iorb\s+2,0\(1\) \| casor: missing ^\s*move\s+1,2 \| casor: forbidden ^\s*move\s+3,2 \| casxor: missing ^\s*xorb\s+2,0\(1\) \| casxor: missing ^\s*move\s+1,2 \| casxor: forbidden ^\s*move\s+3,2 \| dupidx: indexed load count 2 \| dupand: indexed load count 0 \| dupor: indexed load count 0 |
| `tests/codegen/kcc-ported/cheap-optimizer-final.c` | 4 | structured_check_failures=idx1: missing ^\s*move\s+1,1\([0-7]+\) \| idx1: forbidden ^\s*addi\s+ \| idx3: missing ^\s*move\s+1,3\([0-7]+\) \| idx3: forbidden ^\s*addi\s+ |
| `tests/codegen/kcc-ported/cheap-optimizer-pass.c` | 4 | structured_check_failures=copy_store MOVE temporary followed by MOVEM |
| `tests/codegen/kcc-ported/constant-branch-chain.c` | 5 | forbidden_regex_matches=(?ims)^signed_chain:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:cai\|cam\|jump\|skip) \| (?ims)^unsigned_chain:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:cai\|cam\|jump\|skip) |
| `tests/codegen/kcc-ported/constant-negation-fold.c` | 1 | forbidden_regex_matches=(?im)movei\s+([0-7]+),0*32\s*$ \| (?im)movn\s+[0-7]+,[0-7]+\s*$ \| missing_required_regex=(?im)lsh\s+[0-7]+,-0*32\s*$ \| (?im)lsh\s+[0-7]+,0*32\s*$ |
| `tests/codegen/kcc-ported/dead-local-store.c` | 5 | forbidden_regex_matches=(?ims)^dead_scalar:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:12345\|movem) \| (?ims)^dead_wide:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:12345670123\|movem) |
| `tests/codegen/kcc-ported/dead-store-fold.c` | 1 | missing_required_regex=(?im)^\s*addi\s+2,1\s*$ \| (?ims)\A(?:(?!^\s*movem\s+[0-7]+,0\(1\)\s*$).)*^\s*movem\s+[0-7]+,0\(1\)\s*$\n(?:(?!^\s*movem\s+[0-7]+,0\(1\)\s*$).)*\Z |
| `tests/codegen/kcc-ported/dimode-compare-registers.c` | 8 | structured_check_failures=comparison spilled an operand pair |
| `tests/codegen/kcc-ported/dimode-div-minus-one.c` | 1 | forbidden_regex_matches=%DIDIV |
| `tests/codegen/kcc-ported/dimode-div-one-scratch.c` | 8 | structured_check_failures=divider carry extraction counts |
| `tests/codegen/kcc-ported/dimode-div-one.c` | 4 | forbidden_regex_matches=%DIDIV \| (?ims)^sq:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*SETZ\s+) \| (?ims)^uq:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*SETZ\s+) \| missing_required_regex=(?ims)^sr:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:\|^\s*SETZ\s+).)*^\s*SETZ\s+[^\n]*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:\|^\s*SETZ\s+).)*^\s*SETZ\s+[^\n]*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:\|^\s*SETZ\s+).)*(?=^[A-Za-z_][A-Za-z0-9_]*:\|\Z) \| (?ims)^ur:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:\|^\s*SETZ\s+).)*^\s*SETZ\s+[^\n]*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:\|^\s*SETZ\s+).)*^\s*SETZ\s+[^\n]*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:\|^\s*SETZ\s+).)*(?=^[A-Za-z_][A-Za-z0-9_]*:\|\Z) \| (?ims)\A(?:(?!^\s*jrst\s+(?:source\|usource)$).)*^\s*jrst\s+(?:source\|usource)$\n(?:(?!^\s*jrst\s+(?:source\|usource)$).)*^\s*jrst\s+(?:source\|usource)$\n(?:(?!^\s*jrst\s+(?:source\|usource)$).)*\Z |
| `tests/codegen/kcc-ported/dimode-div-register-fast.c` | 8 | structured_check_failures=sq: stack operation before register divider \| sr: stack operation before register divider \| uq: stack operation before register divider \| ur: stack operation before register divider |
| `tests/codegen/kcc-ported/dimode-div-single-sign.c` | 8 | missing_required_regex=(?ims)^q:\s*\n(?:(?!^%DIDIV[0-9]+L:\|^\s*SETZ\s+).)*?^\s*SETZ\s+[^\n]*\n(?:(?!^%DIDIV[0-9]+L:\|^\s*SETZ\s+).)*?^\s*SETZ\s+[^\n]*\n(?:(?!^%DIDIV[0-9]+L:\|^\s*SETZ\s+).)*?^\s*SETZ\s+[^\n]*\n(?:(?!^%DIDIV[0-9]+L:\|^\s*SETZ\s+).)*?^\s*SETZ\s+[^\n]*\n(?:(?!^%DIDIV[0-9]+L:\|^\s*SETZ\s+).)*?^\s*SETZ\s+[^\n]*\n(?:(?!^%DIDIV[0-9]+L:\|^\s*SETZ\s+).)*?^%DIDIV[0-9]+L: \| (?ims)^r:\s*\n(?:(?!^%DIDIV[0-9]+L:\|^\s*SETZ\s+).)*?^\s*SETZ\s+[^\n]*\n(?:(?!^%DIDIV[0-9]+L:\|^\s*SETZ\s+).)*?^\s*SETZ\s+[^\n]*\n(?:(?!^%DIDIV[0-9]+L:\|^\s*SETZ\s+).)*?^\s*SETZ\s+[^\n]*\n(?:(?!^%DIDIV[0-9]+L:\|^\s*SETZ\s+).)*?^%DIDIV[0-9]+L: |
| `tests/codegen/kcc-ported/dimode-low-mask-direct.c` | 4 | forbidden_regex_matches=(?i)SETZ\s+[4-7],\|MOVEI\s+[4-7],(1\|377\|7777\|1777) \| missing_required_regex=(?i)AND.*\[1\] \| (?i)AND.*\[377\] \| (?i)AND.*\[7777\] \| (?i)AND.*\[1777\] |
| `tests/codegen/kcc-ported/dimode-mod-no-quotient.c` | 8 | structured_check_failures=sr: stack operation before register divider \| ur: stack operation before register divider \| sr: discarded quotient state updated \| sr: discarded quotient state updated \| ur: discarded quotient state updated \| ur: discarded quotient state updated |
| `tests/codegen/kcc-ported/dimode-mul-ac-operands.c` | 8 | missing_required_regex=(?i)IMUL |
| `tests/codegen/kcc-ported/dimode-mul-no-snapshots.c` | 2 | structured_check_failures=more than ten MOVE instructions: 14 |
| `tests/codegen/kcc-ported/dimode-negative-power2.c` | 4 | structured_check_failures=general divider or stack pair operation survived |
| `tests/codegen/kcc-ported/dimode-negative-power2.c` | 4 | structured_check_failures=general divider or stack pair operation survived \| missing ASHC shift -1 \| missing ASHC shift -42 \| missing ASHC shift -43 \| missing ASHC shift -44 \| missing ASHC shift -106 |
| `tests/codegen/kcc-ported/dimode-signed-div-power2.c` | 4 | forbidden_regex_matches=DIDIV \| missing_required_regex=(?im)^\s*ashc\s+[^,]+,-1$ \| (?im)^\s*ashc\s+[^,]+,-3$ \| (?im)^\s*ashc\s+[^,]+,-42$ \| (?ims)\A(?:(?!^\s*tlze\s+[^\n]*,400000$).)*^\s*tlze\s+[^\n]*,400000$[^\n]*\n(?:(?!^\s*tlze\s+[^\n]*,400000$).)*^\s*tlze\s+[^\n]*,400000$[^\n]*\n(?:(?!^\s*tlze\s+[^\n]*,400000$).)*^\s*tlze\s+[^\n]*,400000$[^\n]*\n |
| `tests/codegen/kcc-ported/dimode-signed-mod-power2.c` | 4 | forbidden_regex_matches=DIDIV \| missing_required_regex=(?ims)\A(?:(?!^\s*and\s+[^\n]*\[(1\|7\|37777777777)\]$).)*^\s*and\s+[^\n]*\[(1\|7\|37777777777)\]$[^\n]*\n(?:(?!^\s*and\s+[^\n]*\[(1\|7\|37777777777)\]$).)*^\s*and\s+[^\n]*\[(1\|7\|37777777777)\]$[^\n]*\n(?:(?!^\s*and\s+[^\n]*\[(1\|7\|37777777777)\]$).)*^\s*and\s+[^\n]*\[(1\|7\|37777777777)\]$[^\n]*\n \| (?ims)\A(?:(?!^\s*seto\s+).)*^\s*seto\s+[^\n]*\n(?:(?!^\s*seto\s+).)*^\s*seto\s+[^\n]*\n(?:(?!^\s*seto\s+).)*^\s*seto\s+[^\n]*\n |
| `tests/codegen/kcc-ported/dimode-signed-wide-power2.c` | 4 | structured_check_failures=general divider or stack pair operation survived |
| `tests/codegen/kcc-ported/dimode-signed-wide-power2.c` | 4 | structured_check_failures=general divider or stack pair operation survived \| missing ASHC shift -43 \| missing ASHC shift -44 \| missing ASHC shift -106 \| missing AND constant 1 \| missing AND constant 377777777777 |
| `tests/codegen/kcc-ported/dimode-sub-zero-fold.c` | 4 | forbidden_regex_matches=%DISUB |
| `tests/codegen/kcc-ported/dimode-unsigned-wide-power2.c` | 4 | structured_check_failures=general divider or stack pair operation survived |
| `tests/codegen/kcc-ported/dimode-unsigned-wide-power2.c` | 4 | structured_check_failures=general divider or stack pair operation survived \| missing LSHC shift -43 \| missing LSHC shift -44 \| missing LSHC shift -106 \| missing AND constant 1 \| missing AND constant 377777777777 |
| `tests/codegen/kcc-ported/dimode-wide-fold.c` | 4 | forbidden_regex_matches=(?im)^\s*(LSHC\|ASHC)\s+ \| missing_required_regex=(?ims)^l34:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*MOVSI\s+2,0?200000 \| (?ims)^l70:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*MOVSI\s+1,0?400000 \| (?ims)^r35:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*MOVEI\s+1,1 \| (?ims)^r35:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*SETZ\s+2, \| (?ims)^ar35:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*MOVE\s+1,\[0?777777777777\] \| (?ims)^ar70:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*MOVE\s+2,\[0?377777777777\] \| (?ims)^ceq:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*MOVEI\s+1,1 \| (?ims)^clt:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*MOVEI\s+1,1 |
| `tests/codegen/kcc-ported/dimode-wide-identity.c` | 4 | missing_required_regex=(?im)^\s*LSHC\s+[^,]+,-43$ \| (?im)^\s*LSHC\s+[^,]+,-44$ \| (?im)^\s*LSHC\s+[^,]+,-106$ |
| `tests/codegen/kcc-ported/dimode-wide-identity.c` | 4 | missing_required_regex=(?im)^\s*LSHC\s+[^,]+,-44$ |
| `tests/codegen/kcc-ported/dimode-wide-literal.c` | 4 | missing_required_regex=(?ims)\A(?:(?!^\s*movsi\s+1,0?400000).)*^\s*movsi\s+1,0?400000[^\n]*\n(?:(?!^\s*movsi\s+1,0?400000).)*^\s*movsi\s+1,0?400000[^\n]*\n(?:(?!^\s*movsi\s+1,0?400000).)*^\s*movsi\s+1,0?400000[^\n]*\n(?:(?!^\s*movsi\s+1,0?400000).)*^\s*movsi\s+1,0?400000[^\n]*\n |
| `tests/codegen/kcc-ported/dimode-zero-compare.c` | 4 | forbidden_regex_matches=(?im)^\s*cam(e\|n)\s+ \| missing_required_regex=(?ims)\A(?:(?!^\s*skipn\s+).)*^\s*skipn\s+[^\n]*\n(?:(?!^\s*skipn\s+).)*^\s*skipn\s+[^\n]*\n(?:(?!^\s*skipn\s+).)*^\s*skipn\s+[^\n]*\n(?:(?!^\s*skipn\s+).)*^\s*skipn\s+[^\n]*\n(?:(?!^\s*skipn\s+).)*^\s*skipn\s+[^\n]*\n(?:(?!^\s*skipn\s+).)*^\s*skipn\s+[^\n]*\n \| (?ims)\A(?:(?!^\s*skipe\s+).)*^\s*skipe\s+[^\n]*\n(?:(?!^\s*skipe\s+).)*^\s*skipe\s+[^\n]*\n(?:(?!^\s*skipe\s+).)*^\s*skipe\s+[^\n]*\n(?:(?!^\s*skipe\s+).)*^\s*skipe\s+[^\n]*\n(?:(?!^\s*skipe\s+).)*^\s*skipe\s+[^\n]*\n(?:(?!^\s*skipe\s+).)*^\s*skipe\s+[^\n]*\n |
| `tests/codegen/kcc-ported/direct-assignment-store.c` | 4 | forbidden_regex_matches=(?ims)^put:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:move\s+[2-7],1) \| missing_required_regex=(?ims)^put:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:movem\s+1,g) |
| `tests/codegen/kcc-ported/direct-deref-tail.c` | 1 | missing_required_regex=(?ims)^direct:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*jrst\s+foo\s*$ |
| `tests/codegen/kcc-ported/double-store-forward.c` | 5 | structured_check_failures=forwarded: pair store-reload forwarding absent \| volatile_reload: missing movem\s+[1-7],vd \| volatile_reload: missing movem\s+[1-7],vd\+1 |
| `tests/codegen/kcc-ported/double-store-forward.c` | 1 | structured_check_failures=forwarded: pair store-reload forwarding absent \| volatile_reload: missing movem\s+[1-7],vd \| volatile_reload: missing movem\s+[1-7],vd\+1 \| volatile_reload: missing move\s+[1-7],1\([1-7]\) |
| `tests/codegen/kcc-ported/duplicate-andi-fold.c` | 1 | missing_required_regex=(?ims)\A(?:(?!^\s*andi\s+[0-7]+,0?777\s*$).)*^\s*andi\s+[0-7]+,0?777\s*$\n(?:(?!^\s*andi\s+[0-7]+,0?777\s*$).)*^\s*andi\s+[0-7]+,0?777\s*$\n(?:(?!^\s*andi\s+[0-7]+,0?777\s*$).)*\Z |
| `tests/codegen/kcc-ported/gnu-packed-bitptr-static-point-1.c` | 2 | missing_required_regex=(?i)POINT\s+1,g,5 |
| `tests/codegen/kcc-ported/gnu-packed-bitptr-static-point-2.c` | 2 | missing_required_regex=(?i)POINT\s+1,g,5 |
| `tests/codegen/kcc-ported/gnu-packed-copy-stream-codegen.c` | 1 | forbidden_regex_matches=%ADJBPH |
| `tests/codegen/kcc-ported/gnu-packed-internal-stream-shape-1.c` | 8 | structured_check_failures=streaming ILDB sequence too short (6) |
| `tests/codegen/kcc-ported/halfword-memory-fold.c` | 1 | missing_required_regex=(?ims)^low:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hrrz\s+[0-7]+,0\(1\) \| (?ims)^high:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hlrz\s+[0-7]+,0\(1\) \| (?ims)^shift18:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hlrz\s+[0-7]+,0\(1\) |
| `tests/codegen/kcc-ported/halfword-store-fold.c` | 1 | forbidden_regex_matches=(?ims)^setlmem:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*lsh\s+ \| (?ims)^setlraw:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*lsh\s+ \| missing_required_regex=(?ims)^setr:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hrrm\s+[0-7]+,0\(1\) \| (?ims)^setl:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hrlm\s+[0-7]+,0\(1\) \| (?ims)^setrmem:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hrrz\s+[0-7]+,0\(2\) \| (?ims)^setrmem:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hrrm\s+[0-7]+,0\(1\) \| (?ims)^setlmem:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hlrz\s+[0-7]+,0\(2\) \| (?ims)^setlmem:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hrlm\s+[0-7]+,0\(1\) \| (?ims)^setlraw:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hrlm\s+[0-7]+,0\(1\) |
| `tests/codegen/kcc-ported/hllz-late-fold.c` | 1 | missing_required_regex=(?ims)^highmask:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\s*hllz\s+[0-7]+,0\([0-7]+\) |
| `tests/codegen/kcc-ported/hrlz-late-fold.c` | 1 | missing_required_regex=(?i)hrlz |
| `tests/codegen/kcc-ported/identical-pure-fold.c` | 4 | structured_check_failures=add_self missing ^\s*lsh\s+1,0?1 \| add_self retained ^\s*(?:move\|add)\s+ \| sub_self missing ^\s*setz\s+1, \| sub_self retained ^\s*(?:move\|sub\|xor)\s+ \| xor_self missing ^\s*setz\s+1, \| xor_self retained ^\s*(?:move\|sub\|xor)\s+ \| and_self retained ^\s*(?:move\|and\|ior)\s+ \| or_self retained ^\s*(?:move\|and\|ior)\s+ |
| `tests/codegen/kcc-ported/indexed-store-forward.c` | 1 | missing_required_regex=(?im)jrst\s+sink\s*$ |
| `tests/codegen/kcc-ported/indirect-call-byteptr.c` | 8 | missing_required_regex=(?ims)^callit:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*move\s+16,1(\s\|$)) \| (?ims)^callit:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*pushj\s+17,0\(16\)(\s\|$)) |
| `tests/codegen/kcc-ported/kcc-absolute-pointer-store-20261005.c` | 1 | forbidden_regex_matches=(?im)^\s*movem\s+[0-7]+,0\([0-7]+\)$ \| missing_required_regex=(?im)^\s*movem\s+[0-7]+,056$ |
| `tests/codegen/kcc-ported/late-skip-jump.c` | 1 | missing_required_regex=(?im)^\s*jumpe\s+[0-9]+, |
| `tests/codegen/kcc-ported/left-half-constant-fold.c` | 1 | forbidden_regex_matches=(?im)setz\s+[0-7]+,\s*$ |
| `tests/codegen/kcc-ported/local-idempotent-cleanup-qimem.c` | 4 | structured_check_failures=duplicate signed-extension triple |
| `tests/codegen/kcc-ported/loop-induction-address.c` | 6 | structured_check_failures=simple: missing preserved induction pointer increment \| simple: rebuilt array base \| with_continue: missing preserved induction pointer increment \| with_continue: rebuilt array base |
| `tests/codegen/kcc-ported/memory-result-fold.c` | 1 | structured_check_failures=missing addb \| missing andb \| missing iorb \| missing xorb \| andb constant fold missing \| iorb constant fold missing \| xorb constant fold missing \| AC10 ADDB missing |
| `tests/codegen/kcc-ported/preserved-blt.c` | 2 | structured_check_failures=keep4: missing BLT\s*0,13 \| keep4: missing MOVEI\s*0,10 \| keep4_auto: missing adjsp\s*17,5 \| keep4_auto: missing HRLI\s*0,10 |
| `tests/codegen/kcc-ported/redundant-shift-mask.c` | 1 | missing_required_regex=(?ims)^needed:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?andi\s+ |
| `tests/codegen/kcc-ported/register-overwrite-fold.c` | 1 | structured_check_failures=reverse_move: reversed register copies \| tail call to sink missing |
| `tests/codegen/kcc-ported/return-fallthrough.c` | 1 | forbidden_regex_matches=(?im)^\s*jrst\s+(%L[0-9]+)\s*\n\1: |
| `tests/codegen/kcc-ported/return-register-chain.c` | 1 | missing_required_regex=(?ims)^shift1:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:lsh\s+1,1) \| (?ims)^shift_add_other:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:lsh\s+1,1) \| (?ims)^shift_xor:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:lsh\s+1,-3) \| (?ims)^ash_add:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:ash\s+1,-2) |
| `tests/codegen/kcc-ported/rotate-idiom.c` | 1 | missing_required_regex=(?ims)^rotv:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:\|^\s*rot\s+).)*^\s*rot\s+[^\n]*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:\|^\s*rot\s+).)*(?=^[A-Za-z_][A-Za-z0-9_]*:\|\Z) \| (?ims)^rot5:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*rot\s+[0-7]+,5) \| (?ims)^rotrv:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:\|^\s*rot\s+).)*^\s*rot\s+[^\n]*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:\|^\s*rot\s+).)*(?=^[A-Za-z_][A-Za-z0-9_]*:\|\Z) \| (?ims)^rotr5:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:^\s*rot\s+[0-7]+,0?37) |
| `tests/codegen/kcc-ported/shared-fixed-epilogue-codegen.c` | 8 | structured_check_failures=fixed-frame function requires exactly one epilogue \| early returns lack shared-epilogue branch |
| `tests/codegen/kcc-ported/sidiv-shared-edge-codegen.c` | 1 | structured_check_failures=PDP-6: fewer than six shared signed-IDIV helpers |
| `tests/codegen/kcc-ported/signed-power2-div.c` | 1 | forbidden_regex_matches=(?ims)^div1:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:\bIDIV\b\|%SIDN\|%UIDN) \| (?ims)^mod1:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:\bIDIV\b\|%SIDN\|%UIDN) \| (?ims)^div2:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:\bIDIV\b\|%SIDN\|%UIDN) \| (?ims)^div8:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:\bIDIV\b\|%SIDN\|%UIDN) \| (?ims)^mod8:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:\bIDIV\b\|%SIDN\|%UIDN) \| missing_required_regex=(?ims)^div2:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:ash\s+[0-7]+,-1) \| (?ims)^div8:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:ash\s+[0-7]+,-3) \| (?ims)^mod8:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:sub\s+[0-7]+,0?16) |
| `tests/codegen/kcc-ported/signed-zero-compare.c` | 1 | forbidden_regex_matches=(?im)^\s*(setz\|cam[e-ngl]*)\s+ \| missing_required_regex=(?im)^\s*skipn\s+[0-7]+,[0-7]+\s*$ \| (?im)^\s*skipl\s+[0-7]+,[0-7]+\s*$ \| (?im)^\s*skiple\s+[0-7]+,[0-7]+\s*$ \| (?im)^\s*skipg\s+[0-7]+,[0-7]+\s*$ \| (?im)^\s*skipge\s+[0-7]+,[0-7]+\s*$ |
| `tests/codegen/kcc-ported/store-forward-gap.c` | 6 | missing_required_regex=(?ims)^safe_gap:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:movem\s+[0-7]+,0\(1\)) \| (?ims)^memory_barrier:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:move\s+1,0\(1\)) |
| `tests/codegen/kcc-ported/straight-const-prop.c` | 5 | forbidden_regex_matches=(?ims)^chain:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:cai\|cam\|jrst\s+%L) \| (?ims)^reassignment:\s*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?(?:cai\|cam) |
| `tests/codegen/kcc-ported/tail-memory-arg.c` | 1 | missing_required_regex=(?i)move\s+1,rootvp \| (?i)jrst\s+target |
| `tests/codegen/kcc-ported/terminal-commutative-ac1-codegen.c` | 4 | structured_check_failures=add_ab: missing direct AC1 add \| add_ab: retained commutative temporary \| add_ba: missing direct AC1 add \| add_ba: retained commutative temporary \| and_ba: missing direct AC1 and \| and_ba: retained commutative temporary \| or_ba: missing direct AC1 ior \| or_ba: retained commutative temporary \| xor_ba: missing direct AC1 xor \| xor_ba: retained commutative temporary \| mul_ab: missing direct AC1 imul \| mul_ab: retained commutative temporary \| mul_ba: missing direct AC1 imul \| mul_ba: retained commutative temporary \| sub_ba: missing direct AC1 operation ^\s*add\s+1,2(?:\s\|$) \| usub_ba: missing direct AC1 operation ^\s*add\s+1,2(?:\s\|$) |
| `tests/codegen/kcc-ported/terminal-commutative-ac1-codegen.c` | 4 | structured_check_failures=add_ab: missing direct AC1 add \| add_ab: retained commutative temporary \| add_ba: missing direct AC1 add \| add_ba: retained commutative temporary \| and_ba: missing direct AC1 and \| and_ba: retained commutative temporary \| or_ba: missing direct AC1 ior \| or_ba: retained commutative temporary \| xor_ba: missing direct AC1 xor \| xor_ba: retained commutative temporary \| mul_ab: missing direct AC1 imul \| mul_ab: retained commutative temporary \| mul_ba: missing direct AC1 imul \| mul_ba: retained commutative temporary \| sub_ba: missing direct AC1 operation ^\s*movn\s+1,1(?:\s\|$) \| sub_ba: missing direct AC1 operation ^\s*add\s+1,2(?:\s\|$) \| usub_ba: missing direct AC1 operation ^\s*movn\s+1,1(?:\s\|$) \| usub_ba: missing direct AC1 operation ^\s*add\s+1,2(?:\s\|$) |
| `tests/codegen/kcc-ported/terminal-return-fold.c` | 1 | missing_required_regex=(?im)^\s*hlrz\s+1,0\(1\) \| (?im)^\s*movni\s+1,2 \| (?im)^\s*setz\s+1, |
| `tests/codegen/kcc-ported/unsigned-constant-compare.c` | 1 | missing_required_regex=(?ims)\A(?:(?!^\s*tlc\s+[0-7]+,0?400000\s*$).)*^\s*tlc\s+[0-7]+,0?400000\s*$[^\n]*\n(?:(?!^\s*tlc\s+[0-7]+,0?400000\s*$).)*^\s*tlc\s+[0-7]+,0?400000\s*$[^\n]*\n(?:(?!^\s*tlc\s+[0-7]+,0?400000\s*$).)*\Z |

### Test oracle / unsigned character contract

#### GCC

| Test | Cells | Observed diagnostic |
|---|---:|---|
| `tests/semantic/base/base_struct_return_1w_2w.c` | 44 | FAIL: __test_exit: got 000000000001 expected 000000000000 \| FAIL: fail_id: got 000000000003 expected 000000000000 |
| `tests/semantic/runtime/runtime-array-subword-ref.c` | 36 | FAIL: __test_exit: got 000000000100 expected 000000000000 \| FAIL: semantic_fail_id: got 000000000100 expected 000000000000 |
| `tests/semantic/runtime/runtime-global-init-subword.c` | 36 | FAIL: __test_exit: got 000000000100 expected 000000000000 \| FAIL: semantic_fail_id: got 000000000100 expected 000000000000 |
| `tests/semantic/runtime/runtime-insn-byteops.c` | 36 | FAIL: __test_exit: got 000000000101 expected 000000000000 \| FAIL: semantic_fail_id: got 000000000101 expected 000000000000 |
| `tests/semantic/runtime/runtime-reduce-c6-then-uc6.c` | 36 | FAIL: __test_exit: got 000000000100 expected 000000000000 \| FAIL: semantic_fail_id: got 000000000100 expected 000000000000 |
| `tests/semantic/runtime/runtime-stack-byte-halfword-stores.c` | 36 | FAIL: __test_exit: got 000000000100 expected 000000000000 \| FAIL: semantic_fail_id: got 000000000100 expected 000000000000 |
| `tests/semantic/runtime/runtime-stackvar-scalar-deref.c` | 36 | FAIL: __test_exit: got 000000000100 expected 000000000000 \| FAIL: semantic_fail_id: got 000000000100 expected 000000000000 |
| `tests/semantic/runtime/runtime-struct-copy-packed.c` | 36 | FAIL: __test_exit: got 000000000101 expected 000000000000 \| FAIL: semantic_fail_id: got 000000000101 expected 000000000000 |

### KCC source-level ownership notes (not fixes)

- 20010327-1.c and 20011114-1.c: symbolic external-address minus 0x10000000 and 1 rejected in a static integer initializer (44 cells). Investigate integer-coordinate/relocation rules; do not assume an 18-bit relocation can encode the large addend.
- 920625-2.c and builtin-noret-1.c: declarations conflict with later implicit-int or static void definitions (30 cells). Imported legacy/GNU scope versus strict-language rejection must be established before changing KCC.
- ashldi-1.c and ashrdi-1.c: wide literal overflow (4 PDP-6 cells); inspect the 71/72-bit mode, suffix and sign-extension tables against the actual target representation.
- Missing math.h and unresolved printf, vprintf, stdout, stderr are freestanding/hosted interface gaps, not automatically compiler or linker bugs. Require genuine target semantics, not passing stubs.
- bf64-1.c and 991118-1.c use 52/53-bit signed bitfields and 64-bit sign-extension patterns. bf-sign-2.c expects an unsigned 32-bit field to remain unsigned on promotion. Review these expectations against native 36-bit int and the wide representation before changing code.
- 991014-1.c uses 8 * sizeof(Size_t) to calculate a large object size and compares a null-derived member address against a byte count. Review 9-bit CHAR_BIT, layout and relocation semantics; no ownership proven.
- 980526-2.c is a device-number conversion and register-pressure fixture; eeprof-1.c tests function-entry/exit instrumentation. The guest exits unsuccessfully in 22 profiles each. Isolate the first failed condition; do not infer a shared compiler cause.
- 960521-1.c has a PDP-6 optimized timeout and another low-core-break outcome. Repeat isolated to distinguish a real infinite loop or control-flow defect from host load.
- Optimization-policy groups need semantic and code-size verification before considering changed instruction sequences equivalent or superior; do not weaken the original policy merely to make the test pass.

### GCC source-level ownership notes (not fixes)

- Signedness/oracle mismatch: runtime-stackvar-scalar-deref.c, gcc-base-o0 / PDP-6, assertion 0100 expects -31 from char6 but semantic_sink is octal 041 (+33). GCC built-in char6 is unsigned SIXBIT by documented contract (pdp10-doc/TOOLCHAIN/GCC-PDP10-SHORT16-BYTEPTR-20261124-V18.MD); the emitted LDB without sign extension is therefore consistent with that contract. Preserve the observed failure, but check the signed expectation using explicit int6 before attributing a compiler bug. Related failing fixtures include runtime-stack-byte-halfword-stores, runtime-global-init-subword, runtime-array-subword-ref, runtime-reduce-c6-then-uc6, runtime-struct-copy-packed and runtime-insn-byteops; inspect their actual types and first failed assertion.
- base_struct_return_1w_2w.c: base O0 PDP-6 assertion 3 returns mixed-member sum octal 0717 (463) instead of -49; one- and two-word integer structure sums pass. DAIMOS-C-LANGUAGE.MD documents plain char as unsigned 9-bit; the source uses plain char and expects signed behavior only on GCC. The observed value is consistent with the unsigned contract, so classify as an oracle mismatch, not a proven aggregate-return defect.
- base_switch_byteptr_live.c: base O0 PDP-6 assertion 1 returns octal 0155 (109) instead of 29. Inspect array-of-struct member addressing and the live incremented byte pointer difference in the switch, independently of signed extraction.
- 20021127-1.c and 20021127-2.c: inspect nested array/member address, halfword extraction and adjacent byte field selection. Both fail across all 44 selected GCC profiles; the exit-only oracle does not identify which assertion failed.
- va-arg-15.c, va-arg-16.c, va-arg-17.c, va-arg-19.c, va-arg-3.c and va-arg-7.c: legacy varargs argument traversal / ABI family. Separate register and stack argument placement, double width/alignment and the freestanding varargs.h contract.
- bool-semantics.c: exit 3 identifies the static initializer checks for sb5 and bs.a/bs.b; inspect normalization of nonzero constants to _Bool before static storage.
- pdp10-packed-unaligned-complex-v1.c: assertion 2 checks the real component of a packed unaligned complex field; inspect load and layout, not merely arithmetic.
- pdp10-original-wide-karatsuba-v1.c: assertions 1 and 2 distinguish the two endian paths. Investigate wide arithmetic and representation independently.
- runtime-reduce-dimode-divmod-arbitrary and runtime-reduce-dimode-bitwise-basic have specific failed lane assertions; separate helper arithmetic from ABI transfer.
- Imported generic tests may assume 8-bit bytes, 32-bit int, 64-bit long long, hosted APIs or GNU language extensions. Verify each failing condition against the PDP-10 data model before attributing a defect.

## 5. Historical cells outside current matrix

- matrix-inactive / no_test: 16.
- matrix-inactive / obsolete: 6.
- matrix-inactive / unsupported: 1192.
- source-not-registered / n/a: 110.

These are not new passes. Unsupported cells require review against target scope if that scope changes; no_test and unregistered cells require ownership review.
Explicit preservation requirement: all KCC unsupported cells remain registered as unsupported in COMPILER_MATRIX.tsv; no removal, activation, oracle weakening or PASS conversion. The historical inactive manifest retains every known failing KCC unsupported key. There are 1176 such historical keys.
The current matrix contains 2008 unsupported KCC cells in total (including the 1176 historical failing keys); the matrix SHA256 is unchanged.
Special GCC return-PC fixture: independent tools/test-gcc-return-pc-local-v60o.py ran 16/16 native CPU/O-level checks successfully. It supplies the separately assembled caller omitted by ordinary matrix execution. It does not certify all 44 former matrix cells.
Local log: return-pc-special-v1.log.

## 6. Reproduction and follow-up

Tracked exact-cell replay list: manifests/PDP10-FAILURE-AUDIT-REMAINING-20261130-v1.tsv. Tracked excluded keys: manifests/PDP10-FAILURE-AUDIT-INACTIVE-20261130-v1.tsv (n/a means no current matrix registration or kind).
The remaining manifest includes every current failure and every incomplete selected key. Filter status to replay observed failures only if needed. Split by compiler and use the exact same prefixes; select a new versioned output directory.
GCC uses the installed PDP10_PREFIX. KCC uses the pinned staged prefix: $HOME/tmp/gcc-smallest-first-v60g.0NFRhx4h/prefix-kcc-macro-v61g.
Do not install staged KCC automatically: the source-matched policy audit documented additional policy regressions.
Raw replay logs: gcc-current-v1.log, kcc-current-v1.log, gcc-supplement-v1.log, kcc-supplement-v1.log.
A timeout may be affected by concurrent load; repeat isolated before identifying a compiler or simulator defect.
No specialized-suite full sweep, unregistered test coverage, or new regression-free guarantee is claimed.
