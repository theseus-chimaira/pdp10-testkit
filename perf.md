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

For GCC Os and O2, equal resident image size is resolved by measured
execution speed: prefer the faster qualified form in either level,
subject to the existing independent stack, correctness and absolute
regression checks. Os also prefers lower peak stack, including at equal
time; do not increase stack to obtain a speed tie-break win. Use
like-for-like profiles and assembler modes.
Relative ranks remain diagnostic; do not slow or inflate another level.
See pdp10-doc/TOOLCHAIN/GCC-PDP6-PHASE-H-ADDRESSING.MD for the policy.

Timing evidence gate: SIMH SHOW TIME deltas are screening diagnostics,
not an instruction-cost or compiler-speed acceptance metric. Before
classifying a speed anomaly as measured, replay the identical semantic
workload using the applicable p10perf model and require matching model
identity, complete priced intervals, successful readback/HALT, matching
ABI/runtime and fixed companion inputs. Use p10perf compare for the
cost comparison. PDP-6 logical ticks and KA10 nominal ns are distinct
domains. Missing cost or stack evidence remains unverified; do not
infer peak stack from reserved BSS or change relative ranks by padding.

## Processor readiness

| Processor | Status | Remaining compiler-oriented work |
| --- | --- | --- |
| PDP-6 | Complete timing for sampled base/native workloads | Establish compiler-emittable form coverage |
| KA10 | v6: 190/190 sampled native cells fully priced | Source-complete instruction-form inventory and remaining operand paths |
| KI10 | v6: 220/220 sampled native cells fully priced | Source-complete instruction-form inventory and remaining operand paths |
| KS10 | Opt-in RTL timing backend; sampled base/native workloads pass | Establish compiler-emittable form coverage |
| KL10 | Reference proxy only | Extend after the preceding processors are usable |

### PDP-6

The AAP backend already measures logical scheduler ticks, outer
instruction intervals, per-opcode costs, memory requests and peak
AC17 stack depth. The optimization-quality v3 auditor combines these
with object and linked resident sizes and semantic checkpoints.

No immediate additional circuit-level processor modeling is needed.
Compiler-price coverage is the current milestone. The expanded base
and native sweep passed all 720 selected cells (372 GCC, 348 KCC),
with 2,080,643 priced intervals and 136 observed opcodes. Evidence:
HOME/tmp/p10perf-pdp6-form-inventory-v1.azcdq9sQ/coverage-v1.json.
Observed coverage is not source-complete instruction-form coverage.

Direct price-form v1 measures 87 combinations of 18 opcodes with
register, core, indexed, single-indirect and immediate operands.
The probe checks the result, operand preservation or store result,
and the next PC. The committed TSV is a regression baseline for
the tested operands and memory configuration, not a complete price
table. The source-derived batch model identity matches the sweep.
The new source candidate extractor identifies 324 mnemonic spellings
across compiler targets in 128 hashed files. All 131 mnemonic spellings
in the 720 generated assembly files appear in that candidate set.
Target reachability, dynamically constructed mnemonics, assembler
rewrites, linked runtime objects and full operand-form coverage remain
open. The extractor explicitly reports source_complete=false.

The v2 inventory fixes label-only false matches (DMUL and EQV):
129 generated instruction spellings, not 131. All 129 have a
direct timing sample. The new price-control suite adds 3,825
unique samples covering conditional control, byte operations,
stack operations, BLT, all Boolean/halfword/logical-test variants,
shifts/rotations, moves and selected arithmetic/floating paths.
Together the two structured price manifests contain 3,912 rows
and 332 distinct opcode numbers. All 136 dynamically observed
compiler opcodes have direct samples; the 720-cell sweep is unchanged.

The samples are not exhaustive operand-form coverage. In particular
the new suite uses direct operands for most families, samples exact
positive floating arithmetic, and has not established signed arithmetic
and carry-dependent prices across all operands. Byte pointer indexing,
indirection, intermediate positions, stack address variants, BLT
memory/overlap variants, AC-field-specific control paths, exceptional
floating paths and compiler target reachability remain open.
Do not replace compiler costs with sampled opcode means.

Operand pricing v1 adds 16,208 independently checked samples:
3,920 ADD/SUB carry cases, 4,344 signed multiply/divide cases and
7,944 byte pointer cases. The cumulative structured dataset is
20,120 samples. The ADD/SUB oracle derives the longest generate/
propagate chain, with extra ticks max(0,20*n-15); the full 36-bit
chain adds 705 ticks. For the direct unit-indexed immediate case,
the effective-address addition adds a separate carry term.
All 3,920 samples match the model formula. A 56-row derived
manifest records the base and additional terms for the tested
address configurations, not a universal bound for arbitrary
indexed/indirect addresses.

