# Assembly skill A/B evaluation inputs

This directory contains manual, standalone p10run reference inputs,
not automatic compiler matrix cells or a new verification framework.
Keep the model-facing prompts separate from the driver sources.
Use the existing testkit harness and Policy, not a second emulator
or independent acceptance service.

## Procedure

1. Freeze the same model ID, inference effort, tool availability and
   sample count. Use independent fresh sessions, identical common
   prompt and task text, randomized arm order. Baseline: no PDP-10
   skill or project context. Treatment: enable only pdp10-asm.
   Use the same permitted tool access in each arm. Do not make
   test drivers, reference answers or prior outputs visible to either.
   Record the exact skill snapshot and prompt, model identity and raw
   first answer. A repeated self-answer in the same conversation is
   not an independent A/B test. If testing only one response per arm,
   report it as a pilot; repeat with at least three fresh sessions
   per task and arm before drawing general conclusions.
2. Respect DAIMOS/AGENTS.md and the approved zero-cost/provider/data
   scope. Do not delegate repository context until that scope is
   authorized. A local or same-platform isolated comparison may
   instead be run when independently available.
3. Save each raw module as answer.s. Do not repair either arm before
   its first-pass score. Assemble and run using the existing harness.
   Retain failure reports, exit codes, actual termination, map and
   linked image. Run both PDP-6 backends and KA10 SIMH. Example:

```sh
export TMPDIR="${TMPDIR:-$HOME/tmp}"
export P10PERF_AAP_V2=1
mkdir -p "$TMPDIR"
work=$(mktemp -d "$TMPDIR/asm-skill-eval.XXXXXX")
"$PDP10_PREFIX/bin/p10run" --machine pdp6 --emulator aap \
  --mode deposit --exec-mode step --step-limit 150000 --timeout 90 \
  --workdir "$work" --name guest --expect fail_id=0 \
  local-coordinate-driver.s /path/to/answer.s
```

   Use a separate workdir for each arm/CPU. Repeat using
   pdp6:simh and ka10:simh. A pass requires successful execution
   and fail_id=0; invalid or missing output is not a pass.
   Compare valid, identical-workload PDP-6 AAP reports using the
   installed p10perf compare --same-workload. Its default timing
   gate is stricter than the user's RAM-first preference: retain
   negative results instead of changing the gate or hiding them.
4. Record first-pass correctness, linked resident code/literals/data,
   BSS, peak live stack/scratch, modeled ticks, and readability.
   Use the existing link-map/stack Policy where applicable and mark
   unavailable stack evidence unknown. Static leaf stack accounting
   includes the call return word; final SP equality is not a peak
   measurement. Count whole linked image differences with the same
   driver and actual shared literal pool. Do not use file bytes or
   instruction source-line count as a RAM metric. Reject incorrect
   solutions before ranking; then compare total live RAM, followed by
   timing at equal RAM. Keep the existing compiler acceptance policy
   distinct from this assembly ranking; do not change it.
   Report each task separately and aggregate pass rates and win/tie/
   loss, not an average that conceals incorrect answers.
5. The drivers test result, final SP and AC10..16 on each input.
   The scan driver also checks input and guard words after each
   call, including 4095 and 4096 words and a zero-count end pointer.
   These are bounded witnesses, not exhaustive proofs. Final memory
   equality does not exclude write-then-restore, nor does the empty
   test prove absence of reads. Review those properties in the
   answer source. Keep model outputs in TMPDIR.

## Driver qualification

Six tasks, 68 independent expected-value cases per backend:
local-coordinate 7; negative-interval 10; signed-minimum 25;
four-argument-mix 7; low-signed-half 6; nonzero-scan 13.
All 18 reference-solution executions (204 cases) passed on PDP-6
SIMH/AAP and KA10 SIMH. Evidence and reference solution modules:
HOME/tmp/pdp10-asm-holdout.Oy2SNp.
The independent answers were used only to qualify the drivers;
they are not bundled in the skill or supplied to the model.
The actual model A/B comparison is not yet executed.
Calibration fixtures and paired comparison reports:
HOME/tmp/pdp10-asm-evaluation.DlV6Kt.


## Extended driver and negative-control qualification

The scan now includes three additional calls: 4095 and 4096
words with first and last words nonzero, and a zero-count
end pointer. Check all short-array words and sentinels after
each short call; compare all 4096 words and both guard words
after each long/empty call. Final SP and preserved AC checks
remain unchanged. The step limit is uniformly 150000 and
timeout 90 seconds for both arms to include the larger workload.

