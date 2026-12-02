# Compiler optimization performance testing

Status: 2026-12-03. Scope: GCC and KCC on PDP-6, KA10, KI10,
KS10 and eventually KL10.

## Objective

Use p10perf to evaluate compiler optimization quality on actual
executed guest programs. Reliable relative performance measurements
are more important than exact historical elapsed times. Historical
processor and peripheral simulation is a means of validating timing
models, not the primary development objective.

Compiler and assembler correctness has precedence over optimization.
A smaller or faster program is not an improvement if it fails its
semantic oracle. Optimize resident RAM consumption first, execution
speed second, and disk consumption third. Avoid feature creep: extend
processor timing coverage according to actual compiler workloads.

## Processor readiness

| Processor | Status | Remaining compiler-oriented work |
| --- | --- | --- |
| PDP-6 | Ready for supported workloads | Expand compiler benchmark coverage |
| KA10 | Mostly ready; installed nominal model v3 | Measure compiler-generated coverage and close important gaps |
| KI10 | Partially ready; installed nominal model v2 | Improve discrimination of arithmetic and fetch timing |
| KS10 | Reference validation advanced; production integration incomplete | Implement a dynamic comparison-capable model |
| KL10 | Reference proxy only | Extend after the preceding processors are usable |

### PDP-6

The AAP backend already measures logical scheduler ticks, outer
instruction intervals, per-opcode costs, memory requests and peak
AC17 stack depth. The optimization-quality v3 auditor combines these
with object and linked resident sizes and semantic checkpoints.

No immediate additional circuit-level processor modeling is needed.
Run representative compiler workloads and investigate discrepancies
that change optimization decisions or expose correctness defects.

### KA10

The installed p10perf-ka10-v3.cjs model supports nominal comparisons
with complete timing coverage. Common integer instructions, address
calculation, multiply/divide, byte operations, BLT, a floating subset,
JFFO and JRA have verified paths.

Use actual GCC and KCC output to identify frequently executed
unpriced instructions. Extend these paths before rare or obsolete
instructions. Unsupported floating configurations, paging and other
unmodeled cases must remain explicit. UFA and DFN are not implemented
by the installed PCjs CPU; pricing them alone would not fix execution.

### KI10

The installed p10perf-ki10-v2.cjs model covers ordinary integer
operations and verified byte, BLT, division, floating and double-word
paths. It preserves DEC's published timing ranges and separately
models instruction-fetch overlap.

Broad ranges can make a compiler comparison inconclusive. For
example, IMUL has a nominal execution range of 3470..6380 ns.
Prioritize operand-dependent multiply/divide costs and relevant
shift and fetch-overlap behavior when actual workloads demonstrate
that the present ranges cannot resolve an optimization decision.
Do not collapse a range to an arbitrary midpoint or claim speedup
from overlapping intervals.

### KS10

Highest outstanding timing integration priority. The uniform v10
finite-loop reference experiment passed all 123 printed DSKFA cases
and both hidden baselines; 99 cases are within 1.5 percent of the
historical reference and 118 within 5 percent. The private v11
experiment also executed the original one-second TIMEX/ITRCLK
measurement for MOVEI, obtaining 1217 ns versus DEC's 1220 ns.

These results validate the selected experimental RTL configurations,
not the installed native execution backend. The current p10perf KS10
reference proxy explicitly refuses elapsed-time comparisons.

Transfer the verified timings and relevant operand/address/cache
semantics into a fast dynamic backend for routine compiler testing.
Use the private RTL and diagnostic traces as independent validation
references. Do not treat DSKFA corrected loop averages as universally
applicable per-instruction costs or silently assume all cache and
memory configurations are identical.

Require actual guest results, reproducible timing, coverage accounting
and same-workload comparison tests before enabling production
comparisons. Mark unsupported paths unpriced. Keep the remaining
historical UUO, peripheral, interrupt, DMA and exact memory-controller
timing work deferred unless a compiler workload requires it.

### KL10

Proceed after the PDP-6, KA10, KI10 and KS10 compiler-facing
measurement path is usable. Follow the same workload-driven method;
do not pursue exhaustive historical calibration as a prerequisite.

## Metrics and acceptance

| Metric | Priority | Interpretation |
| --- | --- | --- |
| Linked resident words | Highest | Initialized image plus reserved BSS |
| Peak stack words | Highest | Observed valid stack high-water mark |
| Object words | High | DOBJ text, data and BSS |
| Execution time | High | Same-model logical ticks or nominal timing |
| Memory requests | Diagnostic | Access demand, not elapsed time |
| Executed instruction count | Diagnostic | Helps explain code-generation changes |
| Disk/container size | Secondary | Report separately from resident RAM |