The byte tests cover every valid direct position for widths
6,7,8,9,18,36, plus representative positions with independently
varied outer and inner indexing/indirection. Signed multiplication
and division cover ordinary valid-result IMUL/MUL/IDIV/DIV direct
and one-level indexed/indirect paths. IMUL overflow, divide errors,
memory-result MUL/DIV modes, arbitrary index values, further
floating and BLT classes and source reachability remain open.

Integer multiply/divide and exact floating pricing v1 add 47,208
validated rows: 11,112 multiplication, 5,232 division, and 30,864
floating samples. The cumulative dataset contains 67,328 sample rows
(including overlapping configurations across suites). All sixteen
integer multiply/divide opcode variants are covered, including memory
and both-result forms. An independent Booth partial-sum oracle checks
base + sum(165+carry for adds, 365+carry for subtracts) plus the
applicable EA carry term. The multiplier is the E operand. The
112-row component table records 56 multiplication fixed paths and
56 successful division fixed paths. Division still requires observed
AR subroutine intervals, rather than a static operand-only formula.
The floating suite checks exactly representable signed/zero results
for 24 opcodes, including register/memory/both-result modes and four
outer addressing configurations. Nonrepresentable results, long and
rounded-immediate forms, exponent exceptions, divide errors and
arbitrary index values remain outside these new samples. The source
inventory and scalar compiler cost policy remain unfinished.

Static division v2 predicts all 5,232 previous successful cases
and 5,376 new wide-operand cases exactly, without runtime timing
inputs. The 56 fixed-path components from multiply/divide v1 are
reused; the host reference models the non-restoring division steps,
carry costs and sign handling directly. Exceptional division and
noncanonical pairs are not certified.

Stack/transfer v1 adds 480 stack cases and 1,006 BLT cases, including
fast/core source and destination, overlapping forward copies, and
indexed/one-level-indirect addressing. The rounded add/subtract
suite adds 27,456 independently checked non-tie cases across six
opcodes. These add 34,318 verified rows, bringing the cumulative
structured dataset to 101,646 rows (overlapping suites included).

The earlier ideal-arithmetic rounding probe identified FMPR and
FDVR result discrepancies. The new Type 166 reference explains
both using the original DEC normalize-return and division flow.
The mathematical diagnostic remains manual and fails; it is not
a suitable hardware-result oracle for these paths.

FP166 v1 adds 55,296 validated floating multiply/divide sample
rows (12 ordinary opcode variants, 96 fixed path configurations)
for nonzero normalized inputs and nonexceptional exponents.
The independent reference constructs the product or finite
quotient/remainder, models the documented normalization loop,
and predicts the variable arithmetic and normalization ticks.
All predicted entry register states, final result words and
complete instruction intervals agree with AAP. The original
DEC F-67 volume 2 figures 4-10, 4-11 and 6-7 support the historical
low-word retention through rounding. No production CPU code
was changed; hardware fidelity beyond the examined paths is not
established. The former discrepancies must not be "fixed" by
assuming modern nearest-value rounding.

The cumulative dataset contains 156,942 sample rows, with
overlap between suites. The compact FP166 model table has 48
Booth/normalize and 48 divide/normalize fixed paths. The old
rounded add/subtract suite remains unchanged and passes.
Remaining: source-complete compiler instruction and runtime
inventory; static add/subtract floating, byte, stack and BLT
pricing rules; reachable immediate/long/exceptional forms;
arbitrary addressing costs; scalar compiler selection policy.

### KA10

The installed p10perf-ka10-v6.cjs model supports nominal comparisons
with complete timing coverage. Common integer instructions, address
calculation, multiply/divide, byte operations, BLT, a floating subset,
JFFO and JRA have verified paths.

The v4 model also prices ordinary local indexed byte pointers and
indexed, non-indirect BLT destinations generated by GCC and KCC. Six
KA10 compiler semantic cells passed with 2,565/2,565 instructions
priced under one model identity. This is coverage for the sampled
workloads, not a claim of exhaustive processor timing support. A
same-workload GCC -O0/-O2 timing comparison passed.

The v5 model prices canonical zero-count shifts and rotates using
the sign-selected setup and zero shift iterations described by DEC.
The full registered base-family runtime group (80 fixtures, GCC
O0/O2 and KCC noopt/opt, 320 cells) passed its semantic oracles on
KA10 with 624,894/624,894 instructions priced under one model identity.
All unaffected opcode totals remained unchanged; all 34 newly
priced executions were indexed LSH with effective count zero.
This completes the current KA10 compiler-oriented timing milestone.
Unsupported paths remain explicit; optional stack and memory
statistics are deferred as specified below.

