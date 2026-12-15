# Truncation regression replay

Run ./run-misc-tests.sh run-id native-truncation --manual with
a matched compiler/runtime prefix. All four historical comparison
drivers used the exact current matrix fixture
tests/semantic/regression/gcc-pdp6-trunc-compare-v1261.c.
The original source digests and historical report bindings are
recorded in provenance.json. No new C fixture is required.

The registered suite retains the original base/PDP-6,
native71/raw72, O1/O2/Os, SIMH/AAP execution domain.
The historical compiler-pair results remain evidence and are
not current performance qualification.
