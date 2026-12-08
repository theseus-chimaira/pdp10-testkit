# Extended addressing: GCC and KCC (v56)

Scope: freestanding KL10B C toolchains, with the minimum shared assembler,
linker, image transport and simulator prerequisites. No DAIMOS changes.
Do not alter the DAIMOS loader, executable format, kernel, or syscall ABI.
Preserve local-address ABI, native RAM and performance. C++ is out of scope.
The existing 2124 historical local-address runtime failures are a separate
backlog, not an extended-address failure count.

## EA01: Establish independent KL10B execution

EA01 complete in v56b/v56c: both startup controls and all 92 instruction
assertions plus 20 physical memory observations pass on the installed
KL10B simulator. This is an ISA reference, not compiler acceptance.

Independent second emulator (v56e):

## EA02: Define and implement assembler/object relocation contract

EA02 v56h: DOBJ2 uses typed local/symbol ADDR30 records with signed
36-bit addends of at most 30-bit magnitude. The legacy DXR linker,
p10fold and p10super explicitly reject DOBJ2; darc preserves its
members and objdump displays the new records. The independent oracle
passes all 26 selectors, mixed relocations and malformed-input guards.
The installed production tools remain unchanged until acceptance.

## EA03: Host-only link and execution transport

- [ ] Support multiple TEXT placement ranges and cross-section C calls.
- [ ] Exercise relocation at nonzero sections and section boundaries,
  including function pointers, static initializers and external symbols.

## EA04: GCC C compiler and runtime

- [ ] Audit supported code models; reject unsupported combinations.
- [ ] Validate wide direct aggregate construction, indirect address
  consumers and remaining combined expressions. Arbitrary misaligned
  native-to-native conversion semantics remain open.
- [ ] Retain v57zb ADJBP diagnostic discrepancy: for six-bit pointer
  0460002001000 and count 027777777777, SIMH returns 0530002000777
  instead of 0534002000777; KLH10 passes the same diagnostic image.
  Existing dynamic boundary tests pass. No emulator changes in scope.
- [ ] Remaining cast semantics and aggregate layouts.
- [ ] Minimize exact-width inline arithmetic/access code, including
  shared quotient/remainder computation and constant-position access.
- [ ] Verify additional aggregate layouts, arbitrary packed pointer casts
  and dynamic packed member indices.
- [ ] Verify native byte/halfword/word pointers and explicit-width packed
  data, signed differences, side effects, static and indirect addressing.
- [ ] Validate global stack, direct/indirect calls, aggregate ABI, varargs,
  function pointers and cross-section control flow.
- [ ] Build and validate extended libgcc and freestanding C runtime;
  audit global byte subtraction tables and memory/string operations.
- [ ] Verify multi-section tests in dedicated regressions outside the
  existing compiler matrix. No additional CPU/emulator profiles or C++
  acceptance requirement.

## EA05: KCC C compiler and common ABI

- [ ] Audit dormant MULTI_SECTION implementation and historical runtime
  dependencies. Keep klx rejected until it is genuinely functional.
- [ ] Enable an explicitly selected KL10B compiler build; repair codegen,
  addressing, runtime helpers and startup, using the common host tools.
- [ ] Validate KCC optimization profiles and same pointer/aggregate/call
  semantics as GCC; compare cross-compiler objects and mixed calls.
- [ ] Retain section-0 kl10 behavior and all older CPU configurations.

## EA06: Acceptance and integration

- [ ] Run dedicated extended positive/negative tests and applicable C
  regression cohorts; count only observed runtime outcomes.
- [ ] Replay local-address compiler, assembler, linker and runner guards.
- [ ] Measure native RAM, object word counts and comparable runtime speed;
  reject unintended local-address costs.
- [ ] Document verified ABI and target limitations in pdp10-doc only
  after each completed stage; commit and push each verified repair.
- [ ] Install only accepted toolchain artifacts through local.tar.gz under
  PDP10_PREFIX. DAIMOS implementation remains out of scope.