Use actual GCC and KCC output to identify frequently executed
unpriced instructions. Extend these paths before rare or obsolete
instructions. Unsupported floating configurations, paging and other
unmodeled cases must remain explicit. UFA and DFN are not implemented
by the installed PCjs CPU; pricing them alone would not fix execution.

### KI10

The installed p10perf-ki10-v6.cjs model covers ordinary integer
operations and verified byte, BLT, division, floating and double-word
paths. It preserves DEC's published timing ranges and separately
models instruction-fetch overlap.

Version 3 extends coverage to ordinary fast-memory and indexed local
byte pointers, indexed BLT, signed register-result DIV and DIVI, and
canonical zero-count shifts. The full base-family runtime sweep passed
all 320 semantic cells and priced all 624,894 executed instructions.
Within that sweep, 68 of 80 GCC O0/O2 pairs and 37 of 80 KCC noopt/opt
pairs establish a nominal timing improvement; the other 55 pairs
remain inconclusive. No pair establishes a timing regression.

The pdp10-js shift decoder now uses the EA sign and low eight count
bits for all six shift/rotate instructions. DEC DBKAJ explicitly
checks ROT and ROTC with a count of -256. The corrected core passed
92,163 direct CPU checks. Other installed backends disagree on ASHC
at the -256 boundary; reconcile their behavior and the pending shared
ASHC test oracle separately. The v4 timing model retains its earlier
canonical count domain rather than extrapolating large-count timings.

Version 4 conditions ordinary shift timing intervals on the D-8/D-9
loop counts and applies documented early fetch overlap to shifts and
successful register-result multiply/divide paths. All 320 cells again
passed, with 624,894/624,894 priced instructions. Conclusive timing
improvements increased to 74/80 GCC and 41/80 KCC pairs; 45 pairs
remain inconclusive. Aggregate nominal interval width decreased from
470,558,700 ns to 279,997,440 ns. Residual fetch uncertainty dominates;
byte load/deposit timing is the largest remaining execution uncertainty.

Version 5 uses the documented minimum fetch overlap, late control
and logical-test triggers, ordinary final core-store intervals,
and fully overlapped successor fetches for verified LDB/ILDB paths.
All 320 runtime cells passed again; all 624,894 instructions were
priced, with execution totals and opcode buckets unchanged from v4.
Aggregate fetch interval width fell from 235,276,840 ns to
73,356,526 ns, leaving a combined width of 118,077,126 ns.
77/80 GCC and 74/80 KCC matched optimization pairs establish a
timing improvement, with nine inconclusive and no proven regression.
This completes the current sampled KI10 timing milestone. Retain
byte execution ranges until the position-count timing stages can
be reconciled with the published endpoints. The direct DBKAJ
evidence for the -256 count remains ROT/ROTC; no direct ASHC
boundary case was located in the bundled KI10 diagnostic images.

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

The opt-in KS10 RTL batch v1 backend executes the linked guest using
the prepared v10 CPU, including the cache, ordinary page refills,
MOS memory and refresh timing. It measures actual T clocks between
guest instruction loads, excluding bootstrap and terminal HALT.
All 320 registered runtime cells passed, with 624,894 instructions
and 11,263,603 T clocks (150 ns nominal each), 122 opcodes and 899
arithmetic traps. All 160 matched optimization pairs improved.
The four-job execution sweep took 81 seconds on the development host.

p10perf v11 compares complete profiles with identical RTL model
identifiers. The installed p10run supports explicit --emulator
ks10-rtl with P10PERF_KS_RTL_BUILD pointing to a prepared build.
The default emulator and the old KLH10 diagnostic-class proxy are
unchanged; the latter still refuses elapsed-time comparisons.
Unsupported RTL paths fail rather than returning a priced profile.
The optional engine is installed at
PDP10_PREFIX/share/daimos-tools/ks10-rtl-v1-20261203-01.
The full runtime sweep used the private candidate build; the installed
rebuild passed the focused batch and comparison suite. The default
test matrix does not automatically select this optional backend.
Evaluate its speed on larger benchmarks before developing a separate
fast approximate timing engine.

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
| Peak stack words | Deferred, optional | Observed guest stack high-water mark |
| Object words | High | DOBJ text, data and BSS |
| Execution time | High | Same-model logical ticks or nominal timing |
| Memory requests | Diagnostic | Access demand, not elapsed time |
| Executed instruction count | Diagnostic | Helps explain code-generation changes |
| Disk/container size | Secondary | Report separately from resident RAM |

