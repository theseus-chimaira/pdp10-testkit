/* codegen-kcc-noopt-check: "legacy-noopt-v66g/dimode-sub-zero-fold" */
/* codegen-kcc-policy-only: yes */
/* Migrated original KCC assembly-pattern regression. */
/* codegen-kcc-opt-forbid-regex: "%DISUB" */
typedef long long Dint;
typedef unsigned long long Uint;
Dint ss(Dint x) { return x - 0LL; }
Uint us(Uint x) { return x - 0ULL; }
