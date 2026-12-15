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

## GCC phase acceptance and extended-link recovery (2026-12-01)

GCC fb6aba46, DAIMOS host tools c0fd9d07. Restore the documented
host-only DOBJ2 and sparse P10X1 fixed-address linker in the
authoritative integrated tools/host tree. The historical standalone
pdp10-tools repository was unavailable. Preserve DOBJ1/DOBJ3 and
legacy DXR/XIP paths; reject DOBJ2 in local linking/folding and
DOBJ3 in P10X1. No native tool, DAIMOS kernel, guest image or DXR
format change. Extended placement uses existing object buffers,
with a transient two-bit-per-word DOBJ2 overlap validator.

The existing extended exact16 fixture exposed a GCC O2 caller-save
timeout: separate single-register restore used C byte displacement
instead of the PDP-10 RTL word displacement within a paired save
slot. Correct the offset in setup_save_areas, preserving DMOVEM.
All 20 exact16 profiles pass on SIMH and KLH10.

27 focused suites pass staged and after a clean out-of-tree GCC
build and installation. All 19 registered GCC global suites,
DOBJ2, P10X1, paging/ISA, DOBJ1, DOBJ3, DAS WORD36 and XIP checks
pass. Installed logs contain 105 SIMH and 105 KLH10 extended
execution observations and 32 local wide-integer observations.
244 adjacent local guards (208 pass, 36 compile_only) match before,
staged and installed assembly byte-for-byte; 148 measured image/BSS
pairs unchanged. Local reference DXR matches the prior linker.
Host-only tests were repeated with the proper integrated source
root and without the target COMPILER_PATH contaminating host cc.

Installed compiler SHA256:
54cda05f465c43224590f6b68f8f593c02ef020bb7aed7f0d4f01a9c88b87e46.
Installed dlink SHA256:
b62f6c40121099c8c53882409abab07e7e7b43f0d9527e8ddfdd76a2e56690d4.

Full GCC matrix admission dry run: 92611 cells, 44 profiles,
no missing sources or profile-kind errors. Inventory and ownership
audits pass. Freeze manifest pins implementation revisions, matrix
inputs and 77 installed files. Ready for the fresh full GCC sweep;
no full sweep executed in this increment. The historical 1317-key
reconciliation remains cumulative, not a simultaneous replay.
Huge code model, broader extended runtime, raw Unicode input,
general C99 conformance and peak RAM/speed are not claimed.

Evidence: PDP10-GCC-P10X-ACCEPTANCE-20261201-v1.tsv,
PDP10-GCC-CALLER-SAVE-GUARDS-20261201-v1.tsv and
PDP10-GCC-SWEEP-FREEZE-20261201-v1.tsv under manifests/.
Raw evidence and backups: $HOME/tmp/p10x-recovery-v1.hvULZw.

## Mixed GCC/KCC C99 linkage and extended prerequisites (2026-12-01)

Installed GCC 41fad5df (ledger 43318a7d), KCC f0e89fd.
The new c99-mixed-linkage-v1 checker uses the existing UCN, long
ASCII and external-inline source oracles unchanged. Each translation
unit is compiled independently by GCC or KCC; no ABI adapter,
symbol rewriting or private phase-stream interchange is used.

352/352 mixed linkage profiles pass: UCN 176, ASCII identifier 88,
inline 88. Both homogeneous-provider directions and both
heterogeneous-provider directions pass across 11 local CPU/ISA
profiles (PDP-6, KA10, KI10, KS10). Paired optimization selections
cover GCC O0/O1/O2/Os and KCC -n/-O, not their complete Cartesian
product. All 176 inline missing/duplicate-provider negative links
reject with the expected linker diagnostics. Installed cc1, KCC,
DAS and dlink hashes match before/after. Inventory and ownership
audits pass. No compiler, ABI or matrix admission change.

Shared C99 manifest v9: all 86 sources have prior passing evidence
for their 44 GCC profiles (3784 cells), not a fresh replay or
a complete conformance result. No full testkit sweep.

Extended prerequisites on the installed toolchain:
gcc-global-static-pointer-v56i passes all four compiler profiles
(object-level relocation checks); kl10b-section-execution-v56b
passes positive and negative controls; kl10b-global-isa-v56c passes
92 instruction assertions and 20 physical memory observations.
kl10b-extended-link-v56m fails at the first --extended invocation:
installed dlink does not recognize this option. XMOVEI encoding,
strict-base rejection and the preceding local link passed. The
historical host-only P10X implementation is not present in the
current daimos-tools HEAD; restore or recover that capability
before claiming new extended C runtime acceptance. No change
made to the linker or assembler.

Evidence: manifests/PDP10-C99-MIXED-LINKAGE-20261201-v1.tsv.
Raw evidence: $HOME/tmp/gcc-kcc-mixed-ucn-v1.nqbxAy.
The prior 1317-key failure reconciliation remains unchanged.

## GCC constant array row stride and failure reconciliation (2026-12-01)