Reserved stack already included in BSS must not be added again to
linked resident words. Peak stack is a separate measurement, not
total physical RAM or heap usage. Missing stack evidence is not zero.
Defer new guest stack profiling until compiler-oriented CPU timing
is complete for PDP-6, KA10, KI10, KS10 and KL10. Retain the existing
PDP-6 measurement. Additional memory-access statistics are optional
and deferred unless required to validate or improve CPU timing.
Validate each backend's measurement semantics when profiling is added.

Compare only successful semantic runs of equivalent workloads with
matching input/output oracles, runtime libraries, processor and
memory configuration, and timing-model identity. Record compiler,
source and option provenance for new measurements. Historical reports
without such hashes have weaker provenance.

Use the existing testkit acceptance gates: object size and linked size
must not grow, and execution time must not increase by default.
Measured stack must not grow when explicitly included in an audit;
missing stack profiling does not block CPU timing completion.
Equality is allowed unless strict improvement
is explicitly requested. Any accepted speed/memory tradeoff must be
explicitly justified; do not silently relax the gates.

Keep incomplete timing coverage and uncertain comparisons distinct
from a measured pass or regression. In particular, an inconclusive
KI10 timing interval is not a successful speed comparison. Do not
compare different processor model identities or claim physical
hardware accuracy from nominal estimates.

## Compiler-emittable coverage audit (2026-12-03)

Portable base-profile runtime sweeps do not establish native instruction
coverage. Additional existing floating-point, conversion and double-word
fixtures were run with GCC O0/O2 and KCC noopt/opt. An expanded native
selection also includes byte-pointer, wide integer and stack-related
fixtures. All applicable semantic cells passed.

| CPU | Base complete / passed | Base unpriced | Native complete / passed | Native unpriced |
| --- | ---: | ---: | ---: | ---: |
| PDP-6 | 24/24 | 0 | 36/36 | 0 |
| KA10 | 11/24 | 55 | 23/36 | 55 |
| KI10 | 20/28 | 42 | 3/38 | 2420 |
| KS10 | 28/28 | 0 | 38/38 | 0 |

KA10 native unpriced opcode counts (octal): 144=7, 146=3,
147=3, 164=6, 250=36. The EXCH model excludes fast-memory E,
including compiler-runtime register swaps. The floating model
only prices restricted positive normalized paths.

KI10 native unpriced opcode counts (octal): 110=63, 111=72,
112=49, 113=50, 120=1490, 121=9, 124=662, 125=1, 144=13,
146=6, 154=4, 164=1. DMOVE/DMOVN/DMOVEM/DMOVNM account
for 2162 unpriced executions. Generated assembly demonstrates
indexed stack and register-pair forms. The special-cost routine
excludes indexed paths and fast-memory double-word operands,
and restricts signed and zero floating-point operands.

PDP-6 and KS10 measure dynamic execution intervals without a
per-opcode latency whitelist. Their sampled coverage is encouraging,
not proof of exhaustive compiler-emittable support. Audit native,
base and pdp10 compiler families, remaining optimization levels,
runtime/library assembly and relevant addressing/operand forms.
Exclude arbitrary inline assembly and privileged OS-only operations
from the ordinary compiler coverage claim.

Evidence: HOME/tmp/p10perf-coverage-audit-v1.OcSkCVfX.
The KS10 runs used the installed RTL engine through an explicit
native-runner override, not KLH10 CPU execution. The initial PDP-6
invocation inherited this override erroneously; only the corrected
pdp6-v2-aap-v1 base sweep is counted.

## Native coverage v6 (2026-12-03)

The KA10 v6 model prices AC EXCH and additional signed, zero and
normalized floating arithmetic. KI10 v6 prices indexed and fast-memory
double transfers and additional floating arithmetic. All previously
observed native timing gaps in the v5 audit are resolved.

| CPU | Complete native cells | Priced intervals | Observed opcodes |
| --- | ---: | ---: | ---: |
| PDP-6 | 36/36 | 400020 | 105 |
| KA10 | 190/190 | 628121 | 118 |
| KI10 | 220/220 | 349918 | 130 |
| KS10 | 38/38 | 169304 | 96 |
| Total | 484/484 | 1547363 | |

The KA10/KI10 selection contains 88 source names, with applicable
GCC O0/O2 and KCC noopt/opt cells. PDP-6 and KS10 figures are from
the preceding native sweep. The installed v6 models match the
tested candidates. Evidence:
HOME/tmp/p10perf-native-final-v6.ACgQzdE7/coverage-four-v1.json.
The earlier audit above is historical, not the current coverage result.

tools/audit-p10perf-coverage-v1.py checks selected cell counts, successful
semantic results, consistent processor/model identities and complete
interval accounting. It fails on missing, inconsistent or unpriced
evidence. The JSON inventory records observed opcodes only and sets
source_complete=false. It cannot certify unobserved instruction forms.

## Compiler execution price acceptance

