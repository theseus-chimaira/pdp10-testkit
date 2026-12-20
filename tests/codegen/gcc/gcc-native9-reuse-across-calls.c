/* codegen-require-regex: "(?im)^[ \t]*hll[^\n]*%LN9S" */
/* codegen-forbid-regex: "(?im)(?:^[ \t]*hll[^\n]*%LN9S[^\n]*\n(?:(?!^[ \t]*hll[^\n]*%LN9S)[^\n]*\n)*){10}" */
/* codegen-forbid-regex: "(?im)^[ \t]*aos[ \t]+[0-7]*\(0?17\)" */
/* Use the measured long call-chain regression, which reduces linked
   RAM without increasing peak stack.  The local adjusted-coordinate
   proof also applies to O2. Do not retain spilled unit-bias IVs.
   Reuse its original source
   rather than duplicating the workload. */
#include "../../semantic/regression/kcc-byteptr-negative-live-v66e.c"
