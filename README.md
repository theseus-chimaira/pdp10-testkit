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
136282 SIMH cells, 242361 cells across all seven backends.
A scheduled cell is not evidence that it passed.

```sh
./run-tests.sh --emulator simh -j20
./run-tests.sh --compiler kcc --cpu pdp6 --opt noopt -j4
./run-tests.sh --kind codegen --compiler gcc -j4
./run-tests.sh --emulator simh --cell-file failures.tsv -j4
```

Successful checkpoints are reused on restart. Failures are retried by
default. Each emulator has a separate checkpoint directory. A changed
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
./run-misc-tests.sh run-id test-diagnostic-oracles-v1
./run-misc-tests.sh list-manual
./run-misc-tests.sh run-id p10run-backends-v1 --manual
./run-misc-tests.sh das-fast
./run-misc-tests.sh pdp10-tools
```

Manual roots require explicit selection or the manual dispatcher.
`./run-special-tests-v1.sh list` lists those roots.
`./run-special-tests-v1.sh run ID` executes one; `run-all` executes
all eligible manual roots. Some need a particular installed target or
additional documented prerequisites. `run-misc-tests.sh verify` runs
the enabled verify, compatibility and validation groups, not just
static inventory checks.

Optional source overrides: `KCC_REPO`, `DAS_ROOT`,
`DAIMOS_TESTKIT_REPO` and `PDP10_TOOLS_REPO`.
The last defaults to `../daimos-tools`.

## Inventory and preflight

```sh
python3 tools/audit-test-inventory-v2.py
python3 tools/audit-script-ownership-v6.py
python3 tools/audit-raw-p10run-v2.py
python3 tools/test-registered-fixture-integrity-v1.py
python3 tools/test-testkit-boundary-v1.py --require-cross
```

Every source under tests must have an active matrix cell or a named
special-test/companion owner. Every test script must be registered or
have a current delegated owner. Retired originals, old version-paired
phase runners, historical evidence replayers and unused archived
test-source copies are not part of the current inventory.
Active upstream-origin tests and genuinely used fixtures remain.

`tests/` contains compiler and ISA sources; `misc/` contains special
suites; `tools/` contains runners and host checks; `support/` and
`refs/` contain required test inputs. Some earlier result manifests
and reports remain for failure diagnosis, not automatic execution.
The authoritative project documentation is in `../pdp10-doc/TOOLCHAIN/`.
See `TODO.md` and `errors.md` for unresolved compiler issues.
