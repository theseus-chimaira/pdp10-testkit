# PDP-10 testkit — outstanding work

## Current inventory and ownership blockers (2026-12-15)

The list-only runner selects 136834 SIMH and 243473 all-backend cells.
There are 2739 compiler-matrix sources and 1415 special registrations
(410 enabled, 1005 manual). Counts are selection, not execution.

Restore the existing ownership contracts before declaring a clean
inventory. Fresh audit results: 0 unowned sources (inventory PASS), 102 unowned/
unconnected scripts (204 diagnostics). The cross-repository boundary
audit now passes with zero problems. The manual-root contract still needs review:
1005 manual registrations, 52 reviewed roots, 954 additions and one removed
root; the common rows have identical order. Both dispatcher tests reject
this mismatch. Do not blanket approve the historical campaign roots or
weaken aggregate dispatch. The live prefix additionally lacks the canonical
KCC freestanding libp10c.a; a matched private prefix reaches the contract
check. See README.md for the canonical entry points.
P10PERF: 51 manual registrations remain. The corrected DSKFA extraction
and uniform finite-loop results are unchanged. Thirteen independent
KS10 module/schedule tests use descriptive names; twelve share the
Icarus build/execution library without changing their RTL benches.
The bus/local paging variants share one explicit-model runner;
translation and MOS paging retain their own regressions. All thirteen
module/schedule tests pass before and after refactoring; all twelve
SystemVerilog benches are byte-identical. Eleven fresh NICOND loops
and the prefetch trace oracle pass. All 21 paging runs pass on freshly
prepared matching RTL with system Verilator. Current ownership and
boundary audits are unchanged. The last six KS10 roots (TIMEX interrupt/ITRCLK, trace comparison,
write strobe, batch and diagnostic-class observer) are canonical.
Both fresh timer summaries match historical results; the current
batch and class observer were rebuilt and passed.
One original 1000-ms MOVEI TIMEX/ITRCLK run was already qualified on
the separate abort-admission model (see pdp10-doc TIMEX); all-case
coverage and physical calibration are not established. Respect the
operator's freeze on further KS10 calibration.

KA10/KI10: 14 canonical roots (six KA10, five KI10, one combined
native-forms, two reference). All 72 guests pass before/after; original
assembly and assertion ASTs unchanged. Twelve clients share JS setup
and report reading. Current staged source runner/analyzer and CPU roots;
no live deployment. PDP-6 aggregate, calibration, arithmetic and stack, and KL10 class
observer roots are now canonical and passed with newly built backends.
The shared test-p10run-backends.py passed all 88 checks before and
after its rename; its existing reviewed root migrated one-to-one.
Remaining versioned P10PERF roots: coverage audit and both source
inventories (GCC consumers require coordination).

Host harness consolidation: eight enabled roots and the delegated
compare-pdp6-profiles.py now use canonical names. All eight pass
before/after and via run-id, including 17 KCC policy checks and 534
codegen directives. Shared opcode reporter and compiler policy modules
remain unchanged while GCC work uses them. The actual independent tools suite now passes 8/8 on a clean committed
DAIMOS-tools snapshot; canonical roots, current P10OBJOPT names and
shared prepare.sh. DOBJ oracle corrected for the current 1024-word DXR
stack header, absolute AC0 versus relocated TEXT writes and MRES-only
LH18 packaging. Both original negative intents are retained. CSIX host
oracle builds directly from DAIMOS and passes. Install/uninstall
preserves separately owned CSIX and removes obsolete p10super.
Four UTF-9 host/runtime roots now require explicit external prerequisites
and manual selection; all assertions retained. Missing prerequisite
refusal verified, actual external implementation not available. No
new manual-root review approval. Restored three missing diagnostic
originals byte-for-byte from pre-retirement Git revision ec579100^;
all four SHA256-pinned rows unchanged except the original paths.
Canonical diagnostic suite passes five real compiler probes.
Continue independent non-GCC families; shared GCC modules unchanged.


AAP direct hardware roots: six unversioned entries, six C fixtures
byte-identical, four share aap-direct-testlib.sh. Complete before/after
output identical except the renamed APR layout PASS label. Direct
instruction reference 364 probes and registry dispatch PASS. The
separate batch regression failure is resolved: the 34 canonical
roots retain all 2900 independently generated cases and use explicit
C99, aap-batch-probe.c and aap_batch_testlib.py. The native batch
loader and direct APR callback provide actual HALT, result words,
PC sequence and IT0/ET0A milestones; the existing tick parser is
unchanged. All old and new oracles pass on the same actual records,
including identical interval totals. All 36 renamed registrations
retain their enable flags/timeouts; the two additional roots are
instrumentation (20 cases/60 executions PASS) and exact-form registry
attribution (PASS). Static coverage labels unchanged at 177; both
DAIMOS-testkit coverage consumers PASS with the canonical tool path.
BLT overlap run-id PASS 100/100. Original 4087 lines become 1900
including shared Python and C support (53.5% smaller). No restored
production trace or weakened assertion. Remaining older individual
console trace consumers require separate audit. No GCC source or
concurrent OVLPACK changes.

Resolved 16 relocated path mismatches, the exact RUN ABI rename in the
transferred DAS fixture and four registered native DLINK inputs. Original
transfer hashes and ownership rules are unchanged. Four checkpoint-only
KCC resume scripts and all nine DLINK checkpoint replay variants were
retired; two native KCC host checks were registered after execution.
The current native DLINK test preserves all four capacity assertions
and the exact KCPP comparison against canonical DXR. Six further native checkpoint/superseded scripts were
retired; four canonical native transition/probe paths are owned by the
explicit OS Make targets. Actual transition status is recorded in
daimos-testkit/TODO.MD; no full native self-host result is claimed. Two selfhost runners and
the paired KGEN replay/media helpers have been consolidated; the
shared assignment-recovery helper and six callers use canonical paths.
Both recovery modes passed host argument-vector/configuration
comparison. Four additional native KCC diagnostics now use canonical
paths and explicit OS Make targets. The native KPT error-handling
test passed nine probes on a fresh isolated 256K PDP-6 guest, including
the retained truncated-stream fixture and orderly HALT; D6FS CLEAN.
The other three diagnostics were checked on the host only. The current
native DLINK capacity test passed 14 guest probes and exact host/native
artifact comparisons; no full native self-host result is claimed.
Fixture integrity and raw-p10run ownership pass. The raw caller
ledger correction is limited to the reviewed byte-identical CRT
rename; all four GCC optimization profiles passed using the
qualified private compiler-runtime prefix. These categories may overlap.

Resolve canonical rename mappings against actual source history,
current registry and retained assertions. Distinguish active tests
from obsolete campaign tools and historical evidence. Do not blanket
register historical scripts or rebaseline changed fixtures without
review. The p10-ash-boundaries.s, p10-ash-trap.s and
refs/asm-minimal/range-driver.py inputs now have registered owners
(arithmetic-shifts and asm-minimal). All ten ASH configurations
pass with explicit corrected private emulator candidates, but only
two with installed emulators. Resolve emulator defects through the
owning sources and qualified deployment, not by weakening the tests.
The range suite passes all nine native executions.

Restored 21 companion-source ownership mappings to existing registered
manual roots. Two of these belong to the separate-unit alias-storage
driver, which passed its original eight native71 PDP-6 SIMH/AAP cells.
The other 19 mappings identify existing consumers; their historical
version-pinned campaigns were not replayed. Restored eleven standalone
C sources to the current GCC PDP-6 native/base semantic matrix:
all 176 cells PASS (four optimization levels, SIMH and AAP).
All source bytes and assertions are unchanged. Matched private runtime
prefix used; live installation unchanged.

Restored fourteen further companion-source mappings through the registered
manual suites native-pointer-wrap and native-frame-address. The pointer suite
reuses the existing independent typed-wrap oracle and guest runner, with the
original fixed/runtime selector domains and symbolic cases, including extreme
signed indices and relocated symbols. Four byte-identical early symbolic
fixtures are checked for equality and compiled once. All 160 actual guest
executions passed (80 per integer ABI), with 34272 pointer checks.

The frame suite preserves all five original sources and their assertions.
It compiles all 40 source/profile cells (base/PDP-6, native71/raw72, O2/Os),
checks frame-lowering reachability, and reuses an execution only when the
three explicitly equivalent source variants emit the same assembly after
normalizing their known symbol names and removing annotation comments.
All 40 cells passed, with 48 actual guest executions and 16 reused cells.

The first pointer replay on the previous private prefix passed all 80 native71
executions, but raw72 stopped before guest execution: the old p10run binary
looked for freestanding/libp10c-v2.a. The current source already selects
freestanding/libp10c.a and canonical backend names. Rebuilt p10run and the
AAP batch adapter from current owning sources into a separate private matched
prefix. All 104 raw72 and 104 native71 guest reports in the two completed suites
show successful termination; raw72 reports select the canonical archive.
Live installation unchanged. No obsolete archive aliases were introduced.

The four remaining C sources are now owned by the registered manual
native-physical-access suite. All 32 profiles PASS (64 actual guest
executions, 4800 marked intervals, 14464 physical requests on the AAP
model). The existing V202 pulse observer is reused with canonical
source filenames; original C fixtures and ordered access requirements
are unchanged. Crossword and wide-bitfield accessor bodies are compared
against the corresponding ordinary fixtures compiled with the same
compiler/profile. The wide trace oracle is extracted from the original
V1467 comparison report verified against its retained V1470 manifest,
not derived from the compiler under test. The first replay passed 28/32;
the halfword fixture defines __test_exit itself, so the common guest
helper was extended to select the original support/crt0.s for that
fixture. Full repeat 32/32 PASS. No compiler or installation change.
Inventory now PASS: 2739 matrix sources, 142 companion sources,
1423 special registrations, zero unowned sources.
Retired 158 revision-bound campaign scripts, preserving original Git
identities and existing manifests: 19 frame/symbolic Native9 comparisons
with current registered coverage, twelve G462 comparisons pinned to
historical legacy/nofold DAS binaries, 45 historical G462 compiler
comparisons, 18 H1024 production object-identity comparisons, ten
changed-object requalification runners tied to historical reports and
runtime archives, 35 frozen GCC/KCC textual assembly inventories, and
19 Short-EA nofold experiments bound to V979 controls. All 158 original
byte streams are recoverable from Git with SHA256 identities recorded
in manifests/retired-campaign-scripts.tsv. The campaign results are
historical evidence, not replacements for current qualification gates.
No registered Phase-G/H root, test fixture, shared helper or matrix
entry removed. Inventory, raw p10run ownership and fixture integrity
remain PASS; 1815 scripts inspected.

Subsequent retirement: 23 historical physical-access comparisons,
three runtime selector replays and fourteen paired-division drivers.
The existing V202/V203/V206 observer and native-physical-access roots
remain intact; historical comparisons are not fresh qualification.
The selector source and original domain are retained by
native-pointer-wrap. Recovered three distinct generated paired-division
C bodies and two independent unsigned vector tables from hash-bound
historical report artifacts. Signed fixture 62 vectors, original
unsigned fixture 110, extended constant-divisor fixture 121.
The only C changes are the two included header names. The registered
native-paired-division suite reuses the typed-wrap guest helper;
all 96 actual guest executions PASS (48 source/profile cells,
base/PDP-6, native71/raw72, O0/O1/O2/Os, SIMH/AAP). Historical
instruction-count comparisons remain evidence, not current
performance qualification. Provenance: refs/paired-division/.

The retirement ledger now contains 198 scripts, all byte-recoverable
from Git. Current inventory PASS: 2739 matrix sources, 145 companions,
1424 special registrations. Fixture integrity PASS 1776 scripts,
375 quoted includes in the matrix audit; both recovered companion
headers additionally verified against their original hashes and
executed by the suite. Raw p10run ownership PASS 85/85.

Subsequent arithmetic consolidation: retired three modular multiplication
and nine narrow-slot campaign scripts after qualifying the registered
manual native-modular-multiply and native-narrow-slot suites. The
existing 459-check multiplication fixture is byte-identical to its
historical generated source; reuse it from the matrix. The distinct
612-check shift/subtract source is recovered byte-identically from
the hash-bound original report artifact. Both original lowering
patterns reached; 48/48 actual guest executions PASS (24480 product
checks, original profile domains). Narrow-slot compiles the existing
matrix source and extracts all three original address functions.
The independent typed-wrap oracle checks 720 raw-pointer cases per
profile, including the full signed count boundary set; 32/32 actual
guest executions PASS (23040 pointer checks). Both suites reuse the
matched private prefix and existing guest helper. Historical defective
compiler negative controls and performance comparisons remain evidence,
not new qualification. Provenance: refs/modular-multiply/.