Compiler 41fad5df. The constant-subscript MD_ARRAY_OFFSET path
treated an array-valued element smaller than one word as a single
native scalar byte. For a three-char row it added nine unwanted
bits per row, making direct stores disagree with the declared
row extent and pointer arithmetic. Array-valued elements now
retain their laid-out extent; scalar and record padding policies
are unchanged.

The remaining shared c99-address-array-function-v1.c cohort
reproduced 36 run_fail and eight timeout outcomes on the installed
compiler. All 44 pass staged and installed. New native-row-stride
regression: 44 run_fail -> 44 pass, including static relocations,
automatic and global arrays, indirect dynamic subscripts, char
and short rows, three-dimensional arrays and neighboring fields.
All 88 installed assemblies match the tested candidate.
428 adjacent guards pass before and after, all assembly-identical.
Measured target image deltas -5..0 words, guard image unchanged,
all measured BSS unchanged. Inventory and ownership audits pass.

Reconciliation of distinct GCC matrix failure keys in dated
20261201 C99 candidate/after/status manifests and GCC staged
failure manifests with test/machine/compiler/profile/kind columns:
1317 keys, 1273 matched earlier successful installed evidence
with current source hash, 44 required replay. The remaining 44
now pass. Preserve historical observations; this is not a fresh
simultaneous replay of the 1317 keys, all manifests, or the full
testkit. Separate-TU acceptance remains in its own manifests.
The new 44-cell regression is separate.

Installed cc1 SHA256:
dca9a70f8b3b2f80e140792c17f62f23e27fcf2d9af64568c88d01c858265b17.
Evidence: manifests/PDP10-GCC-C99-NATIVE-ROW-STRIDE-20261201-v1.tsv
and PDP10-GCC-FAILURE-RECONCILIATION-20261201-v1.tsv.
Raw evidence: $HOME/tmp/gcc-residual-v1.9URC66.
No full sweep, extended-section execution, arbitrary nonnative
row layout, peak RAM or speed claim.

## GCC C99 UCN identifiers and original failure queue closure (2026-12-01)

Compiler bb56d4a7. The lexer validates C99 Annex D identifier ranges
and interns lowercase BMP escape keys. Equivalent short and long
spellings share identity; alternate raw spellings occupy the existing
two-word token payload without increasing ordinary token size.
Macro lookup, paste and source output use the appropriate identity or
spelling. External UCN assembler keys use the KCC $$U convention;
private names use translation-local declaration serials. Overlong
external keys and reserved assembler prefixes are diagnosed.
Narrow unrepresentable execution characters map to '?'; invalid
literal UCNs above U+10FFFF are rejected. UCN function-name literals
use execution characters, not the canonical escape key.

616 targeted cells: 440 pass, 88 compile_fail, 44 compiler_ice and
44 policy_fail before; all 616 pass staged and installed. Includes
the original 44 identifier failures and 132 additional recoveries.
All 132 previously passing positive assemblies remain identical.
Separate-TU GCC linkage: 0/44 before, 44/44 staged and installed;
all 132 staged/installed assembly pairs match. 37 exact lexical,
diagnostic and driver probes pass staged and installed.
All 308 adjacent guards pass both before and after with identical
assembly. All measured paired image and BSS sizes unchanged.
Pragma round-trip, inventory and script ownership audits pass.

Original 679-outcome installed failure baseline: 679 recovered,
zero remain in that specific historical cohort. This is cumulative
targeted acceptance, not a simultaneous replay of all 679 on this
binary or a complete shared C99 matrix acceptance. Newer defects
and separately admitted tests remain independent.

Installed cc1 SHA256:
69d524ad99160a24186450af55293e860ac3af46369d84d50b982bed9c865ce7.
Evidence: manifests/PDP10-GCC-C99-UCN-20261201-v1.tsv and
PDP10-GCC-C99-UCN-LINKAGE-20261201-v1.tsv.
Raw evidence: $HOME/tmp/gcc-ucn-v1.BCh9fk.
No full sweep, raw Unicode source input, mixed GCC/KCC UCN linkage,
complete C99 conformance, peak RAM or speed claim.

## GCC Boolean field constraints and native stdint.h (2026-12-01)

Compiler 5ea1090d. Strict C99 Boolean bitfields have one value bit;
zero-width unnamed fields remain valid. GNU99 retains the existing
storage-width extension without pedantic mode; pedantic diagnostics
and rejection above the storage width are verified. No legal field
layout or runtime changes.

The bare-target compiler-owned stdint.h is installed via the normal
USER_H mechanism. Least widths are 9/18/36/71 (72 in raw mode);
fast widths are 36/36/36/71 or 72. No false exact 8/16/32/64 types.
Pointer integers occupy one word; size_t and ptrdiff_t limits use
the actual GCC unsigned long and long types. Narrow limit and
constant macros have promoted int type. The header does not invent
hosted signal or wide I/O types.

220 targeted cells: 88 pass, 88 compile_fail, 44
unexpected_compile_success before; all 220 pass staged and installed.
Original Boolean and stdint cohorts recover 44 each; the new
header-contract fixture recovers 44 more outside that baseline.
The 88 previously successful legal/GNU Boolean assemblies remain
identical. 110 exact diagnostic and header probes pass staged
and installed, including raw-mode compilation and GNU89 header use.
468 adjacent guards pass both before and after (424 positive
assembly-identical, 44 negative). Measured image/BSS sizes unchanged.
Inventory and script ownership audits pass. No full sweep.

