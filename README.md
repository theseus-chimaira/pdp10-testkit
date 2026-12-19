# PDP-10 compiler, assembler and CPU testkit

Current compiler and toolchain regressions for PDP-6, KA10, KI10 and
KS10. The DAIMOS operating-system and boot-backed native toolchain
integration suites belong in `../daimos-testkit`, not here.

## Compile project C sources to assembly

```sh
export PDP10_PREFIX="$HOME/cross"
./run-source-tests.sh --list-only
./run-source-tests.sh -j8
./run-source-tests.sh --resume -j8
./run-source-tests.sh --source das/das.c --compiler gcc --cpu pdp6 --opt os
./run-source-tests.sh --project misc,special --resume
./run-source-tests.sh --source misc/kcc-dimode-storage-v1 \
    --source special/gcc-packed-halfword-readback-v1 --resume
```

`run-source-tests.sh` compiles target/shared Git-tracked `.c` files in the sibling
`kcc`, `das`, `pdp10-tools` (also named `daimos-tools`) and `DAIMOS`
checkouts. Both compilers target PDP-6, KA10, KI10 and KS10, with KCC
opt/noopt and GCC O0/O1/O2/Os: 24 compilations per source. It emits assembly
only; no assembler, linker, emulator or runtime archives are required.
Native KCC and DAS build personalities and shared DAIMOS include paths
are supplied. Host-only tools are excluded by the ordered, build-graph-based
rules in `manifests/source-project-policy.tsv`. Shared native OVLPACK and
SIXMD code remains selected; OVLPACK uses its native I/O declarations.
Explicitly requesting an excluded host source reports an error. Real
compilation errors in selected target sources remain failures. This is a compilation sweep,
not an OS build or runtime qualification.

`manifests/source-native-options.json` records baseline build defines and
the required personalities for conditional native sources: KINIT configuration
and VERSION, PURE helpers, DSH overlays and the TR selection of the shared
`native_tools.c` input. Options are preserved in each `command.json`; a source
sweep does not imply coverage of every OS configuration or multi-program variant.

Both compilers use the existing `stdio.h`, `time.h` and `sys` declarations
from `$PDP10_PREFIX/lib/kcc/include` (falling back to `kcc/self/include`).
The runner links these files into `shared-include/` inside its output tree;
it does not copy headers or change the installed toolchain. Compiler-owned
type headers such as `stdarg.h`, `stddef.h` and `limits.h` remain separate.
The shared header paths and timestamps are recorded in `command.json`, so
changes invalidate affected compilation checkpoints on resume. This supplies
declarations for assembly generation; it does not add a hosted GCC runtime.

The default `--project all` also exports assembly from registered misc tests
(`enabled=yes`) and special tests (`enabled=manual`). Use
`--project kcc,das,pdp10-tools,DAIMOS` for project C sources only, or
`--project misc,special` for standalone exports only. Exact inputs can be
mixed with repeatable `--source PROJECT/path.c`, `--source misc/ID` and
`--source special/ID`. `--list-only` lists both compilation cells and export
roots without running generators or requiring installed compilers.

Standalone exporters run only scripts carrying the `sources-only: supported`
contract. Their required compiler flags, CPU targets and optimization profiles
are preserved; `--compiler`, `--cpu` and `--opt` filter project C cells only.
Exports retain each adapter's original filenames and do not invent unsupported
compiler/CPU combinations. Fixed-word assembly generators are included too.
Unadapted roots are reported as skipped, and native DAIMOS toolchain roots
remain deferred. No runtime test, assembler, linker or emulator is dispatched.

`standalone/manifest.tsv` records each export's scope, ID, status, assembly
count and output directory. Its output directory contains the `.s` files,
`command.json` and `generation.log`; shell logs trace the actual compiler
commands. This manifest sits beside the project compilation `results.tsv`.
`--resume` reuses successful exports only when their input fingerprint and
assembly content hashes match. Checkpoints are written after each successful
export, so completed exports survive an interrupted invocation. Failed and
missing exports are retried into fresh directories. Repository input timestamps,
compiler installation metadata and the environment invalidate saved exports;
start fresh after changing external headers or other untracked dependencies.

