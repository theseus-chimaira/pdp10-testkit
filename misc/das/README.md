# DAS tests

This directory owns DAS assembler regressions.  Generic DAIMOS host-tool
regressions live under `misc/tools`; the assembler source tree contains
build/install logic only.

Run the fast suite with:

    make PDP10_PREFIX=/usr/local DAS_ROOT=../das test-das-fast

Run the complete suite with:

    make PDP10_PREFIX=/usr/local DAS_ROOT=../das test-das

Build and verify the current native DAS/DOVL02 pair with:

    python3 tools/run-misc-suites.py das-native

Set PDP10_PREFIX, DAS_ROOT and DAIMOS_REPO to the current toolchain
and source checkouts. Native OS guest execution belongs to daimos-testkit.
The former native DAS1/DAS2 launch-chain tests are retired.

`DAS_ROOT` must name a DAS source checkout.  The testkit builds the host tools
there before running the suite.  Set `TMPDIR` to a writable temporary directory;
the DAS tests do not assume `/tmp` exists.  Tests keep their temporary output
outside the DAS source tree.
