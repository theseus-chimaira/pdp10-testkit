# PDP-10 outstanding compiler matrix errors

Audit v1, 2026-11-30. **REPLAY COMPLETE**.

Scope: historical matrix failures and incomplete cells, not a new full sweep.
No source, oracle, compiler binary or matrix change was made during this audit.
Status is an observation, not a root-cause attribution. Assembler/compiler defects take precedence.

## Repair order and native KCC memory constraint (2026-11-30)

KCC repair order (revised 2026-11-30): timeout, linking, compilation,
optimization/diagnostic policy, then other guest runtime failures.
Current priority (2026-12-01): runtime correctness before remaining
optimization-policy repair and native-size work.
Suspend further size reduction until a clean correctness baseline.
Prioritize actual assembler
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

## Shared ISO C99 conformance replay (2026-12-01, v1)

KCC v66m eb4fd62 private prefix, installed GCC 3.2 20020416
(experimental). 43 selected sources in 25 categories, 30 new sources;
13 reused. Strict C99 mode on both compilers, GCC -ffreestanding and
-pedantic-errors, real compiler headers for mandatory-header probes.
2838/2838 scheduled matrix cells completed, plus 66 separate-unit
linkage profiles. KCC 726 pass, 154 compile_fail, 66 unexpected compile
success (946 total). GCC 1265 pass, 264 compile_fail, 264 unexpected
compile success, 44 compiler_ice, 11 link_fail, 44 run_fail (1892 total).
847 matrix failures; no incomplete cells. The 44 GCC identifier-limit
run_fail cells are actually DAS duplicate-symbol failures after name
truncation, not executed guest failures. Fix assembler/compiler defects
first. KCC 22/22 and GCC 0/44 multi-unit links; GCC emits duplicate
external definitions. Both positive/negative provider link controls
require the specific symbol diagnostic. GCC pragma ICE reduces to
TWICE(DO(unknown_pragma)) with DO(x) _Pragma(#x), TWICE(x) x x.

Other KCC gaps: strict address-of-array in base_vla.c, trigraphs,
UCN identifiers/narrow literals, 63-character internal identifiers,
127 macro parameters/arguments (current 40), conditional nesting
(current limit reached at 49), VLA compound-literal rejection,
non-pointer restrict rejection, empty inline tag diagnostics.
Other GCC gaps: strict VLA diagnostics still cite C89, prototype [*],
ISO inline definitions/constraints, missing stdint.h, integer-limit
preprocessor evaluation, UCN identifiers, Boolean bitfield diagnostics.
Generic negative cells check rejection rather than exact diagnostic;
a negative PASS alone does not establish that the intended constraint
was diagnosed. No compiler or assembler repair in this test-admission
increment; retain every failing cell as an active obligation.

700 additional KCC and 1772 additional GCC cells admitted; KCC matrix
44476 active cells. Versioned contracts and exact results:
manifests/PDP10-C99-DUAL-COMPILER-20261201-v1.tsv,
manifests/PDP10-C99-DUAL-RESULTS-20261201-v1.tsv,
manifests/PDP10-C99-DUAL-LINKAGE-RESULTS-20261201-v1.tsv.
Evidence: $HOME/tmp/c99-dual-compiler-20261201-v1.wPCEM0.
Inventory/ownership clean. No shared install or full matrix sweep.

## ISO C99 inline linkage increment (2026-12-01, v66m)

KCC eb4fd62: all file-scope declarations determine external emission in
explicit C99/GNU99. Inline-only bodies suppressed; late ordinary/extern
declarations promote the definition. Constraints checked after final
linkage, including internal references in parameter bounds. KIRX v10
final-linkage prepass, legacy KIR9 unchanged. Four new matrix sources
(22 semantic + 66 negative), guard 706/706, policy 282/282 with 673
rejected controls, phase identity 92/92. Multi-unit cross 22/22 and
hosted phase variants 24/24, with six additional single-unit executions,
real missing/duplicate-provider link failures, and malformed KIR checks.
Inventory/ownership zero issues. Matrix 43688 -> 43776, unchanged
existing rows and GCC. Native DXRs validate; 15 existing warnings.
Shared install/full sweep/native guest RAM remain open. Optional native
KCC1 direct path cannot defer pending inline bodies; native split path
is implemented. Empty inline tag declaration diagnostic still open.
Evidence: $HOME/tmp/kcc-inline-v66m-20261201-v1.q3jnnw.

## C99 array parameter increment (2026-12-01, v66l)

KCC faf1571: strict array parameter qualifiers/static bounds and prototype
[*]. Normalize signature-only VLA extents, preserve definition
bounds and qualified pointer objects. Fix array type compatibility
for unspecified, fixed and runtime extents. New strict execution and
two negative sources, 66 new cells; guard 552/552, policy 282/282,
673 rejected controls, phase gate 92/92. Additional host acceptance
11/11, constraint/C89 rejection 15/15. Inventory and ownership zero
errors. Matrix 43622 -> 43688; existing rows and GCC unchanged.
Native KPARSE 63479 (+393), KGEN 60788 (+24), KCC/KCPP 35895 and
KOPT 29881 unchanged; no BSS growth, all DXRs validate. Shared
installation, full sweep and native peak RAM remain open. Evidence:
$HOME/tmp/kcc-array-param-v66l-20261201-v1.9ZdrOz.

## C99 _Pragma and shared pragma repair (2026-12-01, v66k)

KCC e4c882f: strict _Pragma syntax and final macro-rescan execution;
correct destringization and deferred expansion, no PP stream changes.
Repaired first-header include-once cache reset, unknown pragma prefix
matching, bounded legacy title parsing, request_library null-output
crash and accidental text token concatenation. Existing STDC floating
control semantics and legacy split pragma transport not expanded.
Two new strict fixtures (22 semantic + 22 negative), final guard
316/316, policy 282/282, 673 negative controls, phase gate 90/90.
Text test including 12 malformed cases passes; direct and operator
include-once produce identical integrated/KCPP/KCC1 assembly. Matrix
43578 -> 43622; no existing matrix rows or GCC registrations changed.
Inventory/ownership zero errors. All five native DXRs validate;
KCC/KCPP +273 words, no BSS growth, other phases unchanged. Stage
73 files identical to tested prefix. Full sweep, shared installation
and native RAM remain outstanding. Evidence:
$HOME/tmp/kcc-pragma-v66k-20261201-v1.CQvCAz.

## C99 digraph and macro repair (2026-12-01, v66j)

KCC 63553a1: all six digraphs in C99 and extension modes; exact spelling
retained in stringization and pasting. Strict C89 mode remains unchanged.
Upstream paste2.c initially failed 22/22 due to existing macro empty
argument counting and recursive re-expansion of pasted active names.
Both compiler defects fixed. Unchanged imported c99-digraph-1.c,
digraphs.c and paste2.c now enabled in all 22 legal KCC profiles.
New strict C99 regression kcc-c99-digraphs-v66j.c 22/22. Selected
preprocessor/header guard 250/250; policy 282/282, 673 negative
controls; phase identity 88/88. Text -E round-trip and dialect checks
and three invalid macro controls pass. Inventory and ownership zero
errors. 88 additional KCC cells (43490 -> 43578); GCC unchanged.
Native images validate, KCC/KCPP +142 words, other phases unchanged.
No BSS growth. Tested 73-file installation staged, not shared installed.
Evidence: $HOME/tmp/kcc-digraph-v66j-20261201-v1.KrUQhn.
Full sweep and separate stale-test purge remain outstanding.

## Portable unsupported scope replay (2026-12-01, v66i)

KCC 3adb42c and testkit b7f41e38: 442 exact cells across 21 sources,
416 pass, 24 link_fail, two run_fail. All 36 prior active controls pass.
Of 406 previously unsupported cells, 378 are admitted unchanged in
189 complete optimization pairs. The two GCC-only conversion stage
wrappers omit their called functions under KCC (#if __GNUC__); retain
all 24 original exclusions. Native KI10/KS10 double results clear the
unused continuation bit 0 (DEC June 1982 processor reference, sections
1.4 and 2.2); the original sign-copy oracle remains active for software
profiles only. Both native optimization pairs stay excluded for that
original source, including its two passing optimized observations.
New kcc-native-df-negation-v66j.c tests exact high36:low35 value bits,
negative nonzero fraction borrow, zero and both legal padding inputs:
4/4 PASS. No compiler modification or assertion change in old sources.

Unsupported KCC cells: 2008 -> 1630; active matrix: 43108 -> 43490
(+378 old cells, +4 new). GCC entries unchanged. Inventory zero errors.
No new compiler defect established; no full v66i matrix sweep claim.
Exact evidence: manifests/PDP10-KCC-PORTABLE-SCOPE-REPLAY-20261201-v66i.tsv
and $HOME/tmp/kcc-portable-scope-v66i-20261201-v1.mkH42O.
The separate original-oracle retirement and stale-test purge remain
uncommitted, not applied in this increment.

## Full KCC sweep and repair increment v66h (2026-12-01)

Full v66g sweep: 42,998 cells, 41,755 pass, 1,056 compile-only,
187 failed, zero incomplete. Compiler e7ee1d7, testkit 6d3cb814.
Raw failures: 70 compilation, 110 runtime, seven timeouts. Zero
linking, policy, diagnostic or negative-test failures.

Exact v66h replay of all 187 failure keys: 55 pass, 132 residual.
The 26 Boolean width rejections (bool-semantics and c99-bool-1)
were a regression introduced in v60m; KCC de1ab70 restores historical
extension-mode widths up to the declared Boolean storage width,
without relaxing strict C99 or other type width constraints.
The original 22 stuct.c cells use their supplied STACK_SIZE knob
(131072), preserving both 16,387-word global objects and member
stores; the default 10,000,003-word objects cannot fit flat memory.
Seven 961017-2.c wall timeouts pass with the original budget when
run serially; all 22 pass with eight workers after a test-specific
60-second wall budget. Guest step limit and original oracle unchanged.

The 22 original 20010915-1.c cells still correctly reject an undeclared
bare abort expression. Its declaration-correct port includes stdlib.h
and string.h and retains the original expression and control flow;
22/22 pass. The five prior target-model ports pass 110/110 again.
All 132 original residual cells reproduced with identical keys and
statuses (22 compile_fail, 110 run_fail); not counted as raw passes
or reclassified as unsupported. No further proven compiler defect in
this cohort. Four KCC-only sources add 88 cells, for 43,086 scheduled.
All earlier matrix rows, original imported sources and GCC cells retained.

Candidate checks: Boolean cohort 48/48; adaptation and boundary
checks 132/132; wrap 22/22; historical runtime/entry instrumentation
132/132; policy 282/282 and 673 adversarial rejections. Native phase
identity gate 84/84 after staging standalone fixtures under short
names (first attempt exceeded the native filename limit). All five
DXRs validate. Image+BSS: 35447/63086/60764/29881; parser +1 word,
other four DXRs byte-identical. Inventory zero errors. No new full
v66h sweep or native peak RAM/guest execution claim.

Exact manifest: manifests/PDP10-KCC-FULL-SWEEP-TRIAGE-20261201-v66h.tsv.
Evidence: $HOME/tmp/kcc-full-sweep-v66g-20261201-v1.YwMvYc and
$HOME/tmp/kcc-bool-width-v66h-20261201-v1.4XQnJO.

## Repair increment v66g (2026-12-01)

Requested optimization-policy replay complete: all 392 selected cells pass.
All 148 previous failures are resolved: five optimized cells by compiler
changes (constant-return folds and first-call argument lifetimes), ten
cells by correcting two stale lowering contracts (five opt, five noopt),
and 133 noopt cells by explicit mode-specific contracts. All 244 previous
passes remain passes. Only five optimized assemblies changed; all
unoptimized assemblies are byte-identical to v66f. The 58 scoped original
optimized assertions and C bodies remain unchanged. No unsupported cell
reclassification. ISA restrictions remain active. New noopt checks are
structural guards, not comprehensive execution proofs.
Compiler e7ee1d7. Focused semantics 46/46, actual PCODE skip/alias/return
tests 128/128, four-phase execution 16/16, phase identity PASS.
Native image+BSS KCC/KCPP 35447, KPARSE 63085, KGEN 60764, KOPT 29881.
All native DXRs validate; peak guest RAM and native execution unverified.
Remaining historical ledger: KCC 110 (original target-model runtime
cases with separately verified ports; no remaining profiling or policy
failures in this audit), GCC 2236. Not a new full-matrix result.
Manifest: manifests/PDP10-POLICY-REPLAY-20261201-v66g.tsv.
Evidence: $HOME/tmp/kcc-policy-v66g.IaP1JOUM.

## Repair increment v66f (2026-12-01)

Requested priority: profiling, then optimization policy; no additional
broad semantic replay or native size campaign in this increment.
KCC 839e49f implements optional GNU entry/exit instrumentation,
declaration-level exclusion, and KIR9 transport. The original eeprof
test requests the required option for both compilers. All 22 KCC and
44 GCC historical profiling cells pass, without changing the source
or assertions. GCC needs only the invocation correction.
New ABI regression: 22/22; split pipeline: 24/24, including destructive
AC0-AC7 callbacks and exact tagged caller address. All 82 phase identities
pass; all 392 policy assemblies and statuses remain unchanged.
Native image+BSS KCC/KCPP 35448, KPARSE 62949, KGEN 60765, KOPT 29882.
Native DXRs validate; peak guest RAM and native execution not verified.
Remaining historical ledger: KCC 258 (110 target-model runtime cases
with separately verified ports, 148 policy), GCC 2236. These are not
a fresh full-matrix result. No unsupported cell changes.
Manifest: manifests/PDP10-PROFILING-REPLAY-20261201-v66f.tsv.
Evidence: $HOME/tmp/kcc-instrument-v66f.j44UOYkJ.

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

## KCC live byte-pointer and dead stack update correctness v66e (2026-12-01)

KCC c7191b2 (parent f470d41). Both new v66d runtime failure
sources repaired without changing their tests or oracles. Exact
40-cell replay: 40 pass, 19 recovered failures, 21 unchanged
passing assemblies. All seven optimization partitions of each
original source PASS on PDP-6.

GNU void-pointer arithmetic (10 optimized failures): constant
negative byte-pointer adjustment temporarily saves and restores
its pointer using code0, which consumes the operand VREG. Returning
the released VREG allows later operand generation to overwrite
its register. Use physical-register PUSH/POP via code00, keeping
the VREG allocated throughout. New kcc-byteptr-negative-live-v66e.c
covers 252 pointer type/offset/position combinations per execution,
including equality, dereference and subtraction checks. 22/22
candidate profiles pass; baseline 12 pass/10 run_fail.

Struct-member arithmetic (9 optimized failures): killstack
temporarily converts an arithmetic BOTH operation into MOVE for
CSE, allowing foldrcse to eliminate a live arithmetic instruction
or its inputs. Strip only POF_BOTH and preserve the original read
and accumulator result. Mark the stack word read in the backward
scan. Actual producer/KOPT fixture exercises ADD/SUB/AND/IOR/XOR/
IMUL plus live-store controls, both modes, four CPUs. Baseline
reproduces 24 wrong-result executions; all 64 candidate executions
pass. Original source checks retained. No KIR/KPCODE layout change.

24 actual four-phase pointer executions and 82 standard phase
identities PASS. All 392 policy guard assemblies identical
(244 pass/148 policy_fail). All native DXRs link and validate.
Native image+BSS 35307/62857/60675/29881; KGEN -31, others and
BSS unchanged. Native guest self-host and peak RAM unverified.

Full selected replay of the same 484 regression/base/runtime paths:
7842 cells, 6786 pass, 1056 compile_only, zero failures. Exact v66c
comparison: all 6767 earlier passes and 1056 compile-only outcomes
retained, all 19 run_fail -> pass. 61 assemblies changed (optimized
only, includes the prior v66d pair repair); no unexpected status
transitions or missing keys. Diff manifest:
manifests/PDP10-KCC-POINTER-RUNTIME-DIFF-20261201-v66e.tsv.
Full current KCC semantic matrix: 22090 scheduled cells, not replayed.

Historical raw ledger 280 unchanged (132 runtime/148 policy),
19 additional v66d failures now resolved. 110 historical runtime
obligations have verified target ports; 22 profiling cells remain
feature-dependent. No original unsupported cell reclassified.
No full semantic matrix replay. Runtime-first work continues;
policy and size-reduction campaigns remain deferred.
Evidence: $HOME/tmp/kcc-pointer-runtime-v66e.XN36gUXn/.
Exact manifest: manifests/PDP10-KCC-POINTER-RUNTIME-REPLAY-20261201-v66e.tsv.

## KCC broader runtime sweep and native pair EA correctness v66d (2026-11-30)

Runtime correctness remains first priority. Fresh v66c selected
regression/base/runtime corpus: 7842 cells, 6767 executed pass,
1056 compile_only, 19 run_fail, no other failure status. 484
selected source paths; full semantic matrix 22068 cells not run.
New exact failing keys outside the frozen cohort: 9 optimized
byteptr_struct_ptr_member_more.c (first fail_id=1; PDP-6 got=022
octal instead of 141 decimal), 10 optimized
kcc-gnu-align-void-pointer-v35e.c (PDP-6 exit 4). Both reproduced
on v66d, 40-cell replay 21 pass/19 fail. Seven optimization
partitions per source: struct-member fails exactly when object
peepholes enabled; void pointer fails exactly when gen enabled.
Root cause not yet repaired; do not infer a shared defect.

Independent actual KOPT stream tests expose forward indexed
load, reverse indexed load and indexed store pair miscompilations
when arbitrary EA aliases AC memory. Six KI10/KS10 optimized
wrong-result controls on v66c, unoptimized pass. KCC f470d41
guards native pair fusion: direct object symbols and valid
SP-relative slots by producer ABI, bounded nonwrapping numeric
ordinary-memory pairs, preserve native register pairs. Unknown
index retains scalar order. PDP-6/KA10 forward simulated pairs
unchanged. No wire layout change. 64 focused executions on
each revision (baseline expects six wrong results), three
historical matcher fixtures on each revision PASS; DAIMOS-testkit
c0cc002. Candidate 402 affected native optimized cells: 395 pass,
6 compile_only, one preexisting run_fail; exact statuses identical
to baseline, 396 identical assemblies, six changed passing cells.
392 policy assemblies identical (244 pass/148 fail); 82 phase
identities PASS. Native image+BSS 35307/62857/60706/29881, KOPT
+32 words, other phases/BSS unchanged. All native images link/DXR
validate; guest native compiler execution and peak RAM unverified.

Frozen raw historical ledger 280 unchanged (132 runtime/148 policy);
new 19 runtime cells tracked separately (299 distinct raw failures
across these audited subsets, not a full matrix count). 110 prior
runtime target ports verified, 22 missing instrumentation feature
cells remain. New six low-level defect executions repaired, not
subtracted from frozen cohort. Unsupported 2008 unchanged.
Evidence: $HOME/tmp/kcc-runtime-sweep-v66d.WpYUAr92/.
Manifests: PDP10-KCC-RUNTIME-SWEEP-20261130-v66d.tsv and
PDP10-KCC-PAIR-EA-DIFF-20261130-v66d.tsv.
Branch kcc-repair-20261130-v65s; isolated prefix-v66d only.

## KCC historical runtime triage and offsetof repair v66c (2026-11-30)

Runtime repair takes precedence over policy audit and size reduction.
All 132 original run_fail cells replayed on v66b and v66c, identical
failure keys and assemblies. Six sources, 22 profiles each. Twelve
PDP-6 diagnostic copies (opt/noopt) identify first failing lines:
bf64-1:36, 991118-1:68 (64-bit sign extensions on signed 71-bit
type); bf-sign-2:57 (32-bit int promotion assumption); 991014-1:46
(raw word pointer compared with C-byte count); 980526-2:21 (actual
observed 36-bit device d15800078 versus 32-bit 15800078, signed
shift overflow in original); eeprof-1:22 (no profiling entry call).
All original source files and matrix rows retained. No reclassification
as unsupported or raw pass. Five source-faithful native ports now
pass 110/110; eight existing target companions pass 150/150.
The original bitfield operations and nine-register pressure expression
are retained in ports, with independent signed/36-bit oracles and
defined arithmetic. The large-layout port retains exact old extent,
uses real offsetof and representable byte/word pointer differences.
The 110 target-correct obligations are verified, not 110 compiler
miscompilation fixes. The 22 eeprof cells are an unresolved feature
requirement, not a proven code generation defect: no instrumentation
option in KCC, -finstrument-functions rejects unknown -f. Do not
implement fake hooks or count uninstrumented execution as passing.

Real defect exposed by the large-layout port: installed stddef.h
omitted offsetof (22/22 compile_fail), existing internal operator
only handled simple struct members and decoded packed offsets as
ordinary byte-pointer offsets. KCC 70bd446 restores the standard
macro, computes nested/union/constant-array member offsets in C
bytes, checks size_t overflow, rejects bitfields and unaddressable
sub-byte members. No IR format change. New header+compiler install
only in isolated prefix-v66c. New member-designator fixture 22/22,
72 diagnostic rejections, 16 actual split executions, 82 standard
phase identities PASS. Initial focused split harness incorrectly
passed -I to KPARSE; corrected KCPP-only invocation, final PASS.
392 policy guard replay 244 pass/148 fail, all assemblies identical.
Native image+BSS 35307/62857/60706/29849, KPARSE +583, other
phases/BSS unchanged; all native images link/DXR validate. Full
native execution and peak memory unverified.

Historical raw ledger stays 280 (148 policy, 132 runtime, no
compile/link/timeout); 110 runtime obligations now covered by
verified ports, 22 instrumentation cases unresolved. No full
matrix replay, unsupported 2008 unchanged. See exact manifest
manifests/PDP10-KCC-RUNTIME-TRIAGE-20261130-v66c.tsv.
Evidence: $HOME/tmp/kcc-runtime-v66c.BwqfJ0kA/.
Branch kcc-repair-20261130-v65s, shared v65q untouched.

## KCC wide terminal comparisons and power-of-two repair v66b (2026-11-30)

KCC 8964532 extends the v66a single-terminal proof to wide
comparisons and constant divisors. No general whitelist expansion.
Fix negative low-word divisor masks, high signed remainder sign
restoration, signed minimum divisor classification, unsigned
high-word division across the canonical low35 sign hole, and
native unsigned modular power detection. All 11 optimized profiles
of the 182-case independent power-of-two test failed with v66a;
11 noopt passed. Aggregate PDP-6 baseline group mask 034630
(p36,n1,n36,n70,u35,u36,u70) becomes zero. All 22 candidate profiles
pass; 22 comparison and 22 original identity semantic profiles
also pass. Broader replay 450 executions/44 compile_only PASS.
32 assembly positives, 112 rejected mutations, 32 missing-mode
rejects, 24 actual split executions, 82 phase identities and
declared-oracle audit PASS. Mode-specific power-of-two policies
require strength reduction in opt and verified restoring loop in
noopt, not blanket exemptions. Comparison guard unchanged.
392 replay: 244 pass/148 fail; 40 recoveries (8 compiler-only
comparison, 16 opt correctness/optimization+policy, 16 noopt
mode-specific policy with semantic verification), 343 unchanged
assemblies, 49 changed; no new failures. Real PDP-6 optimized DOBJ
text: compare 151->69, negative power2 330->206, signed wide
power2 186->115, unsigned wide power2 134->58, identity 148->98.
Mixed-type sd70 still uses stack reconstruction. Native image+BSS
35307/62274/60706/29849, deltas 0/+11/+31/+74, BSS unchanged.
All native images link/DXR validate; full compiler execution and
dynamic RAM unverified. Remaining historical actionable failures:
280 (148 policy across 60 sources, 10 opt/138 noopt; 132 runtime;
zero compile/link/timeout). New numerical bug not subtracted from
frozen runtime cohort. Unsupported 2008 unchanged; no full matrix
rerun. Isolated prefix-v66b only; branch kcc-repair-20261130-v65s.
Evidence: $HOME/tmp/kcc-wide-terminal-v66b.TRvj86U3/; manifest
manifests/PDP10-KCC-WIDE-TERMINAL-REPLAY-20261130-v66b.tsv.

## KCC terminal wide division and remainder v66a (2026-11-30)

KCC b979f4c recognizes a single terminal return of DIV/MOD
with distinct wide identifiers, allowing the existing read-once,
unmodified, fully register-passed pair consumption path. Does not
extend the general direct-use whitelist: repeated operations can
invoke runtime helpers. Divider scratch preservation unchanged.
Four historical policies now distinguish mandatory preserved
scratch saves from operand reconstruction, verify carry transfer
and temporary reuse by AC role, exclude quotient insertion from
remainder loops, and check signed quotient/remainder sign state.
450 broader semantic cells (406 executions, 44 compile_only),
22 new numerical profiles (60 independent signed/unsigned vector
rows), 10 mixed GCC/KCC ABI executions, 24 assembly positives,
80 rejected mutations, 16 helper fallback checks, 16 actual split
executions, 82 phase identities and declared-oracle audit PASS.
392 replay: 204 pass, 188 fail, 32 exact recoveries, 360 unchanged
assemblies, 32 changed, no new failures. Actual DOBJ four-function
divider text PDP-6/KA10 opt 353 -> 276, KI10 341 -> 276, KS10
339 -> 275 words. Necessary scratch saves retained. Native
image+BSS words 35307/62263/60675/29775; KPARSE +121, others
unchanged. All native images link/DXR validate; complete native
compiler execution and peak memory unverified.
Remaining actionable historical failures: 320 (188 policy across
65 sources, 30 optimized/158 unoptimized; 132 runtime; zero
compile/link/timeout). Unsupported 2008 unchanged. No full matrix
rerun. Isolated prefix-v66a only; branch kcc-repair-20261130-v65s.
Evidence: $HOME/tmp/kcc-wide-div-v66a.PnyOcSiq/; manifest
manifests/PDP10-KCC-WIDE-DIV-REPLAY-20261130-v66a.tsv.

## KCC wide multiply result pair v65z (2026-11-30)

KCC 7256bb1 accumulates the two full-MUL cross products in the
dying second pair and forms the final low-word product directly
in the result pair. Two copies and a redundant low sign mask
removed; three instructions per multiply, both resident and
one-word snapshot paths. Preserve full MUL (IMUL overflow cannot
represent modular bit 35). Initial experiment put the cross sum
in the clobbered low result, failing 33/132 semantic cells;
corrected destination passes all 132. Rejected experiment retained
in evidence, not committed. All 22 new numerical vector profiles
pass (76 independent unsigned products, two signed cases per
profile). 8 real assembly positives, 64 rejected mutations, 16
actual split-pipeline executions, 82 phase identities and
declared-oracle audit PASS. Updated AC-operand guard checks
three full MULs, original low-word preservation, cross-product
bit recovery, final pair update and no stack snapshots.
No-op frame adjustments in unoptimized code remain permitted.
Two old snapshot-count failures and eight AC-operand guards
recovered. 392 replay: 172 pass, 220 fail, exactly ten recoveries,
376 unchanged assemblies, 16 changed; no new failures. Real DOBJ
text decreases six words per two-function fixture, unchanged
relocations. Native image+BSS 35307/62142/60675/29775; KPARSE
and KOPT -15 each, other phases and BSS unchanged. All native
images link/DXR validate; full native compiler execution unverified.
Remaining actionable historical failures: 352 (220 policy across
69 sources, 46 optimized/174 unoptimized; 132 runtime; zero
compile/link/timeout). Unsupported 2008 unchanged. No full matrix
rerun. Direct-use whitelist excludes division/remainder; next
audit helper-call safety before expanding resident eligibility.
Evidence: $HOME/tmp/kcc-wide-mul-v65z.h1aEdQXo/; manifest
manifests/PDP10-KCC-WIDE-MUL-REPLAY-20261130-v65z.tsv.
Isolated prefix-v65z only; branch kcc-repair-20261130-v65s.

## KCC preserved indirect call target v65y (2026-11-30)

Compiler a8973fc removes the function-pointer stack snapshot only
for a nonvolatile identifier already in a reserved preserved AC
with side-effect-free arguments. At the final call edge load AC16
or use the peephole-folded preserved-AC indexed call. Retain the
existing stack snapshot for all other designators/argument effects;
the earlier AC16 pseudo-expansion clobber repair remains intact.
The updated original indirect-call-byteptr policy tracks incoming
AC values and allows only original preserved-register saves before
the call. No redundant target/argument snapshot allowed. All eight
baseline assemblies reject, eight candidate assemblies pass.
Actual assembled fixture text: opt 155 -> 151, noopt 208 -> 205
words, one fewer relocation and one less temporary stack word.
44 new semantic executions, 120 broader ABI executions,
16 actual split-pipeline executions, 8 assembly positives,
40 rejected mutations, 32 companion shape checks and 82 phase
identities PASS. Declared-oracle audit 464 directives/29 assertions
PASS. Policy replay 162 pass/230 fail, exact eight recoveries and
384 other assemblies byte-identical. No new failure identities.
Native image+BSS words: 35307/62157/60675/29790; respective
deltas -8/-16/+34/-8, unchanged BSS. All native images link and
DXR validate; complete native compiler execution unverified.
Configured actionable failures: 362 (230 policy, 132 runtime,
0 compilation/link/timeout); 71 remaining policy sources,
52 optimized and 178 unoptimized. No full matrix replay.
No unsupported reclassification. Isolated prefix-v65y only.
Evidence: $HOME/tmp/kcc-indirect-target-v65y.4e7mnpaB/; manifest
manifests/PDP10-KCC-INDIRECT-TARGET-REPLAY-20261130-v65y.tsv.
Branch kcc-repair-20261130-v65s continues.

## KCC policy identity audit v65x (2026-11-30)

First policy increment: testkit 5b66a56f; compiler unchanged at
0bbdb40 (v65w). Correct old assembler spelling assumptions without
changing generated code or disabling optimization assertions.
Shared fixed epilogue: recognize the private GAS function identity
and require one return with three distinct conditional paths to its
actual shared label. Packed static POINT: require the actual defined
private backing symbol and bit position 5, not a bare-name substring;
reject external/exported backing objects. Preserved BLT: accept the
PDP-6 ADD/SUB equal-half stack adjustment as well as ADJSP, and
verify the ordered exact save/restore spans and frame sizes.
14 verified policy corrections (8 shared epilogue, 4 packed POINT,
2 preserved BLT); 392/392 generated assemblies byte-identical.
54 relevant semantic executions, 8 real assembly positives, 40
negative assembly mutations, declared-oracle audit (465 directives,
29 additional assertions) PASS. No compiler repair or code-size
improvement claimed. No unsupported or failed test removed.
Remaining 238 policy failures across 72 sources (56 optimized,
182 unoptimized); 132 runtime, no compilation/link/timeout:
370 actionable historical failures. Next distinguish genuine
optimization defects from noopt scope and obsolete instruction
patterns. Do not blanket-disable noopt policies. Native footprint
unchanged; no compiler rebuild or installation needed.
Evidence: $HOME/tmp/kcc-policy-v65x.zyg7sucW/; exact transition
manifest manifests/PDP10-KCC-POLICY-IDENTITY-REPLAY-20261130-v65x.tsv.
Branch kcc-repair-20261130-v65s continues.

## KCC finite math and exponent-zero repair v65w (2026-11-30)

KCC 0bbdb40 adds separately selectable finite D-format floor, pow
and errno members compiled from the verified GCC-side C algorithms
with the KCC ABI. Optional libp10math-v1.a, new math.h/float.h and
errno constants; core libc archive unchanged. Original math clients
980709-1.c and 990826-0.c pass all four historical PDP-6 cells.
The 22 numerical companion cells initially failed because KCC
flushed normalized exponent-zero literals to zero. Shared literal
and constant packer and hosted conversion paths now accept biased
exponent zero; hexadecimal rounding can carry into this bin.
All 22 companion profiles PASS with exact limits, floor, power,
domain/range/errno checks, and relative tolerance 2^-51 for selected
fractional powers. 22740 independent exact constant cases, 2048
native evaluator executions, 8 archive extraction checks, 82 phase
identities and member selection controls PASS. 392 policy guard
keys/status unchanged (140 pass, 252 policy_fail).
Native image+BSS words: KCC/KCPP 35315 (+1), KPARSE 62173,
KGEN 60641, KOPT 29798; BSS unchanged. All native images link/DXR
validate; complete native compiler execution unverified.
Math member words: floor 177 text, pow 1424 text, errno 1 BSS,
excluding shared arithmetic/conversion routines. No full libm,
correct rounding guarantee or general arithmetic range/status
repair claimed. Host installed only in prefix-v65w via local.tar.gz.
Configured actionable KCC failures: 384 (0 compile, 0 link, 252
policy, 132 other runtime, 0 timeout), unsupported 2008 unchanged.
Compilation stage complete for the historical cohort. Next: policy
failures (76 sources), then runtime. Size reduction remains suspended.
Evidence: $HOME/tmp/kcc-finite-math-v65w.OtEhBymy/; exact transition
manifest manifests/PDP10-KCC-MATH-REPLAY-20261130-v65w.tsv.
Dedicated branch kcc-repair-20261130-v65s continues.

## KCC noreturn and late static library linkage v65v (2026-11-30)

KCC 39c5f78 adds a typed GNU provisional _exit declaration and
preserves the plain assembler spelling on compatible late static
definition in long-name GAS output. No export or external relocation
is introduced for that local identity. Ordinary explicit conflicts
and non-library implicit declarations retain existing diagnostics.
Direct call nodes record proven noreturn contracts (declared
attribute or compatible GNU external library prototype); optimized
unreachable suffixes are removed using existing label checks.
KIR8 and KPCODED v27 require matching consumers; old versions reject.
All eight original builtin-noret-1.c cells compile/link/execute,
including the stronger original __OPTIMIZE__ link oracle in four
optimized profiles. The 22 new companion executions, 144 declaration
controls, 16 full split-pipeline executions with independent exported
_exit, two old-version rejects, 224 scope checks, 82 phase identities
and format checks PASS. The 392 policy guard keys/statuses agree
(140 pass, 252 policy_fail). Native output can retain unused .extern
declarations, but no dead-call relocations survive. Actual linking,
not textual absence of parser-only declarations, is verified.
Native image+BSS words: KCC/KCPP 35314, KPARSE 62173 (+286),
KGEN 60641 (+27), KOPT 29798 (+12), BSS unchanged. All native images
link/DXR validate, not executed. Host staged only in prefix-v65v
via local.tar.gz; shared v65q untouched.
Configured KCC actionable failures: 388 (4 compile, 0 link, 252
policy, 132 other runtime, 0 timeout), unsupported 2008 unchanged.
Remaining compilation: genuine math.h/pow/floor library support,
four PDP-6 cells. No other historical cohort reclassification.
Evidence: $HOME/tmp/kcc-noreturn-v65v.LnbcA6pS/; exact transition
manifest manifests/PDP10-KCC-NORETURN-REPLAY-20261130-v65v.tsv.
Dedicated branch kcc-repair-20261130-v65s continues.

## KCC legacy block-static compatibility v65u (2026-11-30)

KCC 1203151 records parser-only provenance for expired GNU legacy
block-static function declarations. A parameterless implicit-int
definition may supersede an exclusively legacy void(void) declaration
with a warning; prior callers cannot consume the void result, and
the external symbol spelling and argument ABI remain unchanged.
Ordinary extern, visible file-scope declarations, explicit conflicting
return types, incompatible parameter lists and strict-mode conflicts
remain errors. No blanket relaxation of function type checks.
All 22 historical 920625-2.c codegen cells PASS, unchanged source.
New semantic fixture 22/22 PASS (direct/indirect calls and subsequent
integer result), 288 GNU/strict diagnostic controls, eight full split
pipeline executions, 224 scope checks, 320 hidden-prototype checks,
82 standard phase identities PASS. Policy guard keys/statuses
unchanged (140 pass, 252 policy_fail). Native words KCC/KCPP 35314,
KPARSE 61887 (+78), KGEN 60614, KOPT 29786, no BSS change.
Host staged in isolated prefix-v65u; native linked/DXR validated,
not executed. KIR7/KPCODED v26 unchanged.
Configured actionable KCC failures: 396 (12 compile, zero link,
252 policy, 132 other runtime, zero timeout). Unsupported 2008 unchanged.
Remaining compilation: 8 implicit _exit/static conflicts and 4
missing math-library cases. Late static linkage needs a stable
assembler binding for references already emitted by streaming phases;
noreturn optimization must be separately verified, not bypassed.
Evidence: $HOME/tmp/kcc-decl-v65u.YgP5XayJ/; exact transition manifest
manifests/PDP10-KCC-LEGACY-BLOCKSTATIC-REPLAY-20261130-v65u.tsv.
Dedicated branch kcc-repair-20261130-v65s continues.

## KCC wide literal compatibility v65t (2026-11-30)

KCC 25165eb adds diagnosed modulo-71-bit truncation of overflowing
explicit nondecimal LL/ULL literals in the GNU/KCC compatibility
dialect. Strict modes, decimal/narrow overflow and malformed suffix
diagnostics remain unchanged. The new additive KPTB lexical event
defers dialect-specific diagnostics to the parser; an older reader
rejects the new event. No KIR7/KPCODED layout change. The #if reader
retains its own existing overflow policy. Four historical compilation
cells (ashldi-1.c/ashrdi-1.c, PDP-6 opt/noopt) compile, link and execute
unchanged. 226 integrated and 14 actual split diagnostic controls,
82 phase checks, 466 wide executions and 98 compile-only cells pass.
392 policy guard keys/statuses identical (140 pass, 252 policy_fail).
Native words KCC/KCPP 35314 (+30), KPARSE 61809 (+29), KGEN 60614,
KOPT 29786. No BSS change; native linked/DXR validated, not executed.
Host staged in isolated prefix-v65t via local.tar.gz.
Configured actionable KCC failures: 418 (34 compile, zero link,
252 policy, 132 other runtime, zero timeout). Unsupported 2008 unchanged.
Remaining compilation: 22 legacy explicit declaration conflicts,
8 implicit _exit/static conflicts, 4 absent math library cases.
Historical installed GCC accepts both legacy inputs (O0/O2);
freeReturnStruct is external, _exit is internal. Do not silently
weaken explicit declaration diagnostics or export a formerly
internal definition; proper GNU compatibility requires a separate
linkage/ABI investigation. No reclassification of these 30 cells.
Evidence: $HOME/tmp/kcc-wide-gnu-v65t.qkGeBS5N/; exact transition
manifest manifests/PDP10-KCC-WIDE-GNU-REPLAY-20261130-v65t.tsv.
Dedicated branch kcc-repair-20261130-v65s continues.

## KCC link repair v65s (2026-11-30)

KCC b456f2b extends the existing typed GNU builtin mechanism to
printf, fprintf, puts, putchar, fputs, fputc and fwrite. Variadic
calls use the native ABI and preserve external vs local symbol
identity. KCC-only standalone test console stream handles support
stdout/stderr and formatted/unformatted output with real error
returns. No hosted DAIMOS filesystem stdio implementation implied.
All eight exact remaining link cells compile, link and execute.
The new stream fixture passes 22 profiles with exact transcripts,
including partial writes, invalid streams, local printf shadowing
and return values. Existing console and memory-builtin suites each
pass 22 profiles; selector controls pass. Policy guard keys/statuses
unchanged (140 pass, 252 policy_fail). All 38 outstanding compilation
cells reproduce unchanged. Native image+BSS words: KCC/KCPP 35284,
KPARSE 61780 (+256), KGEN 60614, KOPT 29786 (+104); BSS unchanged.
No native execution claim. Compiler staged in branch-only prefix
via local.tar.gz; shared installation remains v65q.
Configured KCC actionable counts: 422 (38 compile, zero link, 252
policy, 132 other runtime, zero timeout). Historical raw records
and unsupported 2008 unchanged. Next: compilation failures first.
No claim of GCC-specific stdio peephole transformations: the
original KCC profiles do not define GCC __OPTIMIZE__.
Evidence: $HOME/tmp/kcc-stdio-v65s.MAiPr9xF/; exact transition manifest
manifests/PDP10-KCC-LINK-REPLAY-20261130-v65s.tsv.
Dedicated branch kcc-repair-20261130-v65s includes v65r timeout repair.

## KCC timeout resolution v65r (2026-11-30)

Installed compiler unchanged (b5cf3a7/v65q). Isolated unconfigured
960521-1.c reproduces optimized timeout and unoptimized low-core
failure. At foo, simulator examination proves a=0, b=1 and
n=0100000 octal: two failed malloc calls and a null pointer increment.
The automatic arena contains 4096 words, versus 65536 requested payload
words. Configure the unchanged upstream source with its existing
STACK_SIZE=16000 target-byte option (4000 payload words, 96 words for
metadata). The normal runner passes both configured original cells
and all eight independent 4096-element array-boundary cells. No
timeout limit, source, matrix, allocator or compiler binary changed.
The unconfigured full-size test is not a pass and remains outside
the freestanding memory contract. Preserve historical raw evidence.

Configured KCC actionable failures: 430 (38 compile, 8 link, 252
policy, 132 other runtime, zero timeout). Both original cells are
accounted for separately in the transition manifest, not represented
as compiler fixes. Unsupported 2008 unchanged. Next: eight link cells,
then compilation, optimization policy, remaining runtime.
Evidence: $HOME/tmp/kcc-timeout-v65r.bUMgsyvZ/; see
manifests/PDP10-KCC-TIMEOUT-REPLAY-20261130-v65r.tsv.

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