All outputs default to `workdir/source-compile-current/`. Each source/profile
directory retains `unit.s` on success, `compile.log`, `command.json` and an
atomically written `status.json` checkpoint;
`results.tsv` records every selected compilation, including timeouts and
missing assembly output. The command exits nonzero if any compilation fails.
`--resume` reuses successful selected cells with nonempty artifacts and the
same command, provided the source and compiler are no newer than the assembly.
It retries failures, timeouts, missing/corrupt checkpoints and incomplete cells,
and includes reused passes in the new summary. Existing successful rows in
older `results.tsv` files seed missing checkpoints automatically. Keep the
same `--out-dir` and selection options when continuing a sweep. After changing
included headers or other inputs not represented by the command, start fresh.

Without `--resume`, rerunning recompiles selected cells and replaces the summary; it removes
stale assembly for those cells before compiling. Other cells' artifacts can
remain from earlier selections, so use the current summary as the inventory.
Use `--project`, `--compiler`, `--cpu`, `--opt` and repeatable `--source`
filters for focused runs, `--timeout` for the per-compile limit (180 seconds
by default), and `--repos-root` for another checkout parent. `--list-only`
needs no installed compiler. `--out-dir` selects another output directory.

## Run the compiler matrix

```sh
export PDP10_PREFIX="$HOME/cross"
export TMPDIR="${TMPDIR:-$HOME/tmp}"
mkdir -p "$TMPDIR"
./run-tests.sh --list-only
./run-tests.sh -j20
```

All ten registered emulator backends are selected by default.
SIMH covers all four CPUs; AAP covers PDP-6, PCjs KA10, PDP10-JS KI10,
and KLH10, KLH10-ITS and TS10 KS10. The Verilator references are
pdp6-rtl (Type 166 APR, Type 162 fast memory and Type 161C core),
ka10-rtl-ma10 and ka10-rtl-161c. KL10 and KX10 are not enabled.
Backends run sequentially with the requested number of parallel workers.
Install the three RTL models and their daimos-tools adapters first;
an unavailable model or rejected guest is a failure, not a pass.
For the current PDP-6/KA10 scope, use --cpu pdp6,ka10.

GCC optimization levels are O0, O1, O2 and Os; KCC has optimized and
unoptimized profiles. Native, base and PDP-10 target families are
selected where supported. The PDP-10 family does not target PDP-6.
Code-generation and negative-compilation cells run once in the SIMH
stage, without launching an emulator. Alternate backends execute
only semantic tests. Semantic tests must produce a main entry point;
missing main is a test policy failure, not a successful runtime test.

`COMPILER_MATRIX.tsv` defines active compiler cells. Current selection:
2026-12-14 list-only selection: 136834 SIMH cells, 243473 cells
across all seven backends; 2739 matrix sources. Recount with the
current runner rather than relying on a dated total.
A scheduled cell is not evidence that it passed.

```sh
./run-tests.sh --emulator simh -j20
./run-tests.sh --compiler kcc --cpu pdp6 --opt noopt -j4
./run-tests.sh --kind codegen --compiler gcc -j4
./run-tests.sh --emulator simh --cell-file failures.tsv -j4
```

To generate assembler sources without assembling, linking or running any
emulator, use:

```sh
./run-tests.sh --sources-only --compiler gcc --cpu pdp6,ka10 -j4
./run-tests.sh --sources-only --source tests/semantic/abi/varargs.c -j4
```