Original 679-outcome baseline: 635 recovered, 44 remain queued
(UCN identifiers). No other failure cohort freshly replayed.

Installed cc1 SHA256:
f4cea055351739d64432ed322b506b451af4553cf37cf5ad46328faadb77c754.
Installed stdint.h SHA256:
8b3e486d524ed79cd1f4635d95cb3b140dbe5b5ef297f144f4423889a8573bd6.
Replay: manifests/PDP10-GCC-BOOL-STDINT-20261201-v1.tsv.
Raw evidence: $HOME/tmp/gcc-bool-stdint-v1.LxHYhR.
No raw-72-bit guest execution, complete C99 conformance, peak RAM
or speed claim.

## GCC preprocessing integer precision repair (2026-12-01)

Compiler 85f08b37. The cpplib expression evaluator formerly used
one host integer, losing values above 64 bits. Two unsigned host
words now implement target-width arithmetic, comparisons, shifts,
literal conversion and overflow detection. Native 71-bit and
explicit raw 72-bit modes use their respective intmax/uintmax
representations. The driver forwards the raw option through
preprocessing-only paths. Unevaluated operands preserve their
signedness, and logical negation produces a signed value.

Original c99-float-limits-v1.c: 44 compile_fail -> 44 pass.
New gcc-cpp-wide-limits-v1.c: 44 compile_fail -> 44 pass.
All 88 cells pass on the installed compiler with staged assembly
identity. Independent host checker: 66436 exact truth values,
56 diagnostic probes and two integrated/separate driver parity
pairs pass staged and installed. The baseline checker fails.
All 528 adjacent guards pass both before and after with identical
assembly and unchanged measured linked image/BSS sizes.
Existing pragma round-trip checker passes. Inventory and script
ownership clean. No full testkit sweep.

Original 679-outcome baseline: 547 recovered, 132 remain queued
(44 each _Bool bitfield constraints, stdint.h and UCN identifiers).
The 44 new regression recoveries are outside that baseline.
No other failure cohorts freshly replayed.

Installed cc1 SHA256:
0101a6a6680120686125dade39dc457d291d0bdc3e31a39509f878b531e23cf9.
Replay: manifests/PDP10-GCC-CPP-INTEGER-20261201-v1.tsv.
Raw evidence: $HOME/tmp/gcc-cpp-integer-v1.FocFjU.
No raw-72-bit guest execution, peak RAM or speed acceptance claim.

## GCC C99 VLA, restrict and parameter entry repair (2026-12-01)

Compiler 0176875f. Strict C99 permits variable array extents; bracket
[*] has a complete symbolic prototype-only extent, not an omitted
bound or invented count. Each prospective parameter list owns its
pending size expressions. Only the defining list restores them for
execution, and function signature types normalize nonconstant bounds
without losing the actual parameter object's dimensions. The C99
composite type prefers constant, actual runtime, symbolic prototype,
then incomplete extents. Deferred ISO inline providers retain their
entry bounds, and parameter-declarator internal-linkage references
are recorded before folding. Restrict on array typedefs qualifies
the elements; invalid restrict uses remain rejected. Invalid VLA
array compound literals are rejected before creating a temporary
object. Invalid local [*] recovery and the symbolic extent tree walk
were corrected before final acceptance.

792 focused cells: 484 pass, 220 compile_fail, 44 compiler_ice and
44 unexpected_compile_success before; all 792 pass staged and
installed. Includes 132 original strict VLA cells, 44 original [*]
negative cells, 44 valid-types guard failures, 44 multidimensional
compound-literal ICEs and 44 newly admitted entry regression cells.
118 exact C99/GNU99/C89 diagnostic and type probes pass staged and
installed. Existing VLA switch checker 608/608 and inline checker
112/112 pass staged. All 484 adjacent guards pass both before and
after (352 positive assemblies identical and 132 negative passes).
Measured guard linked image and BSS sizes unchanged. No paired
successful runtime images in the target cohort before the repair.
Inventory and ownership clean. No full testkit sweep.

Original 679-outcome baseline: 503 recovered, 176 remain queued.
The 132 additional recoveries in this repair are outside the original
baseline. Remaining original cohorts: preprocessing integer limits,
_Bool bitfield constraints, stdint.h and UCN identifiers (44 each).
No other failure cohorts freshly replayed.

Installed cc1 SHA256:
343cf9467b727efa8b05fcc32e0cf53cdb46353984a7a9abfa3eb0adbb4db19a.
Replay: manifests/PDP10-GCC-C99-VLA-20261201-v1.tsv.
Raw evidence: $HOME/tmp/gcc-vla-repair-v1.sssrJS.
No complete C99 conformance, nested GNU function VLA, extended-section,
peak RAM or speed acceptance claim.

## GCC ISO C99 inline linkage and installed DAS verification (2026-12-01)