Reserved stack already included in BSS must not be added again to
linked resident words. Peak stack is a separate measurement, not
total physical RAM or heap usage. Missing stack evidence is not zero.
Extend equivalent stack and memory-access profiling to KA10, KI10
and KS10, with backend-specific validation of the measurement
semantics.

Compare only successful semantic runs of equivalent workloads with
matching input/output oracles, runtime libraries, processor and
memory configuration, and timing-model identity. Record compiler,
source and option provenance for new measurements. Historical reports
without such hashes have weaker provenance.

Use the existing testkit acceptance gates: object size, linked size
and measured stack must not grow, and execution time must not
increase by default. Equality is allowed unless strict improvement
is explicitly requested. Any accepted speed/memory tradeoff must be
explicitly justified; do not silently relax the gates.

Keep incomplete timing coverage and uncertain comparisons distinct
from a measured pass or regression. In particular, an inconclusive
KI10 timing interval is not a successful speed comparison. Do not
compare different processor model identities or claim physical
hardware accuracy from nominal estimates.

## Development priorities

1. Integrate a comparison-capable KS10 timing model into production
   p10perf, validated against the existing reference evidence.
2. Run representative GCC and KCC optimization benchmarks on PDP-6,
   KA10, KI10 and KS10. Use existing registered semantic fixtures
   and optimization configurations, including arithmetic, bit
   operations, memory access, calls and stack usage.
3. Rank unpriced instruction paths by dynamic workload frequency.
   Extend coverage and timing precision only where they materially
   affect optimization decisions; prioritize compiler/assembler bugs.
4. Extend validated stack and memory-access measurements to the
   remaining three backends.
5. Generalize the existing optimization-quality auditor to all four
   processors, preserving semantic, provenance and RAM gates.
   Regenerate comparison baselines whenever model identities change.
6. Extend the same compiler-oriented measurement infrastructure to
   KL10.

The completion criterion is a reproducible compiler optimization
comparison workflow on supported workloads, with transparent
limitations and actionable size, stack and execution results.
Exhaustive reproduction of historical hardware is not required.

## Existing workflow

Use the installed utilities under PDP10_PREFIX. Enable profiling
explicitly; normal guest execution remains unaffected. Use a new
versioned work directory for each run.

Example focused PDP-6 KCC comparison:

```sh
export TMPDIR=${TMPDIR:-$HOME/tmp}
mkdir -p "$TMPDIR"
D=$(mktemp -d "$TMPDIR/optimization-regression-v3.XXXXXXXX")
P10PERF_AAP_V3=1 P10_AAP_INTERLEAVE_V1=0 ./run-tests.sh \
    --emulator aap --compiler kcc --family base --cpu pdp6 \
    --opt opt,noopt --kind semantic \
    --source tests/semantic/regression/pdp10-wide-arithmetic-operators-v1.c \
    --out-dir "$D/run-v3" -j1
python3 tools/audit-optimization-quality-v3.py \
    --run-dir "$D/run-v3-aap-v1" --require-stack \
    --out-dir "$D/audit-v3"
```

For GCC, select the registered compiler families and optimization
levels (for example, o0,o1,o2,os where supported). Do not combine
interleaved and non-interleaved PDP-6 timing measurements.

KA10 profiling uses P10PERF_KA_V1=1 with the PCjs backend;
KI10 uses P10PERF_KI_V1=1 with the pdp10-js backend.
Use p10perf report for individual reports and
p10perf compare --same-workload for compatible complete profiles.
The v3 optimization-quality auditor is currently PDP-6-specific;
the cross-processor auditor is planned, not implemented.

## Detailed technical documentation

The canonical processor and tool implementation documentation remains
in pdp10-doc/TOOLCHAIN. This file defines the testkit's compiler
performance scope, acceptance policy and development priorities.

Relevant documents:

- OPTIMIZATION-QUALITY-P10PERF-20261202-V3.MD
- P10PERF-KA10-KI10-INTEGRATION-20261202-V2.MD
- P10PERF-KS10-DSKFA-UNIFORM-V10-20261202-V1.MD
- P10PERF-KS10-DSKFA-RESULTS-20261202-V3.TSV
- P10PERF-KS10-TIMEX-FULL-20261202-V1.MD
- P10PERF-KL10-REFERENCE-PROFILE-20261202-V1.MD