This mode uses the usual source, compiler, family, CPU and optimization
filters and compiles each selected cell once, including companion units.
It requires the selected compilers, but no `p10run`, emulator or runtime
archives. Standalone assembly fixtures are copied. Outputs are under
`<out-dir>-sources-v1/cells/*/asm/` (by default,
`workdir/full-sweep-current-sources-v1/cells/*/asm/`). Positive cells record
`kind=sources`, `status=compile_only`; these checkpoints are separate from
runtime results and are reused on restart while their outputs exist.
Deliberately invalid and diagnostic-only tests are excluded, including
codegen sources declaring an expected compilation failure. They remain in
the ordinary rejection/diagnostic suites. Runtime and codegen oracles are
not run. Preprocessor fixtures retain their
declared preprocessing action. `--list-only`, `--reset` and `--skip-failures`
also work in this mode. `--emulator` and runtime `--cell-file` replay cannot
be combined with `--sources-only`.

Separate-unit ABI tests use the ordinary semantic matrix. A
semantic-linkage entry declares one semantic-link-unit comment per
companion (repository-relative source plus explicit compiler:optimization
choices) and semantic-link-abi (currently normalized71).
The runner expands the independent per-unit choices, compiles all units
separately with the existing compiler helper, selects the shared base
target ABI, and records the ordered companion compiler/optimization
profiles in the cell identity. Existing one-companion profiles retain
their spelling. The companion source list is checked at restart.
The main compiler selects the freestanding libc; GCC uses the
normalized 71-bit libgcc selection and referenced KCC helpers are
retained when any unit needs them. These fixtures have no
mixed hosted-library calls. The --compiler/--opt filters select the
main unit; companion profiles are explicitly fixed by the test policy.

```sh
./run-tests.sh --cpu pdp6,ka10 --source tests/semantic/abi/varargs.c
```

The fixed-call, varargs, runtime-helper, aggregate-stack and relocation
entry points reuse the original assertion sources in misc/compat.
The runtime-helper fixture requires both a KCC and a GCC provider
in the same link. All 378 ABI cells across six PDP-6/KA10 backends
pass with KCC opt/noopt and GCC O0/O1/O2/Os main units and explicit
KCC opt/GCC O1 companion choices. The original KS10 special suites
are retained outside the current work scope.

Optimization comparisons can reuse an existing matrix archive without
compiling or executing any guest again:

```sh
python3 tools/audit-optimization-quality-v3.py --run-dir "$RUN" \
    --size-only --out-dir "$AUDIT"
```

Repeat --run-dir for other backend output directories. The auditor
sums primary and declared companion object extents and reads the
linked resident extent. The fixed companion profiles and digests,
runtime archive and successful named oracle must match. --size-only
requires correctness and memory gates but does not claim timing or
stack acceptance. Without it, timing remains required; ordinary
KA10 RTL IT0 profiles are supported with distinct MA10/161C identities.
See OPTIMIZATION-QUALITY-P10PERF-20261202-V3.MD in pdp10-doc.
The existing 391-cell archive yields 384 C cells and 318 comparisons:
all correctness pairs pass; 77 object and 77 resident size rule
violations remain. The 108 KA10 RTL C cells yield 90 timing
comparisons, 70 passing and 20 rule violations. No extra guest run.

For optimization triage, reuse the Policy auditor and generate a report
of every failure, exact/near-equal measurement, unverified comparison,
and primary assembly diff:

```sh
python3 tools/report-optimization-quality.py --run-dir "$RUN" \
    --out-dir "$REPORT" --near-pct 5
```

Repeat `--run-dir` for separate backend archives, or use `--audit-dir`
with existing combined auditor output. Near-equality (absolute percent
change from baseline) is diagnostic only; existing Policy remains in
force. The report includes target object/resident words, measured guest
ticks, peak stack, and exact primary assembly file comparisons. See
`report.md`, `failures.tsv`, `similar.tsv`, `unverified.tsv`,
`failed-cells.tsv`, and `diffs/` in the output directory.