Subsequent truncation consolidation: all four historical replay drivers
used the byte-identical current matrix fixture. The registered manual
native-truncation suite retains base/PDP-6, native71/raw72, O1/O2/Os,
SIMH/AAP. All 24 guest executions PASS. Historical compiler pair
results remain evidence; provenance refs/truncation/.

StoreHI length harness repair: the old numeric recognition codes
78/79/80 no longer identify the same GCC patterns (current 86/87/88).
The previous harness returned success even with all 720 cases
rejected. Current execution matches the stable pattern names
*sloadhi_1, *sloadhi_2 and storehi and fails on rejects or an incomplete
case extent. Original numeric case classifications and historical
script-generation mode retained. Current O2 and Os length checks:
720 cases each, no rejects or deviations.

Registered native-storehi reuses the original V680 length and V681
register/memory/stack/negative-control oracles and V202 physical
observer, using the canonical private toolchain. The dispatcher
replayed both length profiles and all 116 functional cells: 232
positive and 24 negative guest executions, 3136 positive checks,
608 marked logical-access intervals, 9808 observed requests.
All 256 guest HALT reports and both expected result words checked;
the explicit HALT guard was added to the suite after this report
inspection. Original V680/V681 helpers now have actual registered
owners. Nine revision-paired bitstream/timing drivers retired.
Historical timings remain evidence, not newly qualified performance.
The current length probe requires GDB and debug symbols in cc1.

Subsequent measurement campaign retirement: 91 historical staged GCC
candidate comparisons against the frozen V591 corpus and four frozen
GCC/KCC comparisons were retired. Each is tracked, byte-identical to
Git and bound to its retained historical manifests. The scoped script
family search found no live consumers. The registered V588/V589/V591
measurement/audit roots, compiler matrix and registries are unchanged
by hash. Current independent KCC comparison and absolute size,
timing, peak-stack, semantic and applicable physical-access
qualification remain open where previously required. Historical
measurement results are not fresh qualification.

Current retirement ledger: 318 byte-recoverable scripts. Inventory
PASS 2739 matrix sources, 146 companions, 1428 special registrations;
fixture integrity PASS 1660 scripts, 375 matrix quoted includes;
raw p10run ownership PASS 85/85.

Retired five additional revision-bound G changed-cell replay scripts
with exact original Git and manifest hashes, leaving the registered
runtime compatibility and Phase H measurement roots unchanged.
The retirement ledger now contains 323 scripts. Remaining 102 unowned
scripts require individual scope and dependency review. Prior literal-reference
classification is not sufficient proof of retirement: check dynamic
references, historical identities and actual test scope. No blanket
registration or new verifier. Current boundary findings are 30 native
KCC files; four one-off recovery scripts were retired in daimos-testkit.
Fixture integrity now covers 1655 scripts; the matrix and all registration
counts are unchanged.

## Historical inventory checkpoint (2026-12-01)

Retired historical-only tests,
superseded scripts and archive evidence replayers are removed.
The current compiler matrix has 2672 sources, 136282 SIMH cells,
242361 all-backend cells, and 437 special registrations. Fifty-seven
compile-only regressions now belong to codegen; computed-goto runtime
assertions have a real main entry point. The full current sweep remains
open. Dated counts and historical tasks below describe earlier states;
retired original tests and old version-paired runners are not a
current execution queue. See the current TOOLCHAIN documentation in
pdp10-doc for cleanup and verification details.


**KCC v66u current checkpoint (2026-12-01):** Shared strict C99 replay
1892/1892, 86 sources and 5676 two-compiler cells registered. All 55
still-active v66g failures pass; 132 invalid originals have verified
replacement oracles. The stale-oracle cleanup and classification of
1490 remaining unsupported KCC cells are complete. A fresh complete
45,458-cell KCC matrix replay remains open. See errors.md and the
versioned result/scope manifests. Do not equate the green shared
suite with exhaustive ISO C99 or native self-host conformance.

**Historical 2026-12-01 inventory and ownership repair:** Inventory,
upstream consolidation, script ownership, cross-repository boundary and
both dispatcher audits pass. The 133-file standalone phase transfer
preserves all C/ASM/header fixture bytes; 48 version-specific roots are
manual exact-ID selections. KIR v65b was replayed against f2b7c10 and
26471a9; other historic phase roots were syntax- and ownership-checked,
not replayed. The full v66g KCC matrix is now complete (42,998 cells); v66h
resolves 55 original failures and verifies ports for all 132 residual
original cases. A fresh v66h sweep and native 64K execution remain
separate work. See errors.md for exact classifications. The current scope and ownership ledgers are
versioned; frozen historical manifests are retained.

**Freestanding C99 portable scope replay (v66i):** 378 original KCC
cells reactivated, four native double negation cells added. Matrix now
43,490 KCC cells and 1,630 unsupported cells. The 24 GNU-only conversion
wrappers and four native sign-copy-only cells remain excluded. Further
review of remaining unsupported portable obligations and the separate
stale-test purge are outstanding. See the exact replay manifest and
pdp10-doc/TOOLCHAIN/KCC-FREESTANDING-C99-20261201-V1.MD.

**Shared C99 conformance (2026-12-01):** 43 active sources, 2838
matrix cells plus 66 separate-unit profiles, both compilers in strict
freestanding C99. New compiler/assembler failures are recorded in
errors.md and the exact C99 result manifests. DAS identifier collision is repaired in the staged DASIR3 pair. KCC 63-character identity now passes all shared identifier and multi-unit tests.
Continue KCC strict C99 semantic/constraint repairs and UCN/translation
limits. GCC implementation work, including the pragma ICE, is deferred. Keep both compiler columns
active for every shared obligation; inventory checks enforce this.
Add new shared semantic/negative tests for each subsequent feature.
The selected translation-limit cases are not exhaustive.

**Active extended-address work (v56):** see
`TODO-EXTENDED-ADDRESSING-v56.md`. GCC and KCC C toolchains only;
shared host tool prerequisites as needed, no DAIMOS implementation.
C++ acceptance is explicitly out of scope. The local-address backlog
is preserved separately.

**2026-11-24 v55c/v55d:** GCC master `8a214a9` preserves typed C
pointer differences until RTL expansion, evaluates each operand once,
and computes native local nine-bit/halfword distances directly. The
invalid raw-pointer compensation and late peephole are removed;
physical global first-byte extraction and frontend tree-code build
dependencies are corrected. All 99 selected historical runtime cells
recover; the new regression changes 44 compiler ICEs on v54b into 44
passes on v55c. Related replay: 300 pass, 36 compile-only, 44 known
switch failures; all 844 cumulative guards pass. Remaining:
**2124 historical runtime cells across 80 sources**. Next investigate
`base_switch_byteptr_live.c` (44 failures), where dynamic record-array
member indexing loses the enclosing record displacement. Resume from
`manifests/PDP10-V28-GCC-RUNTIME-REMAINING-20261124-v55d.tsv`.
The 44 repaired cross-word images grow by 163 aggregate words; the
844 previously correct guard images grow by 115 aggregate words.
Full sweep, extended addressing, C++ acceptance, calibrated speed/native
RAM and production installation remain outstanding.

**2026-11-24 v54b/v54c:** All 20 GCC repair commits consolidated into
master e64cb87; obsolete local and remote repair refs removed, with
their exact tips recorded in the consolidation manifest. Master
6716c5b then fixes native word-stride record array scalar references:
88/88 historical cells, 44/44 new regressions and 394/394 cumulative
guards pass. All 88 corrected object images are smaller. Testkit
0f73d90 independently corrects two plain-char signedness oracles;
88/88 pass on unchanged v53b (not compiler repairs). Remaining:
**2223 historical runtime cells across 85 sources**. The two cross-word
pre/postincrement and switch byte-pointer tests still fail 88/88 on
v54b; investigate pointer difference lowering and integer reassociation
before further aggregate work. Resume with
`manifests/PDP10-V28-GCC-RUNTIME-REMAINING-20261124-v54c.tsv`.
Full sweep, extended addressing, calibrated speed/native RAM and
production installation remain outstanding.

**2026-11-24 v53b:** GCC reviews `fcad43e` and `e64cb87` correct
aligned memcpy/memset lowering and eliminate redundant native-word
pointer conversions. Both candidates pass all 66 historical failures,
44 new regression cells and 208 guards. Remaining: **2399 historical
runtime cells across 89 sources**. Resume from
`manifests/PDP10-V28-GCC-RUNTIME-REMAINING-20261124-v53b.tsv`.
All 66 repaired object images shrink from v53a to v53b. PDP-6 memcpy
timing remains unresolved: repeated identical-image measurements vary
widely; do not infer calibrated performance. Next replay byte-pointer,
subword ABI and packed-aggregate cohorts on the cumulative candidate.
Full sweep, extended-address acceptance, native RAM and installation
remain outstanding.

**2026-11-24 v52b:** GCC review `ea38970` (based on v51d `e7cf4fa`)
flushes the last buffered word of independent constant-pool objects.
16/16 formerly failing fixed-string initializer cells now pass; guards:
164 semantic PASS, 36 compile-only, zero failures. Fresh v51d memory
replay: 39/121 PASS, 82 runtime failures. Exact historical reconciliation
recovers 55 distinct cells (12 strcmp, 27 libc, 16 fixed initializer),
leaving **2465 historical runtime cells across 91 sources**. Resume from
`manifests/PDP10-V28-GCC-RUNTIME-REMAINING-20261124-v52b.tsv`.
Next: 66 reproducible aligned memset/memcpy cells; partial-word lowering
uses inconsistent byte/word addresses. Review all remaining cells on
the cumulative candidate, especially ABI, volatile packed references,
extended addressing, stack costs and previous guards. No master merge,
installation, full sweep or native memory measurements.

**2026-11-24 v51d:** Historical GCC exact-type cohort closed on review
e7cf4fa: 88 packed-record cells recovered in v48g, final 44 in v51d.
132/132 targeted cells and 265/265 cumulative guards pass. The exact
remaining manifest v51d is empty. The separate 2520 historical runtime
cells remain; resume the v46 memory/string investigation.
New shared exact32 pointer regression fails at its first static packed
pointer assertion on all 22 KCC profiles, on both installed v43 and
review v49b; do not count this as an optimization regression.
All 132 GCC speed cells measured: 33/33 each for O1/O0, Os/O0 speed,
Os/O0 size, O2/O1; 12/33 O2/Os pass and 21 fail. Parallel historical
audit v5: 1360 measurements, 212 distinct O2 regression configurations.
Investigate on the current compiler, prioritizing RAM and speed.
No full sweep, merge, installation or native RAM measurement.

**2026-11-24 v47a:** Close 44 void-pointer runtime cells on review
eef83fe. Remaining 132 exact-type cells:
`manifests/PDP10-V28-GCC-EXACT-TYPE-RUNTIME-REMAINING-20261124-v47a.tsv`.
Prioritize mixed packed-record pointer layout and cross-word fields.
Defer the v46 memory/string cohort. No GCC installation or full sweep.

**2026-11-24 v45b:** All 30 historical floating conversion cells
recovered on review 5c89d46; 44 new and 76 existing guards pass.
16 packed-complex cells still fail and belong to aggregate work.
Staged backlog 2696. Cumulative acceptance and installation pending.

**2026-11-24 v44b:** 108 historical GCC cells recovered in
v44/v44b, staged backlog 2726. Remaining exact-type cells 176.
Continue smaller floating-point and complex groups, then other
subsystems. Review f11b292 is not merged or installed; cumulative
acceptance remains pending. Weak-symbol semantics remain unsupported.

**2026-11-24 v43:** Historical KCC six-cell backlog closed by
installed b57fa3e; 169 staged guards and seven compatibility scripts
passed. Remaining KCC work is native-phase verification and RAM
measurement, not those six historical failures. No full sweep.

**2026-11-24 v42a:** 132 further historical cells recovered.
544/544 selected historical cells pass. Remaining 308 cells:
`manifests/PDP10-V28-GCC-EXACT-TYPE-RUNTIME-REMAINING-20261124-v42a.tsv`.
Continue pointer postincrement, scalar selectors and stack arguments.
Review d30e21b not installed. Separate earlier 2614 runtime failures
remain untouched.

**2026-11-24 v42:** 88 more historical packed-pointer runtime cells
recovered; 412/412 historical acceptance and 44/44 packed-slice PASS.
440 remain in `manifests/PDP10-V28-GCC-EXACT-TYPE-RUNTIME-REMAINING-20261124-v42.tsv`.
Follow-on v42a candidate d30e21b has promising probes; acceptance
pending. No compiler installation or full sweep.

