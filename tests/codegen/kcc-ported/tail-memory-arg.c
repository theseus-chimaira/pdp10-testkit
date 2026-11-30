/* codegen-kcc-noopt-check: "legacy-noopt-v66g/tail-memory-arg" */
/* codegen-kcc-policy-only: yes */
/* KCC source and original assembly policies. */
/* codegen-kcc-opt-require-regex: "(?i)move\\s+1,rootvp" "(?i)jrst\\s+target" */
/* codegen-kcc-opt-forbid-regex: "(?i)move\\s+[5-7],rootvp" */
extern int *rootvp;
extern int target(int *, int, int, int);

int wrap(int a, int b, int c)
{
    return target(rootvp, a, b, c);
}