71 input cases per backend. The extended scan passed all
16 cases on PDP-6 SIMH/AAP and KA10 SIMH. The original five
other drivers are unchanged. Eight intentionally incorrect
answer modules (full-width address result, inclusive zero
endpoint, maximum, IOR, zero extension, negative-only count,
callee-preserved register clobber and destructive count)
were rejected by nonzero fail_id on all three backends, with
actual HALT. 24/24 expected failures. These are deliberately
constructed negative controls, not model-generated answers.

Evidence HOME/tmp/pdp10-asm-eval-negative.Qyw5sS. No new
verification framework, new external provider requests or
change to the skill package. A/B inference is pending
operator-approved provider and data scope.

## First Groq pilot (2026-12-14)

Operator approved the synthetic tasks and relevant skill documents only
for the existing free groq/openai/gpt-oss-120b profile. Frozen pilot:
medium thinking, fresh tool-disabled Pi calls, no project context,
fixed treatment SKILL.md plus idioms.md, machine.md and das.md;
19643 ASCII bytes of system prompt. Identical task prompt per arm,
seeded task/arm order. This is explicit reference injection, not
native skill discovery. No source, test drivers or reference answers
were sent. One baseline response (signed-minimum) was obtained. It
used invalid three-operand SUB and failed public DAS with malformed
expression 1,2; its comment also contains non-ASCII bytes. The initial
Pi call consumed the loop stdin; whether task/arm labels entered its
prompt is not established, so exclude that answer from formal scores.
Stdin was isolated before the second call. The treatment request failed
with HTTP 429 (8000 tokens/minute); stopped without provider or paid
fallback. No completed A/B pair, no claim of skill benefit. Evidence
HOME/tmp/pdp10-asm-ab.hnqo0K (manifest, raw outputs, assembler log).
For the next fresh pilot isolate stdin on every call, keep the same
model/effort and use a predefined smaller relevant excerpt set and/or
rate-aware pacing within the confirmed free limits. Preserve the
first-pass scoring rules. Do not mix this incomplete pilot into the
next experiment. No production or skill package change.


## Compact Groq pilot (2026-12-14)

Fixed verbatim excerpts of SKILL.md, machine.md, das.md and idioms.md
(5631 system-prompt bytes), medium thinking, isolated stdin and tools
disabled, seeded order 340. Two complete task pairs: negative-interval
and nonzero-scan. All four raw answers failed public DAS (baseline
.GLBL unsupported in uppercase for the first task, Markdown fences
for the other three). Independent source review found invalid ASHR,
JMP, LDA/INCA, wrong octal ACs, incorrect stack operations and wrong
operand/address semantics. No runtime or timing score. No code was
repaired before scoring. The limited excerpt treatment is not a full
native skill invocation. No evidence of skill benefit in these two
pairs; no general conclusion about the skill across models.
Operator stopped further Groq programming work and restricted the
profile to non-programming tasks. No third pair was dispatched.
Evidence HOME/tmp/pdp10-asm-ab-compact.qTHEqo.


## Gemini availability check (2026-12-14)

Operator approved the same synthetic task prompts and relevant skill
excerpts for google/gemini-3.5-flash. Reused the frozen compact Groq
pilot systems and task prompts byte for byte, with fresh isolated Pi
requests, medium thinking, disabled tools and no project context.
The first baseline request (negative-interval) exceeded the 55-second
local timeout with zero response bytes and no HTTP/quota diagnostic.
A separate synthetic marker request also timed out (30 seconds,
exit 124, zero response bytes). Stopped without retries, other models,
or paid fallback. No treatment request or completed A/B pair.
This is an availability observation, not a programming-quality score.
Evidence HOME/tmp/pdp10-asm-ab-gemini.p4Bivm. The earlier successful
minimal inference remains historical evidence only. No skill or
production change.


## OpenRouter free-router screening (2026-12-14)

The frozen compact synthetic task prompts and approved skill excerpts
were used without repository context, tools, reference answers or
driver disclosure. The router profile was already qualified as free.
NVIDIA and Cloudflare were not dispatched: current free-only developer
entitlement or recurring allocation was not established by the earlier
minimal inference checks.

The first medium-effort request reached stopReason=length with 4096
output tokens entirely in the thinking channel, no source text.
Evidence HOME/tmp/pdp10-asm-ab-openrouter.5QRgxt.

A separate bounded pilot used --thinking off for both arms, otherwise
identical frozen prompts, isolated Pi sessions, JSON event capture and
the first two task pairs in seed-340 order. Four complete raw answers,
all ASCII, were evaluated without source repair. Results:

