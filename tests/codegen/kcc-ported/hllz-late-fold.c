/* codegen-kcc-noopt-check: "legacy-noopt-v66g/hllz-late-fold" */
/* codegen-kcc-policy-only: yes */
/* Migrated KCC assembly assertions. */
/* codegen-kcc-opt-require-regex: "(?ims)^highmask:\\s*\\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\\s*hllz\\s+[0-7]+,0\\([0-7]+\\)" */
/* codegen-kcc-opt-forbid-regex: "(?ims)^highmask:\\s*\\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:).)*?^\\s*trz\\s+[0-7]+,777777" */
unsigned long highmask(unsigned long *p)
{
    unsigned long x;

    x = *p;
    return x & 0777777000000UL;
}