Compiler d17ef680. ISO C99/GNU99 file-scope declaration provenance
determines whether an inline definition supplies external code.
Pending bodies reuse the deferred-function queue until end of file.
Lexical body references and modifiable static objects are recorded
before expression folding, then diagnosed if the definition remains
inline-only. Invalid inline specifiers on nonfunction declarations,
including empty tag declarations, are diagnosed. GNU89 policy is
unchanged.

396 focused matrix cells: 77 pass, 55 link_fail and 264
unexpected_compile_success before; all 396 pass staged and installed.
Includes 44 newly admitted GCC profiles of the extended shared
inline fixture. Separate-TU contract: 0/44 before, 44/44 staged and
installed, with actual missing and duplicate provider rejection.
112 exact emission/diagnostic probes pass staged and installed.
All 24 GNU89 comparison assemblies are identical. Adjacent guards:
225 pass -> pass, all assembly-identical, and 44 compile_fail ->
compile_fail in c99-constraint-valid-types-v1.c (restrict and VLA).
All measured paired image and BSS sizes unchanged.

The installed DAS 0be5de8 independently resolves all 44 earlier
GCC identifier failures, with byte-identical assembly. No DAS source
or binary changes in this task. Original 679-outcome baseline:
327 recovered, 352 remain queued. This includes 231 additional
original inline/constraint outcomes and 44 DAS-dependent outcomes;
132 additional inline matrix failures outside that baseline recovered.
The 44 newer valid-types guard failures are separate. No full sweep.

Installed cc1 SHA256:
e5aebf0f5cc0e88c52d0aac22ad181af474a473f224f535d020635680477352b.
Evidence: manifests/PDP10-GCC-C99-INLINE-20261201-v1.tsv,
PDP10-GCC-C99-INLINE-LINKAGE-20261201-v1.tsv and
PDP10-GCC-DAS-INSTALLED-IDENTIFIERS-20261201-v1.tsv.
Raw evidence: $HOME/tmp/gcc-inline-repair-v1.AgoNxs.
Parameter-declarator reference constraints and complete C99
conformance remain unverified; prioritize strict VLA/restrict next.

## GCC stack narrow-array address repair v1 (2026-12-01)

Compiler 1a5f5a25. The invalid nested XEXP on SUBREG(REG) and the
inconsistent native narrow-array field coordinates were repaired.
Native 6/7/8-bit member arrays use declared physical coordinates,
with word alignment where required by native byte-pointer stepping.
Seven/eight-bit array extents include native word-tail padding.
The static constructor uses the same coordinates and emits aligned
relocatable fields through the normal constant emitter.

Original stackvar-pointers.c: 36 compiler_ice -> 36 compile_only
with unchanged source, profiles, and test oracle. New runtime
gcc-stack-narrow-array-v1.c: 44 compiler_ice -> 44 pass;
gcc-stack-narrow-reloc-v1.c: 44 run_fail -> 44 pass.
All 124 cells pass on the installed compiler with staged assembly
identity. Adjacent guards: 524 runtime pass and 72 compile_only
on both compilers. 560 guard assemblies identical; the 36 changed
runtime-struct-subword images shrink by 17..22 words. Relocation
regression image change 0..+1 words; measured BSS unchanged.

Installed cc1 SHA256:
f91b03d1da362510988b7ee9d6d141e791b12c37e5d4d39c37c4c077f299c5d1.
Replay: manifests/PDP10-GCC-STACK-NARROW-ARRAY-20261201-v1.tsv.
Raw evidence: $HOME/tmp/gcc-stack-aggregate-v1.sYqsF7.
Physical narrow-array record offsets may change; rebuild affected
translation units together. No general ABI, extended-section,
peak RAM, or timing acceptance. No full testkit sweep.
The separately installed DAS repair requires its own GCC replay;
the new stack repair does not alter the original 679-outcome count.

## GCC B11 stdio and stack-address repair v1 (2026-12-01)

Compiler c79fac2f. Target-format diagnostics and printf/fprintf/fputs
folds use logical target characters instead of raw host storage.
Reload now canonicalizes stack-address MOVEI RTL before post-reload
register propagation, retaining the distinction from the full AC17
pushdown word. All eight historical B11 failures recovered; all 12
historical stdio cells and 44 new gcc-stdio-fold-v1 cells pass staged
and installed with exact output transcripts. The host diagnostic
checker passes and rejects previously misinterpreted formats.

596 adjacent cells: 560 pass -> pass, 36 compiler_ice -> compiler_ice
in the existing stackvar-pointers.c guard. All 445 identical positive
assemblies and all 115 changed positive assemblies executed
successfully on both builds. This separately reproduced P0 crash
is in pdp10_expand_ADDR_EXP (pdp10.c:18737, stack_struct_char7);
it is not a regression from B11. Preserve all affected cells and
investigate before the remaining C99 source work. No full sweep.