Successful checkpoints are reused on restart. Failures are retried by
default. The normal strict exit policy is required for acceptance.
The optional ice-only exit policy is for triage: ordinary failed cells
remain recorded even if the command exits successfully. Neither a
list-only count nor a successful triage exit establishes a passing sweep. Each emulator has a separate checkpoint directory. A changed
matrix kind invalidates old checkpoints for the affected cells; old
semantic compile-only checkpoints are not runtime success evidence.
Use `--help` for current filters, `--reset`, `--skip-failures` and output
selection. Exact failure-cell replay requires one explicit emulator
and a list of cells still registered in the current matrix.
Do not change the installed toolchain during a sweep.
Timeout and other runner controls are described in `history/parallel-cells.md`.

## Special tests

Both standalone runners accept `--sources-only`:

```sh
./run-misc-tests.sh verify --sources-only
./run-misc-tests.sh run-id aap-batch-byte-access --sources-only
./run-special-tests.sh run kcc-pdp6-rounded-fp-boundaries-v2 --sources-only
./run-special-tests.sh run-all --sources-only --out-dir "${TMPDIR:-$HOME/tmp}/special-asm"
```

The mode only runs tests explicitly adapted to generate sources. It preserves
their compiler flags and profiles, retains `.s` files, and stops before
assembly, linking or emulator execution. Currently supported are the 34
shared AAP batch generators and seven compiler regressions: VLA varargs,
KCC DImode storage, rounded-FP boundaries, hardware FP case 9, float literals,
GCC packed-halfword readback and 9-bit data sections. AAP exports contain the
original fixed-origin guest words as `.org`/`.word` assembly.

Other selected tests are reported as `SKIPPED` and are never launched.
No runtime libraries or emulator builds are prepared. Exact manual selections
remain explicitly gated, and native DAIMOS roots remain excluded. Source-only
`run-all` selects the current manual registry; the reviewed-root contract
continues to gate runtime `run-all`. The default output directory is
`workdir/special-sources-current`; `--out-dir` overrides it. Each invocation
creates fresh output directories and writes `manifest.tsv` with each test's
`generated`, `skipped` or `failed` status, assembly count and output path.
These are source-generation results, not test passes. Exit status is 1 on
generation failure, or 2 if no selected test supports generation.

Additional standalone scripts can opt in with `# sources-only: supported`
within their first eight lines. They must honor `P10TK_SOURCES_ONLY_DIR`,
write their assembly there and return before assembling, linking or executing
guests. Shell scripts can use `pdp10_test_workdir` and `pdp10_sources_only`
from `tools/pdp10-env.sh`.

`SPECIAL_TESTS.tsv` registers current standalone regression suites.
Source-located diagnostic assertions are special tests rather than
matrix cells. Hardware references participate in the ordinary semantic
matrix; the special registry retains precise interrupt, protection,
register, timing and negative controls that C execution does not
replace. The hardware-reference suite is enabled for both CPUs and
requires both KA10 memory models, not an ambient single-model override.

```sh
./run-tests.sh --cpu pdp6,ka10 --list-only
./run-tests.sh --emulator pdp6-rtl --cpu pdp6
./run-tests.sh --emulator ka10-rtl-ma10 --cpu ka10
./run-tests.sh --emulator ka10-rtl-161c --cpu ka10
./run-misc-tests.sh hardware-reference
```

The PDP-6/KA10 list-only selection on 2026-12-17 contains 146420
cells across six backends, including 50982 RTL cells. Eight selected
KCC semantic cells and the PDP-6 registered reference test pass on
Charybdis. This is initial integration evidence, not a complete sweep.
The PDP-6 RTL adapter admits ordinary executive BLT as well as scalar
execution; traps, I/O, XCT, unqualified control states and out-of-image
execution remain rejected. Both reference models retain the bounded
16K memory limit. The current PDP-6/KA10 selection is 146811 cells
(51149 RTL); selection is not evidence of full execution.

```sh
./run-misc-tests.sh run-id test-diagnostic-oracles
./run-misc-tests.sh list-manual
./run-misc-tests.sh run-id p10run-backends --manual
./run-misc-tests.sh das-fast
./run-misc-tests.sh pdp10-tools
```