The objective is a price for every instruction form emitted by GCC,
KCC or their linked runtime libraries for each supported target,
rather than only the instructions reached in sampled programs.

GCC is the sole compiler price consumer. KCC remains unchanged; its
existing workloads and instruction inventory remain useful timing
validation evidence. Do not add a KCC profitability or price interface.

Construct a source-derived inventory of the compiler machine patterns,
output templates, expansion routines, assembler transformations and
runtime/library assembly. Include native, base and pdp10 families,
supported optimization levels and target options. Distinguish opcode
aliases, AC-field-dependent instructions, EXTEND suboperations and
address/operand forms (immediate, AC, core memory, indexed, indirect).
Include relevant operand-dependent parameters such as shifts, byte
position and width, transfer count, signs and normalization.

Every emitted form requires a documented cost formula or range,
units, CPU and model identity, and reference/provenance. Where the
compiler requires a scalar cost, define and validate the selection
policy explicitly. Do not silently use workload frequency averages
as general instruction prices. Preserve instruction execution versus
fetch/cache overlap distinctions. Reject incomplete inventories before
declaring the complete GCC pricing model ready for deployment. Arbitrary user inline assembly and
privileged OS-only operations outside compiler/runtime output are
not part of this acceptance criterion.

The current observed-coverage audit is not that source-derived inventory
or price exporter. Remaining gaps include KA10 signed multiplication,
negative division and some exceptional/long floating paths; KI10
conversion addressing and operand restrictions; and unverified emitted
forms on all four processors.

Initial GCC adapter v1 (pdp10-gcc 3976f2c7) is a deliberately
limited integration milestone, not the complete price table.
It uses the verified PDP-6 register/immediate ADD/SUB and logical
costs and constant single-word shift/rotate timing. GCC cost units
are ceil(4*ticks/4351), relative to measured AC MOVE. The arithmetic
carry allowance is 705 ticks for unknown operands. Only ordinary
SImode SET expressions with supported operand shapes qualify.
Unmodeled forms, portable defaults, other tuning targets and -Os
retain legacy costs. Existing MULT/DIV selection safeguards are
unchanged; their full expansions require separate pricing.

Private same-source baseline/candidate builds (including the
preexisting unrelated native subtraction edits) each pass 372
GCC semantic cells (32 native, 340 base), with identical assembly,
1,213,389 intervals and 8,152,406,869 logical ticks per build.
A debugger check confirms the hook returns a measured cost for
explicit PDP-6 tuning and declines other profiles and -Os.
Evidence: HOME/tmp/gcc-pdp6-price-v1.Uz0Xr3xM.
The candidate was not installed into PDP10_PREFIX; no improvement
is demonstrated by this sweep.

GCC adapter v2 (pdp10-gcc ed374bbe) extends the same cost hook to
word-mode multiplication and signed DIV/MOD expansions. The offline
derive-gcc-pdp6-prices-v2.py generator extracts fixed components from
verified manifests into GCC's pdp6-prices-v2.h. It preserves the
unsigned reciprocal-division guard, -Os, other processors, portable
defaults, and unsupported RTL shapes. Unknown multiplicands use the
full carry allowance per Booth transition; known constants use their
actual 36-bit transition sequence. Unknown register multipliers use
18 add/subtract pairs. The price includes the low-word correction and
two potentially coalesced register copies. Signed division includes
the DIV pair setup, conditional +1 handling and a conservative
arithmetic estimate for successful paths, not a sampled workload mean.
These are nominal RTL expansion estimates, not exact costs after
reload, spills or exceptional operand paths.

Both private v2 builds pass all 372 preceding cells and all 16 new
focused cells. The old sweep is unchanged in assembly, intervals and
ticks. The focused multiplication fixture improves native PDP-6
O0/O1/O2 (28.45/6.70/8.32 percent fewer ticks) and saves 47/6/6
linked resident words, including unchanged BSS/stack reservation.
Signed division, base profiles and -Os retain identical code in the
focused tests. No other processor's costs were changed. Evidence:
HOME/tmp/gcc-pdp6-price-v2.26uHImjT.
The candidate is not installed. Source-complete coverage, remaining
unsigned and wider expansions, other addressing and FP costs, and
the deployment gate remain open.

GCC adapter v3 (pdp10-gcc 6c94e3d5) prices ordinary aligned
SImode/SFmode loads and memory-source arithmetic, plus SF rounded
ADD/SUB/MULT/DIV. The generated v3 header imports v2 and adds
measured core costs and sample-based floating scalar estimates
(the largest verified direct-operand sample per opcode and location).
These maxima are not exhaustive operand bounds. Simple local
register and register-plus-constant addresses add a conservative
1350-tick index allowance (645 measured fast-path difference plus
705 carry ticks). This is an estimate, not a proof of arbitrary
index timing. Indirect addresses, unaligned/packed byte operands,
DFmode and other multiword operations retain legacy pricing.
Signed division with a memory divisor includes the forced load
before the v2 register-divisor expansion. The general ADDRESS_COST
and MEMORY_MOVE_COST hooks remain unchanged: they cannot safely
infer all actual operand/access shapes from the available context.
The generated store and indirect components are not consumed yet.