**2026-11-24 v41b:** Recover 176 packed aggregate runtime cells.
324/324 historical acceptance cells pass, 44/44 new packed-copy
regression cells pass, and 32/32 existing pointer guards pass.
Continue from `manifests/PDP10-V28-GCC-EXACT-TYPE-RUNTIME-REMAINING-20261124-v41b.tsv`
(528 cells). Fix indirect packed pointer addressing and exact-width
conversions next. Review branch d4867fe not installed. Diagnostic
branch 61b50b5 improves constant array stores but has no complete
new PASS. Original 2614 GCC runtime failures remain separate.

**2026-11-24 v40a:** Exact GCC 852-cell staged replay completed:
148 PASS, 704 runtime assertion failures. No remaining ICEs in this
cohort on the review build; all 165 former ICEs now fail at runtime.
Resume from `manifests/PDP10-V28-GCC-EXACT-TYPE-RUNTIME-REMAINING-20261124-v40a.tsv`.
GCC review branch repair/packed-ice-v40a (71d4100) is not installed
or merged. Fix packed aggregate semantics, pointer arithmetic and
narrow conversions before accepting the compiler. Existing 2614
historical GCC runtime cells remain separate. Pending KCC v38 untouched.

**2026-11-24 v39b:** Replace KCC-only spellings in the 20 affected
ported sources with `pdp10-types.h`. The 852 GCC compile-failure cells
now split into 687 successful compilations (runtime replay pending)
and 165 actual GCC ICEs. Prioritize packed aggregate ICEs in
`manifests/PDP10-V28-GCC-REMAINING-COMPILE-20261124-v39b.tsv`.
426/426 matching KCC cells compile. Do not treat compilation as
semantic PASS. The independent v38 KCC work is not included here.

**2026-11-24 v37d:** Six historical KCC runtime failures remain (enum
bit-field policy, Karatsuba union arithmetic, prime interval step budget).
97/103 installed historical cells and 66/66 new regression cells passed.
Resume from `manifests/PDP10-V28-KCC-REMAINING-20261124-v37d.tsv`.
Zero historical compile/link failures; GCC deferred.

**2026-11-24 v36c:** Remaining KCC cohort: 103 runtime failures,
zero compilation and linker failures. The two literal sources passed
44/44 installed cells. The new regression passed 22/22 KCC profiles;
GCC is pending, not excluded. Continue from
`manifests/PDP10-V28-KCC-REMAINING-20261124-v36c.tsv` only.
GNU empty structures remain intentionally unsupported in KCC (22 cells).
GCC work remains deferred. No full sweep performed.

**2026-11-24 v35b:** Universally target-inapplicable semantic tests
are removed rather than retained as all-unsupported rows. The only
such row, `960405-1.c`, is retired; its exact bytes remain a diagnostic
fixture owned by the existing KCC overflow check. Do not retire tests
for missing compiler implementations or partially supported targets.

**2026-11-24 v35a:** Exclude `960405-1.c` from semantic scheduling on
all native target profiles (66 historical failures, not passes).
Retain its existing KCC overflow diagnostic validation and the full
PDP-10 addressing regression `20020527-1.c` as separate coverage.
Filter the v35a exclusion manifest out of future exact v28 replays;
the runner intentionally rejects inactive cells in explicit cell lists.

**2026-11-24 v33:** The four historical CPP tests with diagnostic-only
`puts` calls now report the failed source line through `main`'s return
value. All assertions are preserved, and the ownership audit pins the
exact diagnostic transformation against the unchanged upstream sources.
The 20 historical link-failing cells passed strict installed v34
verification after the KCC argument hideset repair. No emulator or
console backend and no `puts` implementation are needed for these
tests. Genuine console tests remain separate. No sweep was started.

**2026-11-24 KCC v32:** The Unix-hosted compiler's `static inline`
reachability and function-address comparison bug is repaired:
the four historical `20011115-1.c` link errors now pass. The staged
strict 216-cell suite and extra 22-cell branch/label regression pass.
The exact historical 34-cell KCC linker set has 30 PASS and four
`puts` link failures (the latter require a real hosted console and
must not be stubbed out). Native DAIMOS KGEN still needs an equivalent
disk-based deferred-assembly emission path compatible with its file
services; the Unix `tmpfile()` implementation is intentionally
host-only. The preexisting 22-cell GNU extended-assembly constraint
syntax rejection remains separate language feature work. See
`history/PDP10-KCC-STATIC-INLINE-REACHABILITY-20261124-v32.md`.

**2026-11-24 KCC v30/v31 installed:** Macro-rescan and real
function-local `alloca` have been repaired and independently verified:
118/118 fresh KCC strict acceptance cells PASS on the installed compiler.
In the exact 34 original KCC link-failing cells, 26 now pass and eight
remain `link_fail`. The four 20011115-1.c cells need a correct
reachability-aware `static inline` function emission policy; avoiding
the comparison alone leaves an actual unresolved relocation. The four
macro1.c `puts` cells require real console I/O, not a bare-metal
placeholder. A new KCC-specific macro regression also returns 7 in
33 GCC O1/O2/Os profiles; triage that GCC byte-string case separately,
without changing its assertions. See
`history/PDP10-KCC-LINKER-MACRO-ALLOCA-20261124-v31.md`.

**2026-11-24 v29 linker triage before the full sweep:** All 50
historical v28 link-failing cells were independently rerun (50/50
`link_fail`, 0 PASS/ICE/timeout; no old-green skips). The exact
selection and original-symbol breakdown are preserved in the v29
manifest and history report. Follow-up compiler defects are KCC
macro rescan/hideset (4 cells), KCC unused static-inline emission
(4 cells), and KCC real `alloca`/dynamic stack semantics (22 cells).
The remaining 20 GCC/KCC `puts` cells require an actual console
runtime, intentionally absent from the bare-machine compiler stdlib;
do not add silent hosted libc or a fake I/O stub. This is a completed
error census, NOT a claim that the 50 links now succeed. See
`history/PDP10-V28-KNOWN-LINK-FAILURE-TRIAGE-20261124-v29.md`.

Current ownership and registration baseline (2026-11-21, after
ICE-focused all-test integration): **2,358 compiler matrix sources**,
**413 special entries**, and **593 owned script paths**.
The authoritative counts come from `COMPILER_MATRIX.tsv`,
`SPECIAL_TESTS.tsv`, and their registered audits. Checked milestones below
are dated historical records, not current inventory totals. The
current architecture and runner policy are documented in `README.md`;
this file tracks the remaining execution gate. See
`history/TESTKIT-SCOPE-MIGRATION-20261119-v4.md` for the historical split.

**Live P1 construction ledger:** 56 covered, zero partial, **11
blocked** across 67 historical deferred identities; frozen batches
48 covered, 11 blocked.

- [ ] Execute the full restartable 123,576-cell CPU/compiler/opt
  matrix in ICE-only mode; do not treat its known non-ICE failures
  as testkit integration blockers, and do not classify missing or
  incomplete source cells as compiler success. Preserve separate
  KL10 MACRO-10 original assembly observations. Restart from the
  existing per-cell checkpoints when available; retain raw failure
  records and the real GCC O0 `991228-1.c` ICE as a blocking result.

Recent original-source/companion integrations are `930513-1.c`,
`struct-ret-1.c`, `980605-1.c` (six exact-sized
stack/frame guest PASS) and `920501-8.c` (six substantive companion
`run_fail` at the real sprintf `%f` contract), and `960521-1.c`
(six bounded shifted-array guest PASS; original remains a real malloc
timeout), `990628-1.c` (six real `memset`/record-copy PASS,
original allocator-dependent timeouts retained), and `941014-2.c`
(three real compiler-oracle PASS, three GCC optimized `run_fail`,
original compiler-only `malloc`/`printf` unresolved), and `920810-1.c`
(six real compiler-library `memcpy`/`memset` guest PASS, original
`malloc` link failures preserved), and `20020406-1.c` (six genuine
native recursive input/output-slot swapping guest PASS, original
hosted `malloc` unresolved), and `980707-1.c` (native token-pointer
scanner 3 PASS/3 GCC opt `run_fail`, independent real `strcpy` literal
oracle 3 PASS/3 GCC opt `run_fail`, original `ctype.h`/`isspace`
missing), and `va-arg-21.c` (four native GCC PASS, two native KCC
`run_fail` at `va_end(**ap_ptr++)` side-effect ID 4, original
`malloc`/`vprintf` link failures preserved). The native KCC
`va_end` header-side-effect failure has since been fixed in KCC
commit `5fa3510` and verified on the installed PDP-6 toolchain:
six va_end guest PASS plus two KCC variadic ABI PASS. See live v26
P1 and the new `PDP10-KCC-VAEND-HEADER-REPAIR-20261120-v1.md`.
The owning GCC 3.2 builtins string9 representation bug was also
corrected: 12 post-repair native GCC PDP-6 guest PASS, four genuine
prior GCC `run_fail` ID 1 on a new constant-string test, and two
separate KCC `run_fail` ID 6 for octal `\400` retained. Live P1
resolution is now v27. See
`history/PDP10-GCC-STRING9-FOLD-REPAIR-20261120-v1.md`.
The noreturn `__builtin_abort` linkage and original hosted `printf`
dependency remain open. The old duplicate-global `vsprintf` failure
under generic libc is explained by competing formatter providers
(not a proved linker implementation bug). The hosted `printf`/GCC
variadic ABI still needs a correct compiler-library provider.
No full sweep has run.

**Compiler-owned standard library policy (active normal matrix):**
`run-tests.py` now uses the installed per-compiler `libp10c-v2.a`,
not the generic `$PDP10_PREFIX/lib/libc.a`. The versioned runtime
prefix and archive-hash checkpoint field prevent a previous hosted
libc PASS from silently becoming a compiler-library PASS. Two
bounded record-copy tests pass with real compiler `memset`, while
six original KCC/GCC PDP-6 cells correctly link-fail on compiler-
library-absent `malloc`, `isspace` or hosted `printf`. All eight
outcomes and 28 artifacts are SHA256-pinned with 19 host negative
controls. The old provider-dependent timeouts/duplicate-global links
remain historical. See
`history/PDP10-COMPILER-STDLIB-RUNTIME-20261120-v1.md`.

- [ ] Investigate KCC native PDP-6 9-bit string escape truncation:
  both noopt/opt FAIL the new constant-string compiler test at
  `fail_id=6`, `strlen("\\400x") == 2`. KCC emits the leading
  `\\400` as literal byte zero, causing early termination. Correct
  the owning KCC lexer/string emitter rather than changing or
  masking the shared semantic test. Preserve native guest reports.

**Current compiler ICE checkpoint:** All nine historically recorded
native PDP-6 compiler ICE/signal cells (six GCC, three KCC) were
reproduced in fresh targeted codegen executions. Five GCC profiles
report `instantiate_virtual_regs_1`, one GCC `cc1` segfaults, and
the three KCC profiles show two internal diagnostics plus a silent
SIGSEGV on `line4.c` independently confirmed as signal -11.
The source/profile/log/status evidence is SHA256-pinned and guarded by
ten negative controls. These compiler defects have highest repair
priority but no compiler repository was changed. See
`history/PDP10-COMPILER-ICE-CURRENT-20261120-v1.md`.

**Priority decision:** All *new* AAP emulator architecture-correctness
work is **P3**, not P1 or P2: ASHC/IDIV and other instruction reference
semantics, real ILLOP/PDLOV/PI and device interrupts, exact opcode/mode
coverage, exception timing and linked-kernel AAP validation. Existing
historical AAP test results remain checked milestones; their old dated
P1/P2 references do not override this priority. Independent floating-
point *compiler test-oracle construction* stays in P1; repairing the
underlying emulator or expanding its architecture coverage is P3.

## Pre-sweep testkit preparation (2026-11-19 v1)

**User decision:** Defer the large compiler/CPU/optimization test sweep
until testkit construction, registration, oracle and runner work is ready.
Do not run the large sweep as part of the following preparation tasks.
Existing failing compiler tests remain scheduled; they are not reclassified
as unsupported to improve the score. A small host-only validator is not a
compiler sweep.

- [ ] Review the remaining exact-original semantic oracles, including
  nonasserting cases, target-width policies, real hosted dependencies and
  original-source assertions. Keep genuine compiler failures visible.