Standalone assembly guests are ordinary semantic-assembly entries
in COMPILER_MATRIX.tsv, with native CPU admission columns, compiler
selector asm and optimization none. They do not invoke a C compiler.
The fixture declares semantic-expect and semantic-step-limit; both a
successful readback and actual HALT are required. The runner uses the
existing isolated bare-machine runtime prefix and normal checkpoints.

```sh
./run-tests.sh --cpu pdp6,ka10 --compiler asm
./run-tests.sh --cpu pdp6 --source tests/semantic/kcc-pdp6-negative-fp-runtime-v1.c
```

The original ASH/ASHC boundary/flag source is admitted on PDP-6 and
KA10 (seven CPU/backend combinations PASS). The manual arithmetic-shifts
suite retains the other CPU boundaries and trap cases, not the four
duplicate software executions. The asm-minimal calibration remains
special because it compares original objects, image sizes and timing.
The PDP-6 negative rounded-FP runtime source now runs as ordinary KCC
native opt/noopt cells (six PASS); its duplicate shell wrapper is
retired with its original Git identity and hash. The current combined
ABI, runtime and ASH selection passes 391/391 cells across six backends.
No complete compiler matrix sweep is implied.

Manual roots require explicit selection or the manual dispatcher.
`./run-special-tests.sh list` lists those roots.
`./run-special-tests.sh run ID` executes one; `run-all` executes
all eligible manual roots only when the reviewed manual-root contract
matches the registry. The current contract is stale (52 reviewed rows,
1005 manual registrations); aggregate dispatch is refused pending review.
Use explicit selection for an individually reviewed root with its required
matched compiler/runtime prefix and documented prerequisites. `run-misc-tests.sh verify` runs
the enabled verify, compatibility and validation groups, not just
static inventory checks.

Runtime `run-all` saves passing roots after each test. Continue an interrupted
run, retrying failed and unfinished roots, with:

```sh
./run-special-tests.sh run-all --resume
```

Progress defaults to `results/special-tests/state.json`; use
`--state-file PATH` on both invocations for a separate run. Plain `run-all`
starts fresh. Resume still requires the reviewed manual-root contract to
match, and changed registrations run again. After changing test sources,
compilers or runtime settings, start fresh: saved passes do not track those
changes. Resume applies only to runtime `run-all`, not source export or
individual test selection. Runs started before resume support was added
have no saved progress.

The canonical manual P10PERF tests include `p10perf-source`,
`p10perf-dskfa`, `p10perf-ks10-seq`, `p10perf-ks10-rtl`,
`p10perf-dskfa-rtl`, `p10perf-dskfa-rtl-paged` and
`p10perf-dskfa-report`. The source and DEC replay tests can run
synthetic checks without external source data; full original-listing
and RTL checks require local source/ROM/extraction inputs as described
by --help and pdp10-doc/TOOLCHAIN/P10PERF-KS10-DSKFA.MD.
Use the canonical extraction and system Verilator/Icarus. The unpaged
T-clock test is independent of the current paged MOS/refresh model. The
model-specific KS10 module tests share `tools/p10perf_ks10_testlib.py`.
The paged-adapter test requires `--write-test bus` or `--write-test local`
with the corresponding prepared RTL. Translation and MOS paging are
separate fixtures. See P10PERF-KS10-CACHE-AND-MEMORY.MD in pdp10-doc.

Optional source overrides: `KCC_REPO`, `DAS_ROOT`,
`DAIMOS_TESTKIT_REPO` and `PDP10_TOOLS_REPO`.
The last defaults to `../daimos-tools`.

The host registry, runner-accounting, codegen-oracle and KCC diagnostic
capture/rejection tests have canonical unversioned IDs. The independent
`pdp10-tools` suite builds a clean committed source snapshot once and
passes all eight current tool cases. CSIX belongs to DAIMOS: `run-id
csix-host` builds the host converter from that repository and executes
the original independent round-trip and refusal fixture. The source
located diagnostic test (`run-id test-diagnostic-oracles`) passes five
real compiler probes; the three historical originals are restored under
refs/gcc-diagnostics with their existing SHA256 identities.