Private v2/v3 builds both pass 396 GCC semantic cells, including
the two earlier arithmetic fixtures and the new mixed aligned
memory/SF regression. All assembly and measured metrics are identical:
1,228,157 intervals, 8,264,790,197 ticks, 179,870 summed object
words and 423,122 summed resident words per build. Debugger
checks confirm the indexed allowance and FADR estimate are used.
Cross-CPU O2/Os compile comparisons are unchanged. No further
speed or size improvement is demonstrated by this selection.
Evidence: HOME/tmp/gcc-pdp6-price-v3.cE8rYdeo.
Candidate not installed. No KCC changes. Full coverage and
deployment remain open.

GCC adapter v4 (pdp10-gcc 6f517f8c, 60f5eebb) prices ordinary
unsigned SImode DIV/MOD and register-pair 71-bit ADD/SUB/MULT
and constant shift expansions. The new target legality hook in
expand_mult_highpart rejects reciprocal high-product expansion
for explicit PDP-6 speed tuning with 71-bit DImode, independently
of numerical profitability. Other profiles and -Os retain the
old guards. The unsigned estimate includes dividend setup,
positive DIV and high-bit compare paths; wider arithmetic uses
the emitted templates, conservative carry and branch allowances,
and potentially necessary register copies. Subtraction prices
the longer portable complement/add sequence so the integration
does not depend on concurrent native-template changes. These
are scalar expansion estimates, not post-reload exact prices.

The v3 baseline and final v4 candidate each pass 724 semantic
cells from an expanded 171 registered-source selection (four
unregistered imported sources excluded before execution).
All 724 paired cells have identical assembly and metrics:
3,856,461 intervals, 27,133,854,858 ticks, 387,884 summed object
words and 812,016 summed resident words. A debugger check on the
first v4 candidate verifies the reciprocal guard returns null
and the unsigned cost helper returns 93124 ticks. The final
candidate removes the unrelated native macro dependency and
repeats the complete regression. The initial cross-CPU O2/Os
comparison was unchanged. No new optimization gain established.
Evidence: HOME/tmp/gcc-pdp6-price-v4.MoMj3mr3.
Candidate not installed. Source snapshots retain the unrelated
native subtraction work; the commits exclude it. A clean-only
compiler build was not separately performed. Wider division,
nonregister multiword operands, byte and indirect forms,
source-complete inventory and deployment gate remain open.

GCC adapter v5 (pdp10-gcc 6356af55) adds scalar execution
estimates for the 71-bit DIV/MOD/UDIV/UMOD runtime in libgcc1.s
and simple QImode AC-held byte pointer loads, including
preincrement and signed extension. The generated v5 header
imports v4 and uses measured stack, byte and arithmetic
components. Known positive low35 constant divisors use the
shorter narrow DIV path estimate; general divisors use the
71-iteration restoring loop and wrapper estimate, including
register preservation, call-site copies and signed corrections.
These are intentionally conservative sequence estimates, not
calibrated or exhaustive upper bounds. The byte estimate
accepts only MEMs without scalar or field metadata, with
subword alignment and a plain register or PRE_INC register
address. Complex field addressing, stores and arbitrary pointer
contents remain outside this addition.

Both private v4/v5 builds pass 732 semantic cells with identical
assembly and metrics: 3,950,178 intervals, 27,641,811,071 ticks,
390,405 summed object words and 820,033 summed resident words.
All timing reports have matching model identities. The clean
source v5 build, excluding the concurrent native-subtraction
edits, also succeeds and passes all eight focused runtime/byte
cells. The full paired comparison still includes the concurrent
edits in both builds. Debugger checks return 10,933,140 ticks
from the wide runtime helper and 15,863 ticks from the byte
helper during explicit PDP-6 O2 compilation. Cross-CPU O2/Os
compilation is unchanged. No further optimization gain is shown.

The expanded timing audit reports 732 complete cells, 126
executed opcodes and zero unpriced intervals. The lexical
inventory (source snapshot immediately before the v5 commit)
contains 324 candidate spellings and 120 generated spellings;
all generated names are present among the candidates.
Source-complete reachability is still not established.
Evidence: HOME/tmp/gcc-pdp6-price-v5.Y06H0HmK.
Candidate not installed. No KCC changes. Nonregister wider
arithmetic, remaining byte/indirect and memory-result forms,
static floating ADD/SUB and the source-complete gate remain open.