- [ ] Identify exact remaining P1 libc/header/varargs prerequisites, distinguishing hosted malloc, I/O, alloca, missing runtime helpers and GNU built-ins from available freestanding symbols. No fake libc stubs.
  Batch 4 slots 3/4 now have pinned installed-toolchain evidence:
  `991112-1.c` needs real `isprint` with both KCC/GCC link failing;
  GCC `conversion.c` needs real `__fixunssfsi`, whereas KCC links
  and fails its executed guest assertion. A host audit verifies both
  absent exports in selected installed runtime members and checks
  four exact source/profile outcomes, with six negative controls.
  Both sources remain blocked. See
  `history/PDP10-P1-BATCH4-LIBC-CONTRACT-20261120-v1.md`.
  Batch 4 variadic originals now have a six-cell installed PDP-6
  contract: GCC `20020412-1.c` executes and aborts (KCC rejects
  variable-sized struct constructs); KCC `920501-8.c` times out in
  SIMH, not a guest assertion failure; GCC's formatting sources
  cannot find the target `stdio.h`. KCC `920726-1.c` genuinely links
  and passes its two formatted-string assertions, but does not assert
  the ignored structure return. All three P1 originals remain blocked.
  The report-aware SIMH `rc=124` classification is fixed and tested.
  See `history/PDP10-P1-BATCH4-VARIADIC-CONTRACT-20261120-v1.md`.
  Batch 4 hosted originals `20020406-1.c` and `920810-1.c`
  now have exact installed-toolchain evidence: three SIMH
  wall timeouts, one GCC missing-target-stdio.h compile failure.
  Their KCC/GCC link maps resolve actual malloc/calloc/printf
  or malloc/memcpy/memset symbols, but no guest completed the
  assertions. A host-only source-pinned verifier checks four
  outcomes and eight negative controls. See
  `history/PDP10-P1-BATCH4-HOSTED-CONTRACT-20261120-v1.md`.
  Batch 4 prerequisite triage is now reconciled across ten
  original SHA-pinned slots, 18 PDP-6 compiler cells and one
  unexecuted KL10 ISA fixture. The current evidence distribution
  is 2 pass, 4 run_fail, 4 link_fail, 4 compile_fail, 4 timeout.
  Batch 4 now has its original invalid-address prefetch intent
  covered by a native-width companion (four actual PDP-6 GCC PASS
  reports). Packed-aggregate `20010518-2.c` also has a genuine,
  unchanged, directly executable original oracle: both PDP-6
  compilers link real memcpy and HALT with assertion failures,
  preserved as compiler bugs. No dummy runtime or altered test was
  needed. Original GNU VLA `va_arg` test `20020412-1.c`
  is now also accepted as a genuine testkit oracle:
  GCC PDP-6 O0/O1/O2/Os all compile, link real memcpy and
  execute the ten-digit check but fail its assertion; KCC
  rejects the GNU variable-sized struct syntax at compilation.
  Both stages are source/report-SHA-pinned with seven negative
  controls. Real GCC-native buffer formatting now allows
  920726-1.c to compile, link and PASS at O0/O2 on PDP-6,
  KA10, KI10 and KS10; KCC opt/noopt also PASSes on all
  four CPUs. Original sprintf/strlen/strcmp outputs and the
  independent initialized scalar/struct return companion are
  source-pinned. GCC still fails the companion's scalar-return
  ABI assertion; no compiler pass is invented for it.
  Current Batch 4 is **4 covered/0 partial/6 blocked**.
  See `history/PDP10-P1-PREFETCH-INVALID-CLOSURE-20261120-v1.md`.
  See `history/PDP10-P1-PACKED-ORIGINAL-ORACLE-20261120-v1.md`.
  See `history/PDP10-P1-VARIADIC-VLA-ORIGINAL-20261120-v1.md`.
  See `history/PDP10-P1-920726-STDIO-CLOSURE-20261120-v1.md`.
  `history/PDP10-P1-BATCH4-RECONCILED-20261120-v1.md` and its
  registered host audit document the exact evidence provenance.
  Batch 5 now has a source-SHA-pinned prerequisite probe of all ten
  original hosted-runtime sources (KCC PDP-6 noopt and GCC PDP-6 O0):
  20 cells, 3 pass, 10 compile_fail, 5 SIMH timeout, 2 link_fail.
  Three executed KCC formatting/arithmetic passes are not P1 closure.
  GCC target stdio/ctype/math headers and KCC target math.h are
  absent in the observed compile failures. KCC builtin-noret rejects
  _exit and GCC builtin-noret needs unresolved _eexit at O0.
  KCC 980707-1.c reports dlink 'duplicate global: exit' despite one
  DEF exit across the six explicit inputs. The current five-case
  archive replay identifies another hosted `exit`/`abort` provider
  introduced from libc when resolving `isspace`: not a proved linker
  implementation fault. Correct guest termination/ctype ABI remains
  open. The historical batch audit has nine negative controls. See
  `history/PDP10-P1-BATCH5-CONTRACT-20261120-v1.md`. All ten original
  obligations remain blocked. No full sweep, stubs, or compiler edits.
  Batch 6 is now SHA-pinned and narrowly probed: nine unchanged
  original sources with 18 installed PDP-6 KCC/noopt and GCC/O0
  cells; 8 compile_fail, 4 link_fail, 5 SIMH timeout, 1 real guest
  run_fail, 0 pass. Exact diagnostics include KCC computed-goto
  pointer restrictions, missing stderr/stdout/__builtin_printf/putchar,
  KCC packed-pointer/stdio prototype rejection and GCC target stdio.h.
  The archived `old.tort.c` observation HALTed with
  __test_exit=0327 octal, but that import has since been **deleted**,
  not retained or reinterpreted as a valid native test. Its replacement
  is `pdp10-byte-pointer-torture-v1.c`; six focused PDP-6 matrix
  profiles now reveal reproducible compiler/ABI failures. The
  historical Batch 6 audit retains its ten negative controls. See
  `history/PDP10-P1-BATCH6-CONTRACT-20261120-v1.md`. All nine remain
  blocked; selected PDP-6 prerequisite triage for Batches 4-6 is
  complete, but the P1 source-oracle closure gate remains open.
  The return-value oracle gap in `struct-ret-1.c` (discarded
  structure fields) and `920726-1.c` (discarded uninitialized
  scalar and structure) now has two freestanding C89 companions,
  `pdp10-large-struct-return-v1.c` and
  `pdp10-variadic-return-types-v1.c`, registered in the normal
  matrix. Twelve actual PDP-6 profile reports: five pass, five
  executed assertion failures, two SIMH timeouts. Source/report
  SHA256s, genuine compressed guest reports and 12 negative
  controls are checked by `tools/test-p1-return-oracles-v1.py`.
  Original hosted tests remain blocked. See
  `history/PDP10-P1-RETURN-ORACLES-20261120-v1.md`.
  The live v9 P1 ledger has now been reconciled with expanded native
  compiler matrix scheduling: all 28 unresolved C obligations already
  had PDP-6 KCC/GCC entries; 162 more native profile columns were
  activated for 24 original sources (192 additional runnable cells).
  The v1 scope had 297 scheduled native compiler/profile cells,
  **not** 297 passes. Six portable ABI/compiler sources have KA10/KI10/KS10
  KCC+GCC native pending cells; four KCC hosted originals have
  additional KA10/KI10/KS10 KCC pending cells; fourteen other sources
  have additional PDP-6 GCC optimization cells. Three resource-gated
  originals retain their current profiles. The native byte-pointer
  replacement remains singly owned; the KL10 assembly fixture stays
  outside the C matrix. Three narrow smoke cells (KA10 GCC O2 prefetch
  PASS, KA10 KCC noopt variadic PASS, PDP-6 GCC O2 stdio-opt-2 real
  putchar link failure) are checksum-pinned. The audit has 16
  negative controls. See
  `history/PDP10-P1-MATRIX-ADMISSION-20261120-v1.md`.
  Current v2 unresolved-source admission excludes the newly covered
  prefetch obligation, without disabling its matrix profiles:
  **27 unresolved C originals**, one KL10 ISA fixture, 144 added
  profile columns and 273 native runnable compiler/mode cells.
  See `history/PDP10-P1-MATRIX-ADMISSION-20261120-v2.md`.
  The native invalid-address prefetch oracle uses a full 36-bit
  (9-bit-byte) width and 65 original-style read and write hint
  expressions; all four PDP-6 GCC opt levels complete and PASS
  with checksummed real guest evidence. Seven negative controls
  verify the closure. The live v10 P1 resolution is now
  **39 covered, 0 partial, 28 blocked**; source batches v9 have
  **31 covered, 0 partial, 28 blocked**. No test was weakened and
  no hardware-prefetch instruction is claimed.
  In current v3 admission, the packed original is also covered
  without removing its runnable compiler-failure matrix cells.
  Remaining unresolved P1 admission is **26 C originals plus one
  KL10 assembler fixture**: 126 additional native columns,
  249 native compiler/mode cells. Live P1 resolution v11 is
  **40 covered, 0 partial, 27 blocked** and source batches v10
  have **32 covered, 0 partial, 27 blocked**. All earlier
  admission and resolution versions remain historical snapshots.
  The latest v4 unresolved admission excludes the now-covered
  `20020412-1.c` without removing its compiler-matrix profiles:
  **25 unresolved C originals** and one KL10 assembler fixture,
  108 additionally enabled native profile columns and 225
  runnable native cells. The authoritative P1 resolution v12
  is now **41 covered, 0 partial, 26 blocked**, source batches
  v11 have **33 covered, 0 partial, 26 blocked**.
  The full conversion test remains blocked on genuine
  `__fixunssfsi` linkage and unverified GNU long-long paths.
  With the installed GCC buffer formatter, current admission v5
  removes the covered 920726-1.c obligation without deleting any
  compiler-matrix cells: **24 unresolved C originals**, one KL10
  assembler fixture, 105 extra native profile columns and 216
  scheduled native compiler/mode cells. Current live resolution
  v13 is **42 covered, 0 partial, 25 blocked**, source batches
  v12 are **34 covered, 0 partial, 25 blocked**.
  The genuine GCC freestanding sprintf implementation now enables
  original Batch 5 960327-1.c to execute its unchanged
  stack-buffer/string-index assertion. Eight KCC native profiles
  across PDP-6/KA10/KI10/KS10 and GCC PDP-6 O0 all PASS.
  Nine real guest reports and nine linker maps are SHA256-pinned,
  with eight host negative controls; no stubbed libc or altered
  original source was used. Live P1 resolution v14 is now
  **43 covered, 0 partial, 24 blocked**. The frozen source
  batches v13 are **35 covered, 0 partial, 24 blocked**.
  Current unresolved admission v6 has **23 C originals**
  and one KL10 assembler fixture, with 102 additional native
  profile columns and 207 scheduled compiler/mode cells.
  See history/PDP10-P1-960327-ORIGINAL-CLOSURE-20261120-v1.md.
  991112-1.c remains blocked until a real linked isprint
  implementation is tested, not a dummy test-only substitute.
  Decision for 1.0: defer the complete <ctype.h> implementation
  and 991112-1.c closure to post-1.0, when the PDP-10 character
  library can have a defined UTF-9 strategy. Do not substitute an
  ASCII-only ctype implementation or claim Unicode support without
  defining UTF-9 decoding, locale behavior and 9-bit code-unit
  semantics. Keep the existing source in the normal matrix,
  recorded as blocked; continue other P1 testkit obligations.
  GCC stdio.h declares sprintf, vsprintf, snprintf and vsnprintf
  with genuine GCC stdarg. The canonical buffer and integer profiles
  are separately verified by test-gcc-p10stdio-buffer.sh and
  test-gcc-p10stdio-integer.sh under misc/compat; both pass 16 native
  executions across PDP-6/KA10/KI10/KS10 and real archive extraction
  with the matched private runtime. Generic C stdio test ownership
  stays here. DAIMOS-specific WRITECHAR console ABI and booted-guest
  tests remain owned by daimos-testkit/tests/validation; the eight-cell
  recording-sink test passes. The historical 2026-11-23 guest PASS
  followed the earlier boot/root I/O failure; no fresh guest replay
  of the canonical runtime has completed. They are not part of this
  generic compiler test registry. Prior missing-header manifests
  remain historical.
  A new native freestanding, source-pinned C89 diagnostic
  `pdp10-fp-signed-conversion-v1.c` now independently checks
  signed integer-to-float/double and float/double-to-integer
  conversions without unsigned helper dependencies. Each
  compiler actually executes all four direction groups before
  reporting a failure mask. Across six PDP-6 profiles, GCC
  O0/O1/O2/Os fail only the int-to-float group; KCC noopt
  fails both integer-to-FP groups; KCC opt fails all four.
  The original `conversion.c` **remains blocked**, because
  unsigned and GNU long-long conversion paths are not covered.
  The companion's source and all six guest reports/maps are
  SHA256-pinned with seven negative controls. See
  `history/PDP10-P1-FP-SIGNED-CONVERSION-20261120-v1.md`.