UTF-9 host conversion and PDP-6 runtime coverage are optional external
implementation tests, not in-tree tool-build requirements. They are
retained as explicit manual roots; no compiler or converter assertion
is removed. Supply the actual external executable/source paths:

| Manual root | Required environment variables |
| --- | --- |
| utf9-file | UTF9_FILE |
| utf9-s6rec | UTF9_FILE, UTF9_S6REC, CSIX |
| s6rec-utf9 | UTF9_S6REC, S6REC_UTF9, UTF9_FILE |
| utf9-pdp6-runtime | UTF9_CODEC_SOURCE (codec source with header) |

Use `./run-misc-tests.sh run-id ID --manual`. Missing prerequisites
fail explicitly. No implementation execution or release qualification
of these four roots is claimed. They have not been added to the
reviewed aggregate manual-root contract.

The canonical direct AAP hardware roots (pulse-cancel, carry-timing,
memory-latency, dectape-motion, instruction-reference, apr-device-layout)
pass with current source. The direct instruction reference executes 364
probes. The 34 canonical AAP instruction batch roots execute 2900
independent cases via a shared test-only direct APR pulse observer and
the existing native batch loader. All 2900 pass both the original and
consolidated oracles on the same measured traces. The separate
instrumentation root passes 20 cases / 60 executions; the static
coverage inventory retains the same 177 family labels. The removed
production console tracing is not restored. See pdp10-doc
TOOLCHAIN/P10PERF-PDP6-INSTRUCTION-REFERENCE.MD.

## Inventory and preflight

```sh
python3 tools/audit-test-inventory.py
python3 tools/audit-script-ownership.py
python3 tools/audit-raw-p10run.py
python3 tools/test-registered-fixture-integrity.py
python3 tools/test-testkit-boundary.py --require-cross
```

Current audit status (2026-12-15): inventory PASS (0 unowned test
sources; 146 companion sources), script ownership FAIL (102 scripts reported both without a
registered root and unconnected), raw p10run ownership PASS (85
classified), cross-repository boundary PASS (zero problems).
Registered fixture integrity PASS (1645 scripts, 2739 C-source
entries, 375 quoted includes). The canonical boundary audit preserves original transfer hashes.
The final native DLINK checkpoint replay was replaced by the current
DAIMOS guest capacity test, preserving its original inputs and assertions.
These are static results, not compiler or guest execution. See TODO.md.
The registered manual native-pointer-wrap and native-frame-address suites
reuse the existing typed-wrap oracle and guest harness; see TODO.md for
the qualified private toolchain and exact execution counts.
The manual native-paired-division suite preserves three distinct
source forms and both original unsigned vector tables; see
refs/paired-division/README.md. The manual native-modular-multiply
and native-narrow-slot suites retain the original arithmetic and raw
pointer cases; see refs/modular-multiply/README.md.
The manual native-truncation suite retains the exact original matrix
fixture and both integer ABIs. The native-storehi suite reuses the
original named-pattern length, result and physical-access oracles;
its printer checks require GDB with a debug-enabled cc1.

Every source under tests must have an active matrix cell or a named
special-test/companion owner. Every test script must be registered or
have a current delegated owner. Retired originals, old version-paired
phase runners, historical evidence replayers and unused archived
test-source copies are not part of the current inventory.
Active upstream-origin tests and genuinely used fixtures remain.
The retired-campaign-scripts.tsv manifest records original Git revision,
SHA256, historical result manifest and current suite where applicable.
Retired revision-bound drivers can be recovered with git show REV:PATH;
they are not current execution evidence.

`tests/` contains compiler and ISA sources; `misc/` contains special
suites; `tools/` contains runners and host checks; `support/` and
`refs/` contain required test inputs. Some earlier result manifests
and reports remain for failure diagnosis, not automatic execution.
The authoritative project documentation is in `../pdp10-doc/TOOLCHAIN/`.
See `TODO.md` and `errors.md` for unresolved compiler issues.