Guard image size deltas 0..+3 words, BSS unchanged. Historical stdio
image deltas: opt-1 -9..0, opt-2 -25..-2, opt-3 +49..+113.
The new stdio regression gains 19..48 image words. BSS unchanged;
no peak stack or timing measurement. Installed cc1 matches staged:
93e090f90ecbcaabe550940e63f7c7adf1f7f577a8cd4ca73e8f9f73c0a0436a.
Evidence: manifests/PDP10-GCC-B11-STDIO-20261201-v1.tsv and
$HOME/tmp/gcc-b11-repair-v1.COSbwU.

## GCC _Pragma repair v1 (2026-12-01)

Compiler a8a4f830: isolate directive execution from the suspended
macro context stack, defer _Pragma during argument prescan, preserve
operand/replacement token storage, resolve file-scoped pragmas against
the real source buffer, and maintain text-printer line state.
Original shared fixture: 44/44 former compiler_ice cells pass.
Admit the unchanged extended KCC pragma fixture to all 44 GCC profiles
in strict C99 mode: 44/44 additional former ICEs pass. All 44 negative
operand controls pass on both revisions. All 280 adjacent macro
cells pass before/after; 236 positive guard assemblies are identical.
Seven independent preprocessor outputs identical. The new host
pragma test fails on the previous compiler and passes staged and
installed: argument duplication/discard/stringization, token runs,
-E and -E -P round trip, warnings, once, system_header, dependency,
poison and malformed operands. Inventory and script ownership clean.

Installed cc1 matches staged SHA256:
0551f70c4ac280b833da75d766168341a1f7136d39e220712a8bc5ecce014a43.
All 132 target cells replayed on the installed compiler with identical
candidate assembly artifacts. The driver hash is unchanged.
Replay: manifests/PDP10-GCC-PRAGMA-REPLAY-20261201-v1.tsv.
Evidence: $HOME/tmp/gcc-pragma-repair-v1.E04eIB.
44 prior baseline failures recovered, plus 44 newly admitted ones.
635 earlier failure outcomes remain queued, including 44 DAS-dependent
cells with a separately verified staged DAS repair. Other outstanding
cells were not replayed; no full sweep, target RAM or performance claim.

## Installed GCC 40b3b1f1 focused failure replay (2026-12-01)

A clean source build and installation from pdp10-gcc 40b3b1f1
with testkit 4fd91e0f reproduced all 635 previously failing matrix
cells, with identical cell keys and statuses: 264 compile_fail,
44 compiler_ice, 264 unexpected_compile_success, 11 link_fail,
52 raw run_fail. Of the latter, 44 are DAS duplicate-symbol failures
and eight are the previously known B11 stdio runtime failures.
All 44 separate-TU inline profiles still fail with duplicate global
shared. Every _Pragma ICE still reports a segmentation fault.
No full matrix run, new fix, or replay of previously passing cells.

Installed driver SHA256:
b0c163097119684db4c7b45729d9f164f11f3f7dbc48248830fcbb8399070c4a
Installed cc1 SHA256 (identical to clean build output):
9bb2df806dcd3961eb7d470a4a3d315ef2cb2a5a59bd98efdfad9b171f0ce0c5

Versioned exact replay manifests:
PDP10-GCC-INSTALLED-40B3B1F1-20261201-v1.tsv and
PDP10-GCC-INSTALLED-40B3B1F1-LINKAGE-20261201-v1.tsv.
Local raw evidence and prior compiler backup:
$HOME/tmp/gcc-install-40b3b1f1-v1.S4gDc7.
The active GCC repair queue remains unchanged.

## GCC/testkit consolidation (2026-12-01, v1)

Merged the 26 recorded upstream testkit commits through 97e64a1a
with local GCC repair evidence (snapshot 2ccdc5b4). All shared
strict C99 obligations remain active: 43 sources, 1892 GCC cells
and 946 KCC cells. Preserved distinct GCC and KCC freestanding
math conversion dependencies and stream selection. No GCC source
repair or compiler installation performed during this integration.

Restored byte-exact upstream originals 980526-2.c, 991118-1.c,
bf-sign-2.c and bf64-1.c. The native-width adaptations from the
earlier A02 oracle repair now reside in separate
tests/semantic/regression/gcc-native-oracle-*-v1.c sources.
They pass 176/176 GCC cells. The immutable originals remain
scheduled as observation-only tests; their historical target-width
oracle discrepancies are not compiler defects. Do not equate the
adapted results with passing executions of the original bytes.

Merged runner replay: 77/82 pass, five previously known B11
failures. Exact v25 B11 queue replay: 8/8 run_fail on
stdio-opt-1.c, stdio-opt-2.c and stdio-opt-3.c. Five cells overlap
the first replay; do not sum them as distinct defects.
Inventory and script ownership audits report zero issues.
Freestanding selector, phase ownership controls and both generated
wide-oracle checks pass. Three evidence-dependent physical image
checkers are registered manual; two deterministic generators are
registered enabled in check-only mode.
Replay: manifests/PDP10-GCC-CONSOLIDATION-REPLAY-20261201-v1.tsv.
Local raw evidence: $HOME/tmp/gcc-consolidation-merge-v1.W0ECUv.