GCC adapter v6 (pdp10-gcc 81ff8fa5) adds one-level ordinary
indirect word estimates, core-held byte pointer load prices,
and destination-aware prices for complete SET expressions.
The generated v6 header distinguishes DPB/IDPB, ADDM/ADDB,
SUBM/SUBB and logical memory/both-result prices. Both-result
components are retained for future pattern-aware use; the
ordinary source-expression hook cannot distinguish destinations.
The whole SET hook recognizes simple stores and memory-result
integer arithmetic; its usage by ordinary optimization passes
has not been established. The register allocator move-cost hook
uses measured load/store prices for SI/SF (both round to two
register-move units, as before); other modes retain old costs.
Indirect estimates assume one ordinary pointer fetch, not
arbitrary chains or runtime pointer contents. Field/scalar byte
metadata remains outside the new simple byte cost mapping.

Both v5/v6 private builds pass 740 semantic cells with identical
assembly and metrics: 3,950,958 intervals, 27,648,258,327 ticks,
391,483 summed object words and 825,311 summed resident words.
All observed intervals have a timing price. The cross-CPU O2/Os
comparison is unchanged. Debugger confirms the move hook is
called by register allocation, returning two units. No new
optimization gain is demonstrated.

Source review found the unimplemented fastcall calling convention
emitted invalid JSP/JRST placeholder assembly. Commit 3818a4bd
rejects the attribute explicitly and removes those placeholders;
it does not implement a new ABI. The negative regression passes
54 cases and 18 normal controls on six architecture profiles
and three optimization levels. The final combined candidate
passes all 740 semantic cells with identical assembly and timing
to the pricing-only candidate. The regression is manual until
the corrected compiler is installed.

Refreshed lexical inventory: 323 total candidates, 236 GCC
candidates, 121 generated spellings. All generated spellings
have direct opcode samples. The accumulated direct datasets
contain 340 distinct opcodes. Seventeen GCC lexical candidates
remain without direct samples: ADJSP, DADD, DDIV, DFAD, DFDV,
DFMP, DFSB, DMOVE, DMOVEM, DMOVN, DMOVNM, DMUL, DSUB, EXTEND,
FIX, FLTR, JFFO.
Source-complete reachability, operand forms, dynamic lowerings
and linked runtime inventory remain unproven.
Evidence: HOME/tmp/gcc-pdp6-price-v6.xvaumM3H.
The private builds include unrelated native subtraction changes;
the commits exclude them. Candidate not installed. No KCC changes.

The PDP-6 GCC form audit v1 introduces a hash-bound source review
and a conservative ordinary fixed-address matrix. The review is
for local native PDP-6 and portable-base pdp10-dec-none GCC
without arbitrary inline assembly. It distinguishes 19 excluded
later-CPU mnemonic semantics (including ADJBP/IBP and XMOVEI
encoding aliases), one terminal HALT case, and the remaining
eligible GCC lexical/observed names. The HALT-only double
arithmetic assembly stubs are not selected by t-none; actual
software D arithmetic comes from the C runtime sources. The
abort.asm HALT is a separate terminal path, not an ordinary
IT0-to-IT0 interval.

New independent direct probes LOGIC-ADDRESS and WORD-ADDRESS
add 6016 and 3600 samples respectively. The former covers every
Boolean, halfword and test opcode across four fixed outer address
classes. The latter covers all MOVE-family, EXCH and conditional
opcodes across those classes, including AC0 no-result forms of
SKIP/AOS/SOS. Both replay exactly against their checked-in TSVs.
Cumulative direct measurement rows: 166558.

The GCC-specific audit sees 236 lexical candidates, excludes
19 by named source review and classifies HALT separately.
Five observed names absent from the GCC lexical subset (AOJL,
SKIPG, SOSE, TDNE, TRNA) are included rather than silently
discarded. The resulting 221 eligible mnemonic names (220
distinct numeric opcodes) all have direct opcode samples.
The conservative ordinary matrix has 1324/1324 sampled fixed
forms, and 32 remaining special mnemonic cases for separate
domain review. The matrix is retained as
PDP6-GCC-ORDINARY-FORMS-20261203-V1.tsv. Sample ranges are not
certified arbitrary-operand execution prices.

The report-only audit succeeds for the reviewed source snapshot;
the normal deployment gate rejects it as incomplete. Negative
checks reject stale source hashes and an injected excluded
ADJBP spelling. The source review includes the existing dirty
native subtraction edits; source changes require re-review.
Dynamic lowering/assembler transformations, actual linked
runtime objects, supported target options, special operand and
address domains, full static formulas and GCC consumer mappings
remain open. No GCC cost changes, installation or new CPU work
in this milestone. Evidence:
HOME/tmp/pdp6-price-gate-v1.PZgM1Jzg.

