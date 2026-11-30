/* codegen-kcc-noopt-check: "legacy-noopt-v66g/adjbp-small-constant-pdp6" */
/* codegen-kcc-policy-only: yes */
/* KCC ADJBP constant increment regression: pdp6. */
/* codegen-kcc-opt-forbid-regex: "%ADJBPH" */
/* codegen-kcc-opt-require-regex: "(?ims)\\A(?:(?!^\\s*ibp\\s).)*^\\s*ibp\\s[^\\n]*\\n(?:(?!^\\s*ibp\\s).)*^\\s*ibp\\s[^\\n]*\\n(?:(?!^\\s*ibp\\s).)*\\Z" */
char *f(char *p)
{
        return p + 2;
}