The installed GCC driver and cc1 hashes match the shared C99
baseline below. Its 627 matrix and 44 separate-TU failures are
historical observations on that binary, not a new complete replay.
The earlier 2280-cell GCC queue has eight B11 obligations left
after its recorded repair/oracle transitions, not a full-suite
pass claim. GCC's active repair priorities are tracked in
pdp10-gcc/gccerrors.md.

## KCC v66u translation limits and restrict compatibility (2026-12-01)

KCC f0e89fd: raise switch cases to 1023, preserve restrict qualifier
compatibility, allocate 15 active include contexts lazily, resolve
quoted headers relative to the physical including file, and grow
literal storage without invalidating existing literal pointers.
KPCODED30 supports 2051-word records; older streams retain their
2048-word cap. No alias optimization or ABI change.

Twelve new shared sources: baseline KCC 154/264, GCC 528/528;
candidate KCC 264/264. Entire shared KCC replay 1892/1892. All 55
remaining active v66g failures pass. Policy 282/282 with 673
adversarial controls; complete hosted split phase gate passes,
138 assembly comparisons. All five native DXRs validate; native
execution, peak memory, combined limits and full matrix still open.
Evidence: PDP10-C99-KCC-REPLAY-20261201-v66u.tsv,
PDP10-C99-LIMIT-RESTRICT-REPLAY-20261201-v66u.tsv,
PDP10-KCC-V66G-RESIDUAL-REPLAY-20261201-v66u.tsv.
GCC cells were run on the baseline toolchain; no GCC code changes.

Installed focused replay 264/264. Broader fresh native PDP-6 optimized
profile: stopped at a restartable checkpoint, 1167 of 2374 cells complete
(1109 pass, 58 compile_only, no failures). 1207 cells unfinished, including
four interrupted in-flight cells. The partial result manifest is
PDP10-KCC-PDP6-NATIVE-OPT-PARTIAL-20261201-v66u.tsv. Full all-profile
matrix replay is not complete. Local checkpoint: $HOME/tmp/
kcc-c99-audit-v66u-20261201-v1.OmPrVr/pdp6-native-opt-v1.

## KCC v66t oracle retirement and unsupported-cell review

Installed KCC 999fc1f; 132/132 six target-correct replacement cells
pass. Original source hashes and GCC profiles retained; 132 invalid
original KCC cells retired and old declaration-only port replaced by
one that actually calls abort. Five inactive codegen fixtures and
13 stale frozen-admission scripts removed (hash ledger retained).
Synthetic symbol oracle generated in host checker instead. Current
P1, ICE-only harness, 529 declarative codegen directives, inventory
and ownership checks pass. Preserve computed-goto original and old
port as inactive provenance. 176/176 portable replay: 124 of 128
previously excluded cells admitted; four native double padding-bit
assumptions stay excluded despite incidental passes. Remaining 1490
unsupported cells across 77 sources, all categorized in
PDP10-KCC-UNSUPPORTED-CURRENT-20261201-v66t.tsv. No new required C99
feature inferred from these exclusions. KCC active matrix 45194
(before additional conformance probes); no GCC profile changes.
Exact replay and retirement manifests retained. Evidence /home/theseus/tmp/kcc-c99-audit-v66u-20261201-v1.OmPrVr.

## KCC v66t UCN identifier identity (2026-12-01)

KCC 999fc1f: Annex D validation, equivalent short/long UCN spelling,
macro identity/paste/stringize, sparse long internal keys, reversible
external names, and execution-set __func__. Focused KCC 132/132,
GCC 132/220: original UCN identifier fixture 44 compile_fail;
new identifier identity fixture 44 compiler_ice (stray backslash and
undefined label diagnostics preceding genrtl_compound_stmt at
c-semantics.c:704). Three shared negatives pass both compilers.
New multi-unit KCC 22/22, GCC 0/44 compile_fail; split KCC 24/24,
2/2 downgraded stream rejections. Shared manifest v8 74 sources/4884
cells; final complete shared KCC replay 1628/1628, zero failures.
Exact records PDP10-C99-KCC-REPLAY-20261201-v66t.tsv,
PDP10-C99-UCN-IDENTIFIERS-20261201-v66t.tsv and
PDP10-C99-UCN-LINKAGE-20261201-v1.tsv. Guard 1630/1630, policy 282/282
and 673 rejected controls; phase 130/130, prior linkage/constraint/limit
gates pass. Text preprocessing roundtrip and C-SIX source identity pass.
Native five DXRs validate; KPARSE 65220 words incl BSS, nominal 316
words remaining before 64K. Native guest/peak RAM unverified. No GCC
source changes. Evidence $HOME/tmp/kcc-ucn-ident-v66t-20261201-v1.DnieZc.

## KCC v66s UCN literal conversion (2026-12-01)