| Task | Baseline | Compact excerpts |
| --- | --- | --- |
| negative-interval | assembles; fail_id=3 on all three backends | DAS rejects Markdown fence |
| nonzero-scan | DAS rejects TST | DAS rejects TDM |

The assembled baseline fails for input -16 (decimal) on PDP-6 SIMH,
PDP-6 AAP and KA10 SIMH. The raw source returns zero regardless of
the input. Manual review of the remaining answers also finds
nonexistent instructions, wrong operand/radix semantics, stack/ABI
violations and incomplete loop logic. No timing ranking because no
answer is correct. The Pi response metadata reports openrouter/free,
not the actual routed model, so these two pairs are a usability
screen, not a controlled same-model skill A/B evaluation. Do not
attribute the results to a specific underlying model or conclude
that the full skill cannot improve another model. Evidence:
HOME/tmp/pdp10-asm-openrouter-low.7aGn3K (frozen manifest, JSON events,
raw answers, assembly diagnostics, execution reports).
No paid fallback or additional provider requests; no skill package
or production code change.


## Parallel extended-timeout screening (2026-12-14)

The operator confirmed the absence of payment information for NVIDIA
and Cloudflare and approved testing those profiles alongside Gemini,
with the same synthetic tasks and frozen compact skill excerpts.
This is operator confirmation, not an independent billing audit.
Earlier 45-second screening showed streaming activity from NVIDIA
and Cloudflare, but only the latter returned a complete baseline
answer (DAS rejected LDA). Evidence HOME/tmp/pdp10-asm-ab-providers.AB7fSp.

The new screening ran all three providers concurrently, using the
identical frozen negative-interval task and baseline/treatment
system prompts, medium effort, isolated stdin, disabled tools and
independent sessions. Intended limits: 600 seconds total, 120 seconds
to first token, 90 seconds stream inactivity. Results:

| Provider | Baseline | Compact excerpts |
| --- | --- | --- |
| Gemini 3.5 Flash | 145.55 s, HTTP 503 high demand, no tokens | Not requested |
| NVIDIA Nemotron 3.5 Lightning 30B | 600.22 s, total timeout, 22328 thinking deltas, no final source | Not requested |
| Cloudflare GPT-OSS-20B | 67.05 s, 12915 output tokens, DAS exit 1 | 78.06 s, length stop, 16384 output tokens, no source |

Cloudflare baseline source was submitted unchanged to public DAS.
It contains invalid three-operand ADD, CMP/JMP/MOV and AC names.
No diagnostic text was emitted, but DAS exit status was 1.
Cloudflare's treatment exhausted its output allowance in thinking.
NVIDIA had continuous thinking deltas and no text deltas or completed
assistant message; streaming event counts are not billed token counts.
No runtime or timing score and no complete correct A/B pair.

Runner limitation: Pi's internal retries after Gemini assistant
error events kept the request alive past the intended first-token
deadline. Four HTTP 503 errors, zero tokens; it eventually returned
an error at 145.55 seconds. Future watchdogs should not suspend the
first-token deadline on an interim error message; stop on explicit
provider errors rather than retrying. No indefinite retry or paid
fallback. All evaluation processes terminated. No profile disablement,
skill change or production modification. Evidence:
HOME/tmp/pdp10-asm-ab-parallel.YsvxOS (frozen manifest, stream event
logs, status records, raw complete answer and assembly exit status).


## Cloudflare low-effort result and retirement (2026-12-14)

With the same frozen compact prompts and isolated sessions, baseline
completed after 12.44 s (1662 output tokens) but failed DAS on the
Markdown envelope; manual inspection also found nonexistent LDC/CMP/JZ
instructions and incorrect stack operations. Treatment stopped at
16384 output tokens after 121.47 s, with no complete source answer.
No runtime or timing score. Evidence
HOME/tmp/pdp10-asm-ab-low.MiFSXR/cloudflare.
Operator disabled the profile for all tasks; no further dispatch.
Other provider evaluations are unaffected.


## Gemini low-effort pilot (2026-12-14)

The frozen negative-interval pair completed in 113.35 s (baseline)
and 17.98 s (compact excerpts), with 3231 and 3302 output tokens.
Both raw replies failed DAS because of Markdown fences. In a separate
diagnostic, only the enclosing Markdown fences were removed, without
repairing any assembly instructions. Both ASCII source bodies
assembled and passed all ten cases on PDP-6 SIMH, PDP-6 AAP and
KA10 SIMH (60/60 results total). Both preserve the ABI and use no
extra stack beyond the call return word. The linked image is
258 -> 257 words (routine 7 -> 6 instructions, BSS 8 unchanged).
AAP full-driver logical ticks 1522980 -> 1552251 (+1.9220%).
RAM-first ranks the compact variant higher for this diagnostic
only; both first-pass raw outputs remain failures. One task pair
does not establish general skill efficacy; treatment is fixed
excerpts, not native skill discovery.