- [ ] Complete useful negative/diagnostic source selection and target/
  expected-output policy without implementing unused DejaGNU features.
- [ ] Verify any missing assembler/linker/runtime test contracts;
  assembly-only fixtures must not be called runtime passes.
- [ ] Finish the **unchanged** KL10 MACRO-10 original
  `tests/semantic/upstream/support/920428-1.s` at frozen Batch 4,
  slot 8. The original now reaches `unknown op DEFINE` after the
  verified syntax fixes. Implement the real nested `OWGBP` and
  `GIW` `DEFINE` expansion, `%ONE` relocation and real `..main`
  compatibility, then verify **actual KL10 guest HALT and original
  assertions**. The existing port runs only until `Step expired`
  and is **not** a native PASS. The P1 ledger remains 56/11.

- [ ] Repair native 9/18/36-bit object-pointer conversions without
  sacrificing the original byte/halfword stride, identity, or data.
  The historical `old.tort.c` was replaced by its registered C89
  pointer torture, which still genuinely fails in all six native
  PDP-6 profiles at the historical v1 checkpoint (KCC noopt
  decimal ID 10, KCC opt decimal ID 12, GCC O0 ID 21,
  GCC O1/O2/Os ID 28). An independent C89 roundtrip locator with an
  actual volatile function-pointer `void *` call now PASSes all four
  GCC profiles but KCC noopt/opt both report `01002` (octal):
  18-bit pointer identity and 18-bit data read fail. Preserve
  S=18 native and S=1 logical pointer representations through
  function ABI and storage; do not substitute an integer or word
  pointer workaround. Frozen evidence: 12 native cells, 60 raw
  artifacts, 7 negative controls. Original P1 remains 56/11.
  See `history/PDP10-P1-OLD-TORT-VOID-POINTER-20261121-v1.md`.

- [ ] Fix the still-real **GCC** byte-pointer compiler defects
  from the same active C89 source: GCC O0 byte-pointer data check
  at decimal ID 21; GCC O1/O2/Os 18-bit array-stride check at
  decimal ID 28. Do not equate KCC full replacement PASS with
  a fully covered historical removed `old.tort.c` original.

- [ ] Investigate verified missing callable symbols `__builtin_abort`,
  `__fixunssfsi`, `_eexit`, `__builtin_printf`,
  and `putchar`, plus real hosted `stdout` and `stderr` objects.
  Distinguish absent functions from present-but-unverified `sprintf`,
  `malloc`, and other hosted services. Keep the separate
  The historical `980707-1.c` duplicate-global `exit` was explained by hosted libc
  pulling its own `exit`/`abort` to supply `isspace`, conflicting with
  the test CRT's termination helpers. In that old provider attempt the original link-failed:
  removing the helpers is not an execution-valid fix. Its five actual
  link comparisons and six negative controls are source-pinned. The
  newer real compiler-owned C-locale archive avoids the double
  provider; the unchanged `980707-1.c` now PASSes all six native
  PDP-6 profiles, as does `991112-1.c` with real `isprint`.
  The GCC `920501-8.c` duplicate-global `vsprintf`
  has a *diagnosed provider conflict* between selected GCC
  `p10stdio-format-v2.s` and the default hosted libc archive, not a
  proved implementation defect in `dlink`. Preserve that observed
  link failure and independently repair coherent hosted GCC stdio ABI;
  also retain the separate default-precision `sprintf` `%f` runtime
  failure. See `history/PDP10-PRESWEEP-STATE-20261121-v20.md`,
  `history/PDP10-P1-920501-STDIO-PROVIDER-CLOSURE-20261120-v1.md`, and
  `history/PDP10-P1-980707-CTYPE-PROVIDER-CLOSURE-20261120-v1.md`.

## P1 deferred semantic-source closure (2026-11-19 baseline)

**Initial actionable P1 source obligations: 59, not 67.** The historical
import/disposition manifests retain 67 originally deferred source
identities for provenance. The source-pinned resolution ledger
`manifests/PDP10-P1-SEMANTIC-RESOLUTION-20261119-v1.tsv` established the
baseline of 8 `covered`, 6 `partial`, and 53 `blocked` intents. The
historical v14 ledger counts **43 covered, 0 partial, 24 blocked**;
the current v29 ledger has **56 covered, 0 partial, 11 blocked**.

## P1 work batches (2026-11-19 v1)

**Current test-construction order:** Batches 1, 2 and 3 completed 10/10 each;
continue Batches 4–6 in their fixed order. Complete at most ten
original-source obligations per batch; do not pull unrelated AAP
architecture-correctness testing into a P1 source batch.

- [ ] Work Batch 4 (10 ABI/ISA/libc), Batch 5
  (10 hosted), and Batch 6 (9 hosted). Preserve source profile
  evidence and update current resolution state after each closure.
  The source-pinned *prerequisite triage* of all three batches is now
  complete for installed PDP-6 KCC/noopt and GCC/O0. Exact source
  oracle construction and acceptance remain open; a historical
  blocker is not closed by classifying its failure.

Current **actionable P1 oracle backlog: 18** (zero partial, eighteen blocked).
The 17 unresolved C-source intents are represented by their original
matrix source or an explicitly registered native replacement;
registration does not resolve missing oracles or establish runtime PASS.
The separate KL10 assembly port is an assembly-only DAS regression.
The 59-source frozen batch plan still lists all ten completed Batch 1 sources
for provenance; it must never shrink or be renumbered.

- [ ] Complete the remaining **18 live blocked intents** (15 hosted
  runtime, two libc linkage and one KL10 ISA/assembler source). The
  v20 source-specific ledger is authoritative; historical baseline
  breakdowns are not additional independent work. Do not label
  these 18 intents as 18 proved compiler defects.
- [ ] Finish the six partial exact-original oracles; the four
  partially covered GNU-prefetch original forms and union overlay are not
  inferred from successful companions. Resolve the nested-closure
  simulator timeouts without claiming compiler ICE or assertion failure.

The authoritative P1 closure rules, categories, and provenance are
documented in `history/PDP10-P1-SEMANTIC-RESOLUTION-20261119-v1.md`.

## P1 nonasserting semantic-source coverage (2026-11-19)

- [ ] Establish the GNU union-overlay representation and 71-bit ABI
  expectations independently before claiming complete coverage of
  the original `960416-1.c` test. A preliminary assumed layout was
  rejected by **both** compilers and was not promoted as an oracle.
- [ ] Complete exact-original compiler/codegen policy review of GNU
  `builtin-prefetch-{1,2,3,5,6}.c`, including forms not exercised by
  the substantive companion. A no-prefetch target may legally issue
  no machine prefetch instruction; source success is not ISA coverage.
- [ ] Finish the 53 still-blocked original source intents and their
  required libc, ABI, width, compiler-matrix and ISA test scaffolding;
  preserve compiler defects for after testkit completion. Refer to the
  current per-source closure ledger rather than counting all 67 as open.
- [ ] Independently reconstruct the original randomized-test source
  generation for PDP-10 nine-bit char and safe signed-divisor policy;
  the 36-case companion does not establish full random stress coverage.
- [ ] Finish independent non-PDP6 signed bitfield layout and
  by-value structure-return semantics before closing the two original
  64-bit-dependent tests.
- [ ] Establish a separate justified PDP-10 pointer/ABI contract
  before considering the original Linux `980526-2.c` complete;
  the independent numeric encoder does not test `mknod` or raw
  integer-to-pointer conversions.

The source/companion registry is
`manifests/PDP10-P1-NONASSERTING-COVERAGE-20261119-v1.tsv`; details and
source-pinned execution evidence are in
`history/PDP10-P1-PREFETCH-WIDE-20261119-v1.md`.

## Standalone manual acceptance (updated 2026-11-19)

- [ ] Investigate KCC's unsafe induction-pointer store across a call.
  The versioned runtime fixture is now in the standalone compiler matrix;
  the manual assembly-shape oracle remains separate until compiler repair.
- [ ] Keep both 24-case rounded-FP mathematical diagnostics manual;
  reconcile independently with DEC hardware before any acceptance claim.

## PDP-6 Type 166 floating-point hardware fidelity (updated 2026-10-21)

- [ ] Characterize all 24 arithmetic boundaries against DEC hardware,
  recording any additional differences from the mathematical oracle.
- [ ] Characterize KA10/KI10/KS10/KL10 floating-point semantics separately.

Current verified state: `history/PDP6-FP-SIMH-FIDELITY-20261021-v1.md`.
Original drawing/trace evidence:
`history/PDP6-FP-NRT-HARDWARE-RESULT-20261020-v1.md`.

Status: 2026-10-21. This is the central checklist for **open** testkit work.

## Freestanding search dependency update (2026-10-19)

- [ ] Measure modeled AAP logical ticks and compare additional short/long
  search workloads and processor targets before generalizing runtime speedups.
- [ ] Diagnose the still-deferred GNU `string-opt-1`, `string-opt-2`, and
  `string-opt-11` builtin/optimization failures separately from the
  now-available libc API routines. They are reclassified as compiler-feature
  investigations rather than missing libc links.
The repository tests bare-metal CPU/toolchain behavior; DAIMOS/OS, peripheral,
and filesystem regressions belong in their respective testkits. Completed
imports are not repeated as tasks. Update this file as items are resolved.

**Mandatory classification rule:** preserve and minimally adapt upstream tests
to PDP-10 byte/integer widths whenever the original regression still applies.
For each change, derive and document the target expectation independently;
retain the asserted operation and failure path. Do not delete a test solely
because it assumes 8/16/32/64-bit storage; prefer justified 9/18/36/72-bit
adaptations. Never rewrite expected values simply to make a test pass, or
activate a test without actual execution. Delete only tests whose intended
behavior genuinely cannot be tested on the target or that remain vacuous.

**Current classification scope:** decide only whether each retained source
can be a meaningful matrix test unchanged or with small, obvious PDP-10
adaptations. Record straightforward compile/execute outcomes, but do not
investigate non-obvious test bugs, ordinary compiler miscompilations, or
complex runtime failures in this phase. Defer such cases with their observed
failure and reason; do not disguise a failure as a pass. Compiler internal
errors (ICEs) are the sole immediate compiler-debugging exception and take
priority. Resume deeper debugging after classification is complete.

Execution infrastructure progress and observed blockers are recorded in
`history/TEST-EXECUTION-STATUS-20261014-v1.md`. The four KCC P0 parser
diagnostic regressions were fixed and validated on PDP-6; further compiler
and test coverage continues below.

## P0 — completed parser diagnostics

The two KCC ICEs (`init-2.c`, `init-3.c`) and two incorrectly accepted
invalid declarations (`920824-1.c`, `voidparam-1.c`) are fixed in KCC.
`misc/validation/test-kcc-p0-diagnostics-v1.sh` checks all four preserved
upstream negatives plus legal control declarations. This is a PDP-6 host
compiler check, not a full compiler/CPU/optimization sweep.

## Current compiler priority: signed 71-bit / D-format casts

- [ ] Independently determine native PDP-6 floating-point, KA10 and later
  PDP-10 D-format conversion semantics before enabling these CPU profiles.
## P1 — complete upstream semantic test integration

- [ ] **Next stage after completing all 22 bounded
  source reviews:** triage the **67 reviewed but deferred**
  canonical identities by underlying blocker, prioritizing
  reproducible assembler/compiler bugs over libc/header
  enablement and feature-policy debates. Preserve 16
  independently tracked consolidated compiler repair
  gates; zero deferred identities still await a first
  individual review. Do not silently drop nonportable
  tests or invent passing slots for unsupported compilers.
  Explain any proposed deletion first. Broad CPU/compiler
  sweeps and the then-44 manually gated special suites remain
  separate work, not part of the completed first-review
  stage.

