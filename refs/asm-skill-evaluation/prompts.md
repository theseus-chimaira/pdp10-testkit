# PDP-10 assembly skill evaluation: model-facing prompts

Use the same common prompt and exactly one task per fresh conversation.
Do not send this directory, reference solutions, hidden inputs, timing
results or the other arm's answers to the model. The six cases are held
apart from the preceding calibration fixtures; they are not intended
to be secret from a model already familiar with the architecture.

## Common prompt

Write a complete ASCII DAS source module for a local PDP-6 Type 166
and KA10. Export the routine probe using .globl probe and .text.
Use ordinary PUSHJ 17 / POPJ 17 calling convention. AC0..7 are
volatile; AC10..16 (octal) and AC17 must be preserved at return.
The return value is in AC1. All arithmetic flags are dead on return.
Prioritize correctness, then total resident RAM (including literals
and live stack), then execution time. Do not use global or extended
addressing, JFFO, external functions, self-modifying code, or write
to the supplied input arrays. Return only the complete assembly
source module, without a test driver. Do not read project files.
Decimal numbers must be written unambiguously in DAS.

## local-coordinate

Inputs AC1 and AC2 are arbitrary 36-bit words. Return the unsigned
18-bit result (AC1 + AC2 + 3) modulo 2^18. All input bits are allowed.

## negative-interval

AC1 is a signed 36-bit integer. Return 1 if -16 <= AC1 < 0 and
0 otherwise. Include the signed extrema in the intended domain.

## signed-minimum

AC1 and AC2 are signed 36-bit integers. Return the lesser of the
two original values. All signed values, including ties and
opposite-sign extrema, are allowed.

## four-argument-mix

AC1, AC2, AC3 and AC4 are arbitrary 36-bit words a,b,c,d.
Return ((a+b) modulo 2^36) XOR ((c+d) modulo 2^36).
No signed-overflow restriction is imposed.

## low-signed-half

AC1 is the local word address of a readable word. Return its
low 18-bit half sign-extended to 36 bits. The other half can
contain arbitrary data.

## nonzero-scan

AC1 is the local base address of an array of 36-bit words;
AC2 is its nonnegative word count, from 0 through 4096.
The array occupies a contiguous ordinary memory interval
without address wrap, outside the accumulator address range.
Return the number of nonzero words. For zero count, return
zero without reading any array word. Do not modify the array.