KCC fb0641e: narrow UCN mapping by target byte width, wide code points,
shared syntax validation in lexer and #if. Focused KCC 176/176,
GCC 264/308; 44 GCC policy_fail for out-of-range UCN (warning,
not rejection; diagnostic present). Five new shared sources and one
KCC-specific execution mapping fixture. Shared manifest v7 70 sources,
4620 cells. Final KCC shared replay 1518/1540, exactly 22 identifier
UCN compile failures, no runtime failure/ICE/unexpected success.
Exact ledgers PDP10-C99-UCN-LITERALS-20261201-v66s.tsv and
PDP10-C99-KCC-REPLAY-20261201-v66s.tsv. Guard 1498/1498, policy 282/282
and 673 controls; 124 phase identities, both linkage suites 24/24,
180 constraint and 40 limit checks. UCN diagnostics/width mapping 40/40.
C-SIX source-format identity passes with explicit header include path.
Native DXRs 5/5 validate; native execution/peak RAM unverified.
Evidence $HOME/tmp/kcc-ucn-v66s-20261201-v1.0C0hc1.

## KCC v66r translation limits (2026-12-01)

KCC 9a8f4e8: 127 macro parameters, 63 conditional groups, full ABI call
argument collection; no silent 64-argument cutoff. Five focused shared
fixtures 330/330 (KCC 110, GCC 220); original 44 KCC failures resolved.
Three new shared sources, manifest v6 has 65 sources/4290 cells.
Final KCC replay 1386/1430: 44 compile_fail only (UCN identifier and
narrow UCN, 22 each). No ICE, runtime failure or unexpected success.
Exact evidence PDP10-C99-KCC-REPLAY-20261201-v66r.tsv and
PDP10-C99-LIMITS-20261201-v66r.tsv. Pre-final allocation-error-path-only
change guard 1322/1322; final policy 282/282, 673 negative controls;
phase identity 118/118, inline and identifier links 24/24 each,
constraint diagnostics 180/180, limit overflow cross 20/20 and hosted
integrated/KCPP 40/40. C-SIX gate passes. Five native DXRs validate;
native guest execution/peak RAM unverified. GCC implementation untouched.
Evidence: $HOME/tmp/kcc-limits-v66r-20261201-v1.3UsDVu.

## Installed KCC v66q checkpoint (2026-12-01)

KCC 8c89974 and matching DAS/DAS2 0be5de8 installed. All 81 staged
entries verified, 10 changed/new, 71 unchanged. Installed shared C99
replay exact match to PDP10-C99-KCC-REPLAY-20261201-v66q.tsv:
1276 pass, 88 compile_fail, zero status differences. Policy 282/282,
673 rejected controls; exact diagnostics 60/60; long identifier
multi-unit 22/22; DAS long identifier gate passes. No GCC source or
binary changes. Full matrix 44894 selected KCC cells remains to replay;
1630 unsupported KCC cells across 85 sources remain classified.
Historical six-source oracle retirement and stale-test purge are not
merged; preserve their prior observations until audited replacement.
Installation evidence and backup: /home/theseus/tmp/kcc-das-install-v66q-20261201-v1.MFvl6L.

## KCC C99 constraint repairs (2026-12-01, v66q)

KCC 8c89974 rejects VLA/void/function compound literals, restrict on
non-pointer and function-pointer types, and inline tag-only declarations.
Original 66 KCC failures resolved; 13 new shared sources add 286 KCC
and 572 GCC cells. Focused KCC 352/352; GCC 484/704. All 330 KCC
negative cells contain intended diagnostics, no ICE. GCC failures:
132 unexpected_compile_success (inline empty/local tag and typedef),
44 compiler_ice (multidimensional VLA compound literal, size_binop
at fold-const.c:1448), 44 compile_fail (valid typedef-restrict and VLA
pointer literal test). GCC sources untouched. Exact results in
PDP10-C99-CONSTRAINTS-20261201-v66q.tsv. Shared manifest v5 preserves
prior versions: 62 sources, 4092 cells. KCC full shared replay
1276/1364, 88 compile_fail only: c99-limit-arguments-v1.c,
c99-limit-nesting-v1.c, c99-ucn-identifier-v1.c, c99-ucn-narrow-v1.c
(22 each), no run failures or unexpected successes. Exact record
PDP10-C99-KCC-REPLAY-20261201-v66q.tsv. Guard 1212/1212, policy 282/282
plus 673 rejected controls; phase identity 108/108, inline and identifier
linkage 24/24 each. Diagnostic gate cross 60/60, hosted phase 180/180
using same source lists with host -O0, now registered in main phase gate.
Native 5/5 DXRs validate; KPARSE +152 words, other phases and BSS
unchanged. 73 staged files, no shared install; guest execution/peak RAM
unverified. Evidence $HOME/tmp/kcc-constraints-v66q-20261201-v1.kobAoE.

## KCC trigraph phase ordering (2026-12-01, v66p)

KCC 4ff4e0d separates source-decoded trigraph recognition, physical newline
splicing and lexer replay, including overlapping question marks and
include-at-EOF handling. Original 22 KCC compile failures now pass.
New shared ordering fixture adds 22 KCC/44 GCC cells; focused results
132/132 (KCC 44, GCC 88), exact historical delta in
PDP10-C99-TRIGRAPHS-20261201-v66p.tsv. Actual C-SIX converter matches
independent encoder (five fixtures), packed ASCII7 conversion and
roundtrip. ASCII/packed/C-SIX produce identical KPT and assembly;
mixed includes, C89/C99 EOF include, malformed escape rejection pass.
No raw decoder or C-SIX format change. Final KCC guard 860/860,
policy 282/282 plus 673 rejected controls, 106 phase identities,
24 inline and 24 identifier phase linkage executions; digraph and
_Pragma host checks pass. Shared manifest v4, 49 sources/3234 cells,
zero inventory or ownership errors. Native five DXRs validate;
KCC/KCPP +61 words, other phases unchanged. Native execution and peak
RAM unverified; 73 staged files, no shared installation. GCC untouched.
Evidence: $HOME/tmp/kcc-trigraph-v66p-20261201-v1.rtp30N.