- [ ] Verify deferred blockers with current target headers, libc, varargs,
  and supported GCC-only execution. Progress class by class; do not assign
  compiler defects to missing runtime prerequisites. Use the versioned
  disposition manifest for each follow-up. A first 10-source, 20-cell
  sample and immutable 269-row prerequisite grouping are recorded in
  `history/PDP10-SPECIAL-DEFERRED-PREREQUISITES-20261117-v1.md` and
  `manifests/PDP10-DEFERRED-BLOCKER-TRIAGE-20261117-v1.tsv`. A follow-up
  27-source, 54-cell libc/header batch is recorded in the 2026-11-18
  v2 report and source-pinned triage TSV. Preserve the newly exposed
  `malloc` hosted-runtime gaps, unresolved compiler built-ins,
  and actual run failures as independent issues.
  The v4 source-pinned ledger covers all 26 `varargs-abi` sources
  with operational PDP-6 KCC `-n` and GCC `-O0`: KCC 23 compile
  failures/three link failures; GCC two compile failures, one link
  failure and 23 runtime failures. None was activated. See
  `history/PDP10-VARARGS-AND-GCC-ICE-20261118-v4.md`.
- [ ] DEFER TO FULL COMPILER SWEEP: investigate the separately exposed GCC
  variadic VLA aggregate-copy ABI:
  unchanged `20020412-1.c` now executes with real freestanding
  `memcpy` but aborts at its first digit. Investigate raw word
  addresses versus 9-bit-byte-pointer arguments; do not weaken the
  C assertion or count ICE elimination as an execution pass. Focused
  scratch-only pointer-conversion experiments do not fix it: the
  outgoing-copy conversion can cause a long `memcpy` loop, so the
  correct stack extent, byte count and source/destination addresses
  must be traced together before changing GCC or libc. See
  `history/PDP10-GCC-VLA-AGGREGATE-COPY-20261118-v6.md`.
  The original source stays deferred and its compiler/ABI runtime failure
  is recorded. Do **not** pursue this during harness and unconnected-test
  integration; other compiler failures can be triaged together in the
  subsequent full sweep.
- [ ] Resolve the 269 currently `deferred` sources (seven inline-assembly C
  tests, KL10-specific `tests/semantic/upstream/support/920428-1.s`, varargs/header/runtime
  dependencies, GNU extension feature decisions, width-sensitive cases and
  independently observed compiler failures). Earlier deferred
  `20000314-3.c` and `20000519-1.c` were already activated; incompatible
  pointer-aliasing `20000603-1.c` is tracked separately as nonportable stress.
  The full current source-by-source worklist is in
  `manifests/SEMANTIC-DEFERRED-DISPOSITION-20261019-v1.tsv`.
  Move suitable target-specific coverage to ISA/DAS
  test ownership with real assembler/link dependencies; delete inappropriate
  CPU or host-OS cases. The `.s` file requires KL10 and external symbols.
- [ ] Keep `manifests/SEMANTIC-UPSTREAM-CLASSIFICATION-20261014-v2.tsv` and
  `COMPILER_MATRIX.tsv` synchronized with each per-test decision. Current
  manifest: zero candidates, zero extensions, zero width reviews, 269 deferred,
  449 active, 1 nonportable stress, and 55 removed; **270 classified sources
  remain outside mandatory active coverage**. The current new activation is
  PDP-6-native-only; KA10/KI10/KS10 and alternative floating formats have
  no test coverage from it.
  First deferred-batch follow-up activated three GCC-PDP-6 validated tests;
  see `history/SEMANTIC-DEFERRED-BATCH-20261014-v2.md` for the remaining
  policy questions and actual implementation work still required.
  Apply the explicit feature decisions in
  `history/KCC-EXTENSION-SUPPORT-POLICY-20261014-v1.md` when reviewing extension
  cases. Do not interpret unsupported GNU features as required KCC work.
  Eight width cases were dispositioned in
  `history/SEMANTIC-WIDTH-BATCH-20261014-v4.md`; two were activated and six
  deferred for later work under the classification-only policy.
  The next eight are in `history/SEMANTIC-WIDTH-BATCH-20261014-v5.md`:
  one activated, seven deferred without non-ICE debugging.
  The third eight are in `history/SEMANTIC-WIDTH-BATCH-20261014-v6.md`:
  two activated and six deferred.
  The fourth eight are in `history/SEMANTIC-WIDTH-BATCH-20261014-v7.md`:
  one activated and seven deferred.
  The fifth eight are in `history/SEMANTIC-WIDTH-BATCH-20261014-v8.md`:
  one activated and seven deferred.
  The sixth eight are in `history/SEMANTIC-WIDTH-BATCH-20261014-v9.md`:
  two activated, five deferred, one reclassified for extension review.
  The seventh and final eight are in `history/SEMANTIC-WIDTH-BATCH-20261014-v10.md`:
  all eight deferred for later work. Width suitability classification is
  complete; deferred test execution and correction are separate tasks.
  The first extension bundle is in `history/SEMANTIC-EXTENSION-BATCH-20261014-v1.md`:
  eight classified, all deferred; optimizer-disabled paths are not passes.
  The second extension bundle is in `history/SEMANTIC-EXTENSION-BATCH-20261014-v2.md`:
  eight classified, all deferred; library linkage and vacuous guards recorded.
  The third extension bundle is in `history/SEMANTIC-EXTENSION-BATCH-20261014-v3.md`:
  eight classified, all deferred; the `CHAR_BIT=9` shift-test pass is vacuous.
  The fourth extension bundle is in `history/SEMANTIC-EXTENSION-BATCH-20261014-v4.md`:
  eight classified, all deferred; GNU labels/nested functions and built-ins.
  The sixth extension bundle is in `history/SEMANTIC-EXTENSION-BATCH-20261014-v6.md`:
  two activated and six deferred; KCC/GCC PDP-6 execution checked.
  The fifth extension bundle is in `history/SEMANTIC-EXTENSION-BATCH-20261014-v5.md`:
  eight classified, all deferred; packed attributes pass without assertions.
  The seventh extension bundle is in `history/SEMANTIC-EXTENSION-BATCH-20261014-v7.md`:
  eight classified, all deferred; bitfield extensions and built-ins.
  The eighth extension bundle is in `history/SEMANTIC-EXTENSION-BATCH-20261014-v8.md`:
  eight classified, all deferred; complex and compiler-only built-ins.
  The ninth extension bundle is in `history/SEMANTIC-EXTENSION-BATCH-20261014-v9.md`:
  eight classified, all deferred; computed goto, complex arithmetic and GNU initializers.
  The tenth extension bundle is in `history/SEMANTIC-EXTENSION-BATCH-20261014-v10.md`:
  one activated, seven deferred; nested functions intentionally unsupported by KCC.
  The eleventh extension bundle is in `history/SEMANTIC-EXTENSION-BATCH-20261014-v11.md`:
  one activated, seven deferred; PDP-10 copies and policy decisions recorded.
  The twelfth extension bundle is in `history/SEMANTIC-EXTENSION-BATCH-20261014-v12.md`:
  eight classified, all deferred under KCC extension and libc-linkage policy.
  The thirteenth extension bundle is in `history/SEMANTIC-EXTENSION-BATCH-20261014-v13.md`:
  one activated, seven deferred; pointer arithmetic passes and libc linking remains separate.
  The fourteenth extension bundle is in `history/SEMANTIC-EXTENSION-BATCH-20261014-v14.md`:
  one activated, seven deferred; meaningful packed-field checks distinguished from vacuous stores.
  The fifteenth extension bundle is in `history/SEMANTIC-EXTENSION-BATCH-20261014-v15.md`:
  nine classified, all deferred; shared string-libc linkage remains separate from built-ins.
  The final ninth-case bundle is in `history/SEMANTIC-EXTENSION-BATCH-20261014-v16.md`:
  one activated and eight deferred; all extension reviews are now classified.

The next eight batches are documented in
  `history/SEMANTIC-IMPORT-BATCHES-20261014-v11.md`: 42 activated, three
  vacuous tests removed, and 19 retained for later investigation.

The next eight batches are documented in
  `history/SEMANTIC-IMPORT-BATCHES-20261014-v12.md`: 37 activated, one
  vacuous test removed, and 26 retained for review.

- [ ] Finish KCC target header integration: host KCC now implements
  `#include_next` and its install target packages headers under
  `$PDP10_PREFIX/lib/kcc/include` when installed with that PREFIX.
  The testkit honors `KCC_INCLUDE_DIR`, including for preprocessing tests.
  **Still open:** deploy the updated compiler/headers to the operational
  prefix, validate the actual varargs ABI and libc linkage, and re-run
  remaining deferred semantic tests before activation. A staged KCC
  compiler/header retest has activated 44 cases; 27 header-dependent
  sources still fail compilation and 25 others still fail linking or
  execution. See `history/KCC-HEADER-SEMANTIC-RETEST-20261014-v3.md` and
  `history/KCC-INCLUDE-NEXT-IMPLEMENTATION-20261014-v2.md`.

- [ ] Benchmark the BLT cutoff (currently four complete words) using
  calibrated PDP-6 timings and compare against short MOVE/MOVEM/byte paths.
  Verified aligned BLT copy/fill in `history/P10-FREESTANDING-BLT-20261014-v3.md`;
  production archive extraction and other CPU profiles remain open.

- [ ] Complete production validation of the shared freestanding PDP-10 libc.
  Deferred-test rule: when a test has an unresolved ordinary libc routine,
  integrate the installed assembler libc into the test link and rerun before
  classifying it as a compiler problem or removing it. A direct PDP-6/GCC
  retest of `generic/string-opt-13.c` with installed `strcpy`/`strlen`
  assembler sources passes; see `history/P10-FREESTANDING-LIBC-20261014-v3.md`.
  This is a link-integration rule, not an assembly-only implementation rule:
  shared libc functions may be written in C or assembly; select assembly
  only when measured code-size/RAM or execution-speed benefits justify it.
  KCC and GCC now stage identical `libp10c-v2.a` archives and pass the
  PDP-6 memory/string and explicit 6/7/8/9/18/36-bit byte-pointer tests.
  Deploy to the operational prefix, verify archive extraction with the
  production linker, benchmark whole-word paths against byte loops, and
  investigate remaining hosted I/O/allocation/varargs dependencies. See
  `history/P10-FREESTANDING-LIBC-20261014-v2.md`.
  Host-only P1 runner accounting now separates p10run launcher exits and
  host signals (`setup_fail`) from linker failures (`link_fail`) and guest
  assertions (`run_fail`), with synthetic regression checks; see
  `history/PDP10-P1-RUNTIME-PREREQUISITES-20261119-v1.md`. Source-specific
  runtime integration and real ABI validation remain open.
  A focused 2026-11-20 probe fixed the semantic runner's missing KCC
  DImode division/remainder helper ownership; the original 920501-2.c
  now passes KCC PDP-6 noopt. GCC still fails its guest oracle. Both
  compilers still fail packed-structure 20010518-2.c; memcpy-bi passes.
  See history/PDP10-P1-TARGETED-LIBC-PROBE-20261120-v1.md.
  A staged GCC PDP-6 O0 backend fix correctly constructs byte pointers
  for packed aggregate block-copy: a new first-two-field C89-compatible
  regression passes staged GCC but fails the installed compiler. The
  full upstream packed test still fails later scalar field extraction.
  KCC remains separately blocked. The regression is registered manual
  pending installed compiler validation. See
  history/PDP10-GCC-PACKED-BLOCK-BYTEPOINTER-20261120-v1.md.
  GCC packed 18-bit readback now passes all four PDP-6 optimization
  levels in the staged compiler. Preserving physical 36-bit alignment
  after the normalized halfword access fixed optimized byte-fragment
  decomposition. Both the independent static/dynamic halfword regression
  and the exact original 20010518-2.c pass O0/O1/O2/Os. Installed GCC
  replacement and KCC's independent bug remain open. See
  history/PDP10-GCC-PACKED-HALFWORD-READBACK-20261120-v2.md.
  The 2026-11-20 installed-toolchain recheck confirms the unchanged
  20010518-2.c still returns run_fail on KCC noopt and GCC O0. The
  live P1 resolution v8 and batch ledger v7 now record a
  packed-aggregate compiler blocker, preserving the historical
  libc-linkage disposition but **not** misclassifying an execution
  failure as an absent libc symbol. Original remains blocked (Batch 4,
  slot 2); no compiler fixes or installed replacements are in scope.
  See history/PDP10-P1-SEMANTIC-RESOLUTION-20261120-v8.md.
  Further phase-isolation proves that the first packed field is already
  zero after the initial aggregate assignment, before either memcpy, on
  both compilers. GCC's generated byte-copy loop uses apparently raw
  word addresses; KCC has a distinct BLT initialization path. Both
  require compiler fixes, not a libc workaround. A 600M-step GCC
  920501-2.c test completes but fails, whereas 100M steps merely expire.
  The runner now classifies the latter as timeout and preserves missing
  libc setup errors even when later KCC runtime lookup succeeds. See
  history/PDP10-P1-PACKED-AND-STEP-TRIAGE-20261120-v1.md.
  A bounded SHA-verified 1-10-source planner is available for the 53
  historical prerequisite identities; duplicate canonical sources are
  selected once. It is a host-only selection tool, not a runtime retest.

