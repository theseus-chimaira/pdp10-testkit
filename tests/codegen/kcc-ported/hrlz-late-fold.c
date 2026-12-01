/* codegen-kcc-noopt-check: "legacy-noopt-v66g/hrlz-late-fold" */
/* codegen-kcc-policy-only: yes */
/* Migrated KCC assembly assertions. */
/* codegen-kcc-opt-require-regex: "(?i)hrlz" */
/* codegen-kcc-opt-forbid-regex: "(?im)^\\s*lsh\\s+.*,22" */
unsigned long f(unsigned long x)
{
    return (x & 0777777UL) << 18;
}

unsigned long g(unsigned long *p)
{
    return (*p & 0777777UL) << 18;
}