The PDP-6 GCC special-domain audit v2 extends the prior fixed
ordinary matrix without changing its 1324/1324 sample coverage.
Two additional suites replay exactly: SPECIAL (45192 rows) and
BYTE-DOMAIN (266400 rows). Cumulative direct measurement rows:
478150, with overlap across suites. All six shift instructions
cover effective counts -256 through +255, two word/pair patterns,
and four fixed address classes. Shift price is 4650 or 5550
(single/pair) plus 75*abs(count), and the fixed EA component.
FSC covers the same counts, six signed normalized inputs, and
exponent overflow flag checks; JFCL covers all mask/initial
sticky flag combinations. JUMP/AOJ/SOJ cover all condition codes
and representative full carry-chain lengths. The direct bases
are 4851 (FSC), 4150 (JRST), 3451/4150 (JFCL fallthrough/taken),
5150 (JUMP), 5215 (AOJ) and 5415 (SOJ). AOJ and SOJ also use
the independently checked carry term.

All valid byte widths 1..36 and positions for LDB/DPB, and
initial positions 0..36 for IBP/ILDB/IDPB, are sampled with
fixed pointer/target residences and inner/outer address forms.
The offline byte generator calibrates two endpoint widths per
path and verifies every sample against a compact 400-component
model: 75*effective_position + max(A+75*(width-1),B).
IBP uses a constant per pointer/address/rollover path. The
max term empirically captures memory overlap; no general
arbitrary-memory proof is claimed. The byte regression checks
both the full sample manifest and the compact generated table.
Arbitrary pointer addresses, aliasing, wrap and nonstandard
width/position semantics are not covered by this model.

The v2 audit independently enumerates the special timing
keys and formulas and verifies the byte components. Of the 32
special GCC mnemonic cases, 29 now have fixed-domain formulas.
BLT (1006 samples), PUSHJ and POPJ (80 each) remain sample-only.
The normal gate still rejects deployment; stale-source and
excluded-mnemonic negative checks pass. Source-complete
reachability, arbitrary operand/address timing, linked runtime
inventory and full GCC consumer mapping are still open.
No production compiler/emulator or KCC changes. Evidence:
HOME/tmp/pdp6-price-special-v1.qOdbfZyw.

## Development priorities

1. Build the source-complete instruction-form inventory and pricing
   coverage gate for GCC and its runtimes; retain KCC as independent timing evidence. Resolve uncovered forms,
   regardless of sampled frequency; prioritize compiler/assembler bugs.
2. Complete processor-specific inventory, pricing and validation in
   this strict order: PDP-6, KA10, KS10, KI10, KL10. Finish the current
   processor's compiler-emittable price gate before starting the next.
   Include operand-dependent ranges and scalar selection. KL10 also
   requires a dynamic timing backend.
3. Keep the shared inventory and price format reusable across CPUs.
4. Integrate execution prices into GCC only, using the initial adapter
   as a starting point. Extend only to validated forms; require the full
   coverage gate before deployment of a completed processor price model.
   Preserve -Os behavior and semantic expansion constraints. Validate
   against semantic, provenance, resident RAM and timing gates.
   Regenerate baselines after model changes.
5. Generalize the existing optimization-quality auditor to all five
   processors.
6. Only after CPU timing is complete for all five processors, extend
   optional guest stack profiling to remaining backends. Diagnostic
   memory-access statistics are optional.

Exhaustive reproduction of historical hardware is not required, but
complete coverage of compiler-emittable forms is required for compiler
execution pricing.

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
- P10PERF-KA10-KI10-INTEGRATION.MD
- P10PERF-KA10-DYNAMIC.MD#indexed-local-byte-pointers-and-block-transfers
- P10PERF-KA10-DYNAMIC.MD#zero-count-shifts-and-rotations
- P10PERF-KI10-DYNAMIC.MD#byte-pointer-timing-coverage
- P10PERF-KI10-DYNAMIC.MD#shift-count-semantics-and-timing
- P10PERF-KI10-DYNAMIC.MD#residual-instruction-fetch
- P10PERF-KS10-DSKFA.MD#dskfa-uniform
- P10PERF-KS10-RTL-BATCH.MD
- P10PERF-KS10-DSKFA-RESULTS-UNIFORM-REFRESH.TSV
- P10PERF-KS10-TIMEX.MD#timex-full
- P10PERF-KL10-REFERENCE-PROFILE.MD
- P10PERF-NATIVE-COVERAGE-20261203-V6.MD