## P1 — immediately after semantic classifications: libc ASM optimization verification

- [ ] As soon as the 111 deferred, 129 extension-review, and 56 width-review
  classifications are resolved, prioritize the DAIMOS libc assembly candidates
  recorded in `DAIMOS/TODO.MD`; do not interrupt classification work.
- [ ] Evaluate `qsort` first. Establish a correctness baseline with generic
  comparator and varying element sizes; compare current C and prospective
  assembly implementations for PDP-6 execution steps/time, executable words,
  and worst-case auxiliary RAM/stack. Prefer bounded-memory algorithms over
  straight translation. Store regression/benchmark programs in this testkit;
  implement production changes in DAIMOS, not in the testkit.
- [ ] Next benchmark `strcpy`, `strncpy`, `strcat`, `strncat`, `strchr`, and
  `strrchr`, including empty/short/long strings, alignment, byte-pointer
  boundaries, and length limits. Adopt assembly only with measured benefit
  and passing KCC/GCC-compatible semantic tests.
- [ ] Retain `strcspn`, `strtok`, `atoi`, `abs`, `calloc`, `brk`, `sbrk`,
  `stat`, `time`, `exit`, and heap allocation in C unless profiling shows a
  worthwhile improvement. Keep existing freestanding libc tests passing,
  including `memcpy`, `memmove`, `memset`, `memcmp`, `strlen`, `strcmp`, and
  `strncmp`. Do not modify compilers during semantic classification.
- [ ] **After GCC/shared-libc completion:** evaluate assembler-backed
  "poor man's built-ins" for KCC and GCC. Factor suitable optimized libc
  routines into one authoritative assembler body with a callable wrapper and
  optional small inline fragments; explicitly specify register inputs,
  clobbers, labels, alignment, byte-pointer semantics, and ABI constraints.
  Prefer the shared callable libc implementation by default. Only inline
  zero-work eliminations or small, known-size operations where measurements
  show lower RAM/code footprint or execution cost, without duplicating
  algorithms in either compiler. Benchmark against calls on PDP-6 and test
  both compilers. This is post-classification work, not a prerequisite for
  activating imported extension tests.

## P1 — registry and runner consolidation

- [ ] Finish indirect/dynamic DAIMOS OS test-call ownership and actual
  runtime validation; the static cross-repository separation is already
  complete. Current PDP10 inventory has 2,108 compiler sources,
  280 specialized registrations, 421 owned scripts, 50 reviewed duplicate
  pairs and 19 original GCC target artifacts. The older DAIMOS census
  (1,680 scripts, 969 with no static caller) was a historical estimate
  and needs reassessment, not another compiler test relocation.
  Preserve ISA-specific test variation. See
  `history/REGISTERED-TEST-PREFLIGHT-20261117-v1.md` and
  `history/TEST-SCRIPT-OWNERSHIP-INTEGRATION-20261116-v4.md`.
- [ ] Extend the targeted GCC negative checks to the full set of
  applicable GCC negative sources, target CPUs and optimization
  profiles; prioritize any actual compiler ICEs. Exact original
  `dg-error`/`dg-bogus` diagnostic matching remains separate work.
- [ ] Review support for upstream GCC diagnostic directives (`dg-error`,
  expected warnings, target constraints) and decide which cases are worth
  importing as explicitly negative/diagnostic tests. Do not misclassify
  diagnostic tests as codegen tests. See `history/parallel-cells.md`.
- [ ] Expand source-reviewed diagnostic cases from the historical GCC
  corpus, preserving each source-located positive/negative diagnostic,
  target restriction and original compiler options. DejaGNU target
  selectors, xfail branches, full format-warning policy, multitranslation
  unit link semantics and output/assembly scans need separate matching
  infrastructure; do not treat GCC-only features as KCC obligations.

## P2 — execution coverage and regression verification

- [ ] Execute representative tests from every special suite, including the
  newly added `kcc-host` scripts, with their actual KCC, make/bmake, DAS and
  installed-toolchain prerequisites; record actionable failures. Focused
  DAS fast (10/10), KCC-host, compatibility and validation pilots ran.
  Missing GNU/BSD make setup remains an operational prerequisite. The
  obsolete monolithic `KCC_RT` arguments were removed from 24
  compatibility and five KCC regression scripts; targeted reruns show
  21/24 compatibility checks passing (three real ABI/runtime assertion
  failures) and 5/5 KCC regression checks passing. The direct ABI test
  selects its genuinely required installed `$KDFAD` helper only when
  referenced. See
  `history/PDP10-SPECIAL-DEFERRED-PREREQUISITES-20261118-v2.md`.
- [ ] Sweep the 37 negative tests across supported KCC/GCC CPU and
  optimization combinations; compare to the PDP-6 KCC pilot, and resolve
  compiler ICEs separately. KCC has executed **814/814 passing cells**:
  296 base-family and 518 native/PDP-10-family cells across all 22 KCC
  profiles. The post-ownership GCC native sweep now passes **592/592
  cells** (37 source oracles x PDP-6/KA10/KI10/KS10 x all four `-O0`,
  `-O1`, `-O2`, `-Os` settings). Remaining GCC base/PDP-10-family
  negative selections have not been executed as a complete matrix.
  The source/dispatcher preflight blockers are now closed in this testkit;
  do not interpret partial execution as full matrix coverage. See
  `history/KCC-NEGATIVE-REJECTION-AUDIT-20261116-v1.md` and
  `history/REGISTERED-TEST-PREFLIGHT-20261117-v1.md`.
- [ ] Complete codegen compilation sweeps for the 706 consolidated upstream
  GCC tests and the other codegen groups across all applicable CPUs,
  optimization levels and compiler target families. The first real
  PDP-6 native full-group selections now cover GCC `-O0`, `-O1`, `-O2`,
  `-Os` (**3,538/3,603 pass**) and KCC `noopt` (**800/962 pass**).
  Combined: **4,338/4,565 codegen cells pass; 227 fail**, including nine
  compiler ICE/signal cases, 151 compile failures and 67 codegen
  policy failures. All 227 are pinned with exact source/profile SHA256,
  diagnostic excerpts and unchanged failing status in
  `manifests/PDP10-INITIAL-SWEEP-FAILURES-20261117-v1.tsv`.
  The harness-only repairs recovered four GCC and five KCC cells,
  corrected actual ICE classification, source-local header lookup,
  special diagnostic byte decoding and KCC's bounded output paths.
  **No compiler/assembler/simulator was modified; do not disable these
  failing cells to improve the score.** Continue cross-CPU GCC codegen,
  KCC optimized codegen and other profile families from their own
  versioned output roots. See
  `history/PDP10-INITIAL-REGRESSION-SWEEPS-20261117-v1.md`.
  Per user request, further full sweeps are not part of harness
  preparation. The later native GCC macro test ownership correction
  removes eight inapplicable cells; archival results were not rerun.
- [ ] Run the full semantic/ISA matrix across applicable PDP-6, KA10, KI10,
  KS10, KCC/GCC and optimization profiles; check 71-bit variants where
  supported. The two newly enabled width regressions were validated on
  PDP-6 only (KCC unoptimized/optimized, GCC `-O0`).
- [ ] Review differential KCC/GCC ABI coverage, including the documented
  non-symmetric GCC-to-KCC wide-varargs direction; only add the reciprocal
  case if it provides a meaningful additional assertion.
## P3 — PDP-6 AAP logical-tick optimization coverage (deferred)

**Decision:** optimize against `pdp6-aap` logical pulse-delay ticks, not
unverified historical microseconds. Physical-time calibration is optional
research, **not** a prerequisite. Keep SIMH exact opcode dispatch counts
independently; never apply invented hardware timing weights.

**Completed and pushed through `5396c8f`:** the AAP logical clock and
optional `IT0`/`ET0A` traces; APR device-layout regression fix; live guest
tests for `MOVEI`, `ADDI`, halting `JRST`, direct/indirect `JRST` and
`XCT` executing `MOVEI`; strict instruction-start-to-next-start interval
extraction; nested `XCT` opcode attribution; JSON profiles and matched
workload/model tick-cost comparison. Relevant details:
`history/PDP6-AAP-LOGICAL-TICK-OPTIMIZATION-20261015-v1.md` and
`history/PDP6-AAP-TIMING-STAGE1-MILESTONES-20261015-v1.md`.

- [ ] Expand memory path tests to altered fast-memory attachment or mapping
  and exceptional/unmapped memory behavior; do not infer universal physical timing.
- [ ] Cover remaining JUMP/SKIP predicates and additional AOBJN/AOBJP
  boundaries, including overflow and deliberately incorrect guest states.
- [ ] Validate repeated loops, variable trip counts, and branch-heavy
  control flow; ensure the final instruction and startup/stop overhead do
  not contaminate complete-interval comparisons.
- [ ] Extend `XCT` to unusual/failing targets, interrupt boundaries and
  exceptional execution without assigning ambiguous interval costs.
- [ ] Audit exceptional execution: interrupts, PI cycles, indirect/index
  faults, I/O and overlapping or aborted instructions. Add explicit
  exclusions and tests rather than silently assigning bogus tick costs.
- [ ] Build broader PDP-6 opcode fixtures, prioritizing frequent instructions
  in observed SIMH profiles (e.g. `AOBJN`, `JRST`, `ADDI`, `ADDM`), then
  arithmetic, logic, shifts, memory transfers, stack, and control flow.
  Record operand/addressing dependence; do not claim one constant cost per
  opcode when the model varies.
- [ ] Verify instrumentation transparency and reproducibility: same guest
  result with tracing on/off, repeated identical tick intervals, no
  unbounded instrumentation RAM use, counter overflow/reset behavior.
- [ ] Expand the versioned cost schema with provenance, emulator revision,
  complete memory configuration, workload correctness evidence and measured
  coverage. Only compare equivalent passing workloads and matched models;
  reject incomplete or incompatible cost summaries.
- [ ] Integrate AAP tick-cost profiles and matched baseline/candidate
  comparisons with testkit matrix reporting alongside SIMH instruction
  counts, code size and RAM measurements. Retain per-test regressions and
  do not hide them in a single aggregate. Do not use unvalidated weights.
- [ ] After validation, update finished technical documentation in
  `pdp10-doc` and reconcile the Stage 1/calibration notes (which describe
  older physical-time goals) with this revised logical-tick decision.

**Resume point:** inspect `tools/aap-tick-cost-v1.py`,
`tools/compare-aap-tick-cost-v1.py`,
`misc/compat/test-aap-control-flow-v1.sh`, and
`misc/compat/test-aap-guest-timing-v1.sh`; extend branch predicates and indexed/indirect guest addressing tests. Maintain C99 for new C tests. Commit/push with
Theseus identity; tests belong in `pdp10-testkit`, not `pdp10-doc`.

## P3 — automated AAP timing batches (50 cases per batch)

- [ ] Audit against actual linked DAIMOS kernel workload opcode histograms (and C-generated code), identify high-frequency gaps and prioritize new fixtures.
- [ ] Extend to 100-case batches only when generation and aggregation
  preserve full correctness, reproducibility and failure attribution.
- [ ] Prepare a baseline/candidate harness for hundreds of existing
  testkit workloads after timing instrumentation is sufficiently validated;
  do not compare incomplete or non-equivalent executions.

## P3 — AAP 1500-case expansion (100-case batches)

- [ ] Implement one more independent 100-case batch, prioritizing byte
  pointers, BLT, halfword families, doubleword arithmetic, stack/calls,
  control flow, addressing variation, and fault/instrumentation boundaries.
- [ ] Establish correct PDP-6 ASHC two-sign-bit doubleword shift reference semantics; exploratory generic 72-bit expectation failed. Do not mark doubleword shift gate verified yet.
- [ ] Beyond the 1500-case milestone, achieve genuinely broad functional/timing coverage against the DAIMOS kernel inventory. Remaining gaps include signed/division arithmetic, doubleword operations, left-half logical tests, exceptional I/O/interrupt events, pointer word crossing, deterministic guest completion and dynamic kernel frequency profiles.
- [ ] Validate quotient overflow independently; the initial minimum-negative / minus-one signed-boundary probe did not set OV, and cannot be treated as a validated architectural overflow fixture.
- [ ] Validate divide-by-zero and quotient overflow exception semantics before closing arithmetic gate: the
  large-operand guest outputs differed from ordinary 36-bit modulo
  multiplication and a preliminary sign-preserving model. Neither the
  expected behavior nor any emulator defect is established yet; retain
  this as a high-priority arithmetic investigation before counting its
  boundary variants as verified timing tests.
