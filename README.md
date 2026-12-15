# PDP-10 compiler, assembler and CPU testkit

Current compiler and toolchain regressions for PDP-6, KA10, KI10 and
KS10. The DAIMOS operating-system and boot-backed native toolchain
integration suites belong in `../daimos-testkit`, not here.

## Run the compiler matrix

```sh
export PDP10_PREFIX="$HOME/cross"
export TMPDIR="${TMPDIR:-$HOME/tmp}"
mkdir -p "$TMPDIR"
./run-tests.sh --list-only
./run-tests.sh -j20
```

All seven registered emulator backends are selected by default.
SIMH covers all four CPUs; AAP covers PDP-6, PCjs KA10, PDP10-JS KI10,
and KLH10, KLH10-ITS and TS10 KS10. KL10 and KX10 are not enabled.
Backends run sequentially with the requested number of parallel workers.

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

`SPECIAL_TESTS.tsv` registers current standalone regression suites.
Source-located diagnostic assertions are special tests rather than
matrix cells.

```sh
./run-misc-tests.sh run-id test-diagnostic-oracles
./run-misc-tests.sh list-manual
./run-misc-tests.sh run-id p10run-backends --manual
./run-misc-tests.sh das-fast
./run-misc-tests.sh pdp10-tools
```

The registered manual assembly suites are arithmetic-shifts (existing
ASH/ASHC result, overflow and trap fixtures) and asm-minimal (existing
75-input, three-variant calibration). Use run-id ID --manual. Select a
matched compiler-runtime prefix as required by the existing dispatcher.
The installed emulator set currently fails eight of ten ASH cells;
explicitly selected corrected private candidates pass ten of ten.
The assembly calibration passes nine of nine native executions.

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