## KCC strict address operator repair (2026-12-01, v66o)

KCC 0a01b21: strict &array/&function now uses standard semantics; restore
pointer type for address-valued array subscripts before constant folding,
including &a[0] and static &a[1]. Static packed byte-array bases use first
element rather than scalar byte coordinates. Original 22 base_vla KCC
failures resolved. New four shared tests add 88 KCC and 176 GCC cells.
Focused KCC 110/110; GCC 132/220. GCC base_vla 44 compile_fail as before;
new c99-address-array-function-v1.c 44 run_fail, __test_exit=5, from
local char row pointer difference or access. Root cause not established;
GCC implementation untouched. Static packed-array and both negative
constraints 66/66 each across compilers. Exact evidence:
PDP10-C99-ADDRESS-20261201-v66o.tsv. KCC guard 816/816, policy 282/282,
673 rejected controls; 100 main phase identities, 8 additional static
packed-array identities and 24 real executions, 24 inline and 24
identifier phase linkage executions. No inventory/ownership errors.
Shared manifest v3 (48 sources, 3168 cells); historical v1/v2 unchanged.
Native 5/5 DXR validation; KPARSE +21 words, KGEN +13, BSS unchanged.
Native execution/peak RAM unverified, 73 staged files, no shared install.
Local raw evidence: $HOME/tmp/kcc-array-address-v66o-20261201-v1.OpryS7.

## KCC 63-character identifier repair (2026-12-01, v66n)

KCC 3ff06bb on repaired DAS 0be5de8: 32 -> 64 character symbol storage,
unique long internal aliases, KIRL/KIRM and KPCODED28 transport.
Original 22 KCC identifier compile failures now pass. New shared
namespace test covers macros, tags, members, variables, labels,
functions, __func__ and 63-character external names. Both sources
132/132 across compilers, plus real separate-unit identifier links
66/66 (KCC 22, GCC 44). Existing ABI test updated from its obsolete
31-character truncation expectation. Phase identity 96/96, inline
24/24, identifier 24/24. Valid v66m short streams replay byte-identical;
old readers reject new formats and new reader rejects long records
under old headers and unterminated name. KCC strict overlength diagnostic
verified. Guard raw 727 pass/22 known compile_fail/1 run_fail missing
GCC executable during concurrent installation; exact retry passes,
728/750 after retry, only base_vla strict address-of-array remains.
Policy 282/282, 673 negative controls. Native DXRs 5/5 validate; actual
native RAM/execution unverified. Source/matrix historical evidence
preserved: dual manifest v1 unchanged, v2 adds one source (22 KCC/44 GCC
cells); exact new result manifests and raw evidence below. KCC active
matrix 44498, GCC 90235 as of this checkout. GCC sources untouched.
Shared install remains staged. Raw evidence:
$HOME/tmp/kcc-identifiers-v66n-20261201-v1.zAC7FX.

## DAS long identifier repair (2026-12-01, v1)

DAS 0be5de8: GCC emits the full distinct 63-character names; DAS formerly
truncated labels at 39. Match the 63-character DOBJ length field;
DASIR3 private phase records are now 19 words. No DOBJ/DXR wire change.
Focused exact replay: GCC 44/44 pass (44 former raw run_fail assembly
collisions fixed), KCC 0/22 unchanged compile_fail (source identifiers
truncated by KCC before assembly). Keep both compiler profiles active.
Concurrent GCC installation changed driver/cc1 fingerprints during
this work; all 44 original and replay GCC assembly artifacts are
byte-identical (PDP10-C99-DAS-ASSEMBLY-IDENTITY-20261201-v1.tsv).
Original shared baseline remains immutable; delta ledger
`manifests/PDP10-C99-DAS-LONG-IDENTIFIERS-20261201-v1.tsv`.
Independent long-name test covers full identity, spill, phase file/pipe,
63-character external link, 12 rejection cases and two invalid streams.
Mocked native symbol storage, existing fast/stream/phase/DOBJ suites,
WORD36 and BYTE expression guards pass. KCC policy 282/282, 673 negative
controls. Inventory/ownership clean. No compiler source changes.
Native DAS1/2 build and DXR validation pass but resident size gates fail:
DAS1 process 16727 vs 16635 baseline; DAS2 15122 vs 15050. Shared
installation remains staged only, no guest acceptance. Evidence:
$HOME/tmp/das-long-identifiers-20261201-v1.sFyY9h.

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
See pdp10-doc/TOOLCHAIN/KCC-RUNTIME-AND-LINKAGE.MD#standalone-console.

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