- [ ] Migrate older shell guest fixtures to the deterministic completion handshake where practical.
- [ ] Add provenance and broader trace transparency checks before extending measurements to real DAIMOS workloads.

## P2 — documentation and repository hygiene


- [ ] Continue historical document and source-manifest reviews; updating
  current ownership paths does not retroactively re-run earlier studies.
- [ ] Keep testkit-specific instructions near the tests; only update
  completed cross-project toolchain/ABI documentation in `pdp10-doc`.
- [ ] After the major review, rerun registry-source validation, shell/Python
  syntax checks, representative executions, and `git diff --check`; commit
  and push each logically complete change.

## Current baseline (not a completion claim)

- `COMPILER_MATRIX.tsv`: **2,298 unique source rows**. The 28 late
  original-source admissions remain test registrations, not compiler PASS.
- `SPECIAL_TESTS.tsv`: **360 entries**; dispatch is statically verified, not comprehensively
  executed.
- Script inventory: **529 owned shell/Python scripts**, including direct,
  delegated, module, entrypoint and manual-tool roles. Both inventory and
  script-ownership auditors PASS. These checks provide no guest-runtime
  evidence; the previous 21-test host checkpoint remains documented at
  `history/PDP10-HOST-VERIFICATION-20261119-v1.md`.
- `tests/codegen/upstream-gcc/`: 706 registered C sources.
- Upstream manifest: 551 active, 67 deferred, 58 removed and one
  nonportable stress source; 97 byte-identical retired aliases remain
  source-pinned in the v21 provenance map, and all current deferred
  entries have actionable blocker dispositions.
- Main entry points: `run-tests.sh` (compiler/CPU/optimization cells) and
  `run-misc-tests.sh` (specialized suites).

**Acceptance criteria:** every retained source is owned by a documented
matrix or special-suite test, or is explicitly marked deferred with a reason;
all active tests meaningfully assert their intended behavior; invalid tests
are rejected without compiler crashes; supported execution profiles have
recorded results; and registry entries agree with actual runner dispatch.

- [ ] Achieve genuine linked DAIMOS KCORE/MRES execution evidence: complete boot to authenticated kernel milestone, bound execution PC to linked maps, gather reproducible opcode counters and associate with boot/build revisions; bootstrap counters alone are inadequate.

- [ ] Capture representative post-boot DAIMOS linked KCORE/MRES workloads with module execution/address provenance, supported stage milestones, and source/binary/configuration fingerprints before marking full hotpath coverage.

- [ ] Investigate DAIMOS bounded full-boot HALT at PC `071470` after `BSET LOADED` (fresh 12M-step run); do not promote that run to full hotpath coverage.

- [ ] Isolate which copied disk root image or boot selection differs from the previously successful interactive boot; obtain successful reproducible `INIT V1` on fresh media before claiming full linked hotpath coverage.

- [ ] Establish whether fresh-profile `?RT` arises during root selection, D6FS mount or `/SYSTEM/INIT` stat; compare truly identical media revisions with prior successful boot before implementing a kernel fix.

- [ ] Trace the D6FS boot mount failure/rollback to a specific return site, then fix the underlying defect and verify `INIT V1` using isolated fresh media.

- [ ] Verify SIMH execution-breakpoint behavior independently before inferring that `vfs_mount` was never reached; isolate the failing D6FS pre-mount validation/rollback site.

- [ ] Trigger and verify each fault/PI event using actual PDP-6 guests, classify device-I/O and aborted cycles at event time, and only then reconsider the broad AAP coverage gates.

- [ ] Extend real AAP positive event coverage to ILLOP, PDLOV, and PI entry; reject/categorize device I/O and aborted timing traces.

- [ ] Test genuine PI entry, relocation ILLOP and PDLOV events with bounded deterministic guests before closing the remaining event gates.

- [ ] Obtain a provenance-matched KCORE/MRES live instruction-PC trace with verified text/module bounds before resolving linked-kernel-hotpaths.

- [ ] Demonstrate AAP loading of the *same hashed* DXR image and MRES text ranges before accepting kernel hotpath measurements.

- [ ] Trace ordinary boot into multiple linked KCORE text routines and loaded MRES, with genuine image/module provenance and event exclusions.

- [ ] Bridge AAP and DAIMOS boot-media/controller requirements and trace genuine KCORE/MRES execution with verified loaded module bounds.

## P3 — AAP architecture correctness and boot-dependent coverage (deferred)

- [ ] Verify successful kernel entry, root mount and build/image provenance before treating linked-KCORE/MRES runtime trace as actual kernel execution; existing image/HALT evidence is not a live KCORE/MRES profile.

- [ ] Classify remaining unknown assembler tokens and expand real AAP opcode/mode fixtures across all DAIMOS source; resume boot-linked KCORE/MRES profiling when an actual kernel-entry trace is captured.

- [ ] Add exact opcode/form fixtures for the newly enumerated DAIMOS instructions; do not equate a family-level match with verified encoding or execution modes.

- [ ] Continue missing exact DAIMOS assembler opcode/mode fixtures (HRLI, SOJG, AOJA, TLC, IDIVI, SETOM and others), excluding boot-dependent tests.

- [ ] Add targeted exact-form AAP tests for SOJG, AOJA, TLC, IDIVI, SETOM and remaining DAIMOS mnemonics.

- [ ] Continue AOJA, TLC, IDIVI, SETOM and other exact forms without DAIMOS boot.

- [ ] Continue exact-form TLC, IDIVI, SETOM and remaining DAIMOS assembler instruction tests without DAIMOS boot.

- [ ] Continue IDIVI, SETOM and remaining unverified exact instruction forms without DAIMOS boot.

- [ ] Verify IDIVI divide-by-zero and signed-overflow behavior separately before claiming boundary-complete IDIVI coverage.
- [ ] Continue exact SETOM and other unverified DAIMOS assembler forms without booting DAIMOS.

- [ ] Continue exact-form AAP tests prioritized by remaining DAIMOS source counts; verify kernel entry/root mount before claiming a successful boot.

- [ ] Continue the current all-assembler frequency ranking with TLO, CAMGE and subsequent exact forms; boot-dependent testing remains suspended.

- [ ] Continue CAMGE/CAMG exact-form timing and branch tests; separately advance resumed linked-image boot profiling.

- [ ] Continue CAMG/HRROI/SETZB exact-form tests alongside live KCORE/MRES kernel-entry investigation.

- [ ] Continue HRROI and SETZB exact opcode evidence, alongside resumed live KCORE/MRES kernel profiling.

- [ ] Continue SETZB and remaining exact-form AAP tests; progress kernel-entry runtime profiling independently.

- [ ] Continue exact-form TDNE, ANDCMI, TLOA and other source-frequency gaps; resume live KCORE/MRES boot profiling separately.

- [ ] Continue ANDCMI and TLOA exact-form tests; separately address remaining 16/19 mandatory exception, PI/IOT and linked kernel profiling gaps.

- [ ] Continue TLOA exact-form tests and remaining mandatory fault, PI/IOT, and live KCORE/MRES profiling work.

- [ ] Genuine ILLOP remains unverified: standalone JRST transition diagnostic runs did not generate an ILLOP event (normal controls halt; other candidate encodings do not halt). Determine the architecturally correct user-mode transition and protection-register setup before claiming fault-exclusions; do not interpret timeouts as valid faults.

- [ ] Resolve the protected user-mode ILLOP guest: JRST 1/JRST 2 direct-entry candidates have not halted; inspect the `et1` -> `mr_clr` mode latch and `ex_set` PR/RLR initialization before accepting a real fault pulse and aborted interval.

- [ ] Separately exercise hardware device-asserted priority interrupts (as opposed to the verified software-posted channel request) for fuller per-device behavior, without conflating this extra coverage with the mandatory timing exclusion gate.

- [ ] AAP 19/19 linked-kernel-hotpaths: bounded real stage-one paper-tape trace remains in low-core PTR polling PC 000020–000022, even after >900 instruction starts; investigate tape bootstrap transfer/completion and kernel image entry before claiming KCORE/MRES dynamic execution.

- [ ] Debug the actual PDP-6 Type 760 paper-tape state machine/read-in: explicit `ptrmotor ptr on` and divisor 1 still leave AAP stage-one at PC 000021–000022. Confirm real reader flag transitions and bytes consumed before claiming linked-kernel execution.

- [ ] Investigate repeat loop at octal 000460–000465 after stage-one entry; actual KCORE/MRES image identity/entry remains unverified.

- [ ] AAP linked-kernel-hotpaths: the PDP-6 AAP emulator `emu/cmd.c` has no DSK270 controller implementation (`mkdev` has APR, PTR, DCT/DECtape and others, but not DSK). Disk `stage1-dsk.pt` loops waiting for DSK270/DCT readiness at PCs 000460–000465. For real KCORE/MRES execution, select a stage-one image for an actually implemented controller and matching image, or implement and verify DSK270 properly; do not treat this test's large instruction count as kernel work.

- [ ] For PTR: automate reliable Stage-1->payload1->payload2 media change with verified completion and KINIT entry; currently PTR wait-loop progresses only partially when swapping payload.
- [ ] For DECtape: validate DAIMOS DTC stream format and physical Type-136/551/555 transfer against the AAP model. Stage-1 executes but polls DTC data status; no KINIT entry observed.

- [ ] Implement and validate a proper SIMH-halfword-to-AAP-Type-555 raw DECtape encoder including mark track, block geometry and checksums. `mkdt` outputs 32-bit little-endian 18-bit halfwords, not the per-line transport data consumed by AAP; do not mount it directly.
- [ ] Complete the alternative paper-tape 3-media bootstrap with state-aware swaps and independently verified KINIT/KCORE/MRES entry and timing profile.

- [ ] AAP PTR alternative boot: `test-aap-ptr-handoff-v1.py` polls the relocated `stage_ptr` (000275) and refuses a second payload mount until the first counted payload really completes. The bounded initial run leaves `stage_ptr=0`; replace the initial fixed Stage-1-to-payload1 delay with an observed Stage-1 entry/wait condition, then verify transfer throughput and KINIT entry.

- [ ] Diagnose incomplete PTR payload1 with instrumented byte count and transfer-state readback; Stage-1 entry is now confirmed before media switch, but `stage_ptr` has not advanced.

- [ ] AAP Type 760 PTR handoff diagnosis: DevSpace2 `/proc/<pid>/fdinfo` measurement confirms only 5 of 56825 bytes from first payload were consumed in 15 seconds after verified stage-one entry. Examine busy/flag and `DATAI` re-arm after the initial word; no KINIT entry proven.

- [ ] AAP PTR first-word failure: real trace ends at 000071 (read_word return), 000072 (MOVE 02,03), 000073 (CAIGE 02,4), 000272 (bad_tape HALT). Only 5 bytes consumed. Compare decoded count 026144 with AAP accumulator/byte shifting; do not treat as a reader-ready timeout.

- [ ] Investigate corrupt first PTR counted word: post-HALT `examine` confirms expected `000000026144` versus AC2/AC3 `500000000054`, AC5 `000000000054`. The signed CAIGE correctly rejects negative/corrupt AC2. Isolate DATAI byte transfer, AC write/read, or shift/IOR semantics using a minimal standalone AAP instruction test before changing emulator or loader.

- [ ] Capture first-payload `stage_ptr` transition reliably during the streaming run, mount payload2 only on real completion, and check second transfer and KINIT entry. Preliminary end-of-run readback shows `000275=000000135202` but online polling missed it.

- [ ] Close `linked-kernel-hotpaths` only after handling the observed real PI_CYCLE/PDLOV boundaries and obtaining representative, valid logical-tick hotpaths; startup opcode-frequency counts alone are insufficient. Full DAIMOS root boot is also unverified.
- [ ] Investigate final AAP boot HALT and PDLOV at `777777` and MRES `023774`, without assuming the Stage-1 AC17 pointer is erroneous (D6LZ36 actually advances AC12).

- [ ] Permanently recover DSH's 15 decimal words over the production `036000` image limit; the SIMH comparison did not solve this size regression.
- [ ] Verify root mount and login operation independently under SIMH and compare the exact linked KINIT image, kernel PI/PDLOV fault sequence and ordinary-tick costs against AAP.

2026-11-19 follow-up: see
`history/PDP10-FOLD-KINIT-AAP-MATRIX-20261119-v1.md` for P10FOLD/DLINK,
KINIT ownership, PDP-6 AAP status, and matrix KCC regression evidence.
