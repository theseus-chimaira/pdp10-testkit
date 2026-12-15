# Physical-access replay reference

Run the registered manual native-physical-access test with the existing
matched compiler-runtime prefix. It reuses the V202 AAP request-pulse
observer and the original crossword, mixed-grid, halfword-origin and
wide-bitfield C fixtures. The SIMH/AAP functional runs must terminate
with both result words zero. Observations are AAP model requests, not
measurements on physical PDP-6 hardware.

wide-insert-traces.json contains the four distinct ordered trace groups
from the eight passing rows (two compiler versions) of the historical
observe-v1467/report.json. The two versions agreed exactly. The report
SHA256 712c48f90d775ea1901cb210dec2673809d3220fdacf1f8a58bbddbd6d3abf39
matches manifests/PDP6-GCC-PHASE-H-OS-INSERT-MASK-20261211-V1470.json.
The fixture hash and full profile keys are retained in the extracted
oracle. This is a fixed independent regression reference; do not
regenerate it from a candidate merely to make a failure pass.
Original compiler-pair comparisons remain historical evidence.

The current suite uses the canonical AAP source paths and original
read/write-pulse instrumentation. The historical observer entry point
keeps its original name selection and evidence checks. No new
verification framework is introduced.
