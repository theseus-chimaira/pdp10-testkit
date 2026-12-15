# Paired division regression fixtures

Run ./run-misc-tests.sh run-id native-paired-division --manual with
the matched compiler/runtime prefix. The original signed fixture
and both unsigned fixture variants were recovered from the report
artifacts whose SHA256 identities are recorded in the historical
manifests. The only unsigned source change is the included header
filename. Both original vector tables are retained separately.
See provenance.json for the original source and report digests.

The signed witness has 62 vectors, the first unsigned witness 110,
and the constant-divisor variant 121. Do not merge the latter two:
the extra functions may affect allocation and code generation.
Replay uses the existing typed-wrap guest helper, base/PDP-6,
native71/raw72, O0/O1/O2/Os and SIMH/AAP. All 96 actual guest
executions passed on the matched private prefix on 2026-12-14.
Historical compiler-pair instruction counts are not current
performance qualification; those original reports remain unchanged.