NVIDIA low-effort baseline completed after 227.37 s with 18321
output tokens. Public DAS rejects its raw .RADIX directive; the
answer also contains invalid BPL/MOV and register syntax. No
runtime score. Evidence HOME/tmp/pdp10-asm-ab-low.MiFSXR.
The NVIDIA treatment subsequently reached the 600-second total limit
(600.20 s, 19361 thinking deltas, 139740 streamed characters).
No source-text delta or completed assistant response was recorded.
The baseline DAS exit status is 1. Thus the low-effort pair has one
invalid baseline and one incomplete treatment; no correctness, RAM
or execution-time comparison is possible. Streaming delta counts
are not token counts. All associated processes terminated.
Together with the medium-effort baseline timeout, this does not
qualify the model for PDP-10 programming. The profile remains enabled
pending operator decision; no further inference or model changes.

## Disabled-provider access retest (2026-12-14)

Operator requested retesting Z.AI, ModelScope and Vercel. All three
failed a single isolated synthetic marker request: Z.AI HTTP 429
(code 1305), ModelScope HTTP 401 authentication failed, Vercel
HTTP 403 credit-card verification. No programming prompts or
skill content transmitted. No paid fallback, no profile reactivation,
no new programming scores.
Evidence HOME/tmp/pdp10-asm-ab-requalify.DN0DvG.


## Reasoning effort policy (2026-12-14)

The operator requires medium or higher for every subsequent model
request, including synthetic marker checks. Low, minimal and off
are prohibited by DAIMOS/AGENTS.md. Preserve historical results;
do not mix runs at different effort settings as matched A/B pairs.


## Extended inference deadline (2026-12-14)

Future requests use 1800 seconds total, 120 seconds to the first
token and 90 seconds of stream inactivity, at medium or higher
reasoning. Stop on explicit provider errors. Repeat unresolved
timeout cases only on eligible enabled profiles. A repeat at a
different reasoning level is a new condition, not the original
matched A/B pair. Historical evidence remains unchanged.


## Medium-effort 1800-second repeat (2026-12-14)

All four provider screenings terminated before the 1800-second
deadline; 120-second first-token and 90-second idle guards retained.
Frozen negative-interval task and compact treatment unchanged.

NVIDIA completed both arms: baseline 229.48 s (22534 output tokens),
treatment 428.56 s (42683 output tokens). Public DAS rejected SZM
and SMA respectively. No guest execution or optimization score.
Extended timeout allowed completion but did not yield valid DAS.

Groq GPT-OSS-120B, operator-authorized evaluation-only exception:
baseline 7.74 s (3138 output tokens), rejected by DAS (Markdown
fence); treatment 12.36 s (5222 output tokens), DAS exit 0 but
non-ASCII comments violate the raw output contract. Diagnostic
execution of the unchanged treatment fails on PDP-6 SIMH (fail_id 1),
PDP-6 AAP (fail_id 3) and KA10 SIMH (fail_id 1). The source uses
MOVE 1,0 as a zero constant, TRNN/TRNE as register-mask tests,
and MOVE 1,1 as a constant assignment. No valid solution or
optimization score. Backend failure IDs differ; no harness defect
established. Groq remains restricted to non-programming tasks.

Gemini stopped on HTTP 503 high demand after 80.09 s, no source.
OpenRouter stopped at its 4096-output-token limit after 18.91 s,
no complete source. Their treatments were not dispatched. Router
backend identity remains unverified.

Four complete source replies, one assemblable, zero correct.
No timeout, paid fallback, new verifier, or change to the skill
or provider profiles. No remaining evaluation processes. Evidence:
HOME/tmp/pdp10-asm-ab-medium.STJYr9 and
HOME/tmp/pdp10-asm-ab-groq-medium.97Mh9D.


## External-provider evaluation closed (2026-12-14)

Operator ended Pi use and external-provider screening. No further
model requests for this evaluation. Retain the frozen tasks, drivers,
qualification evidence and historical scores. Do not treat former
provider qualifications as authorization to dispatch. The primary
assistant works directly; Codex only on an explicit operator request
under current DAIMOS/AGENTS.md. No skill or test-source changes.


The negative-interval task is now exposed by the skill's minimum-RAM
calibration in refs/asm-minimal. Preserve historical A/B evidence,
but exclude this task from any future held-apart evaluation.
