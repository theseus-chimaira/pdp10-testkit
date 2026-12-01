/* codegen-kcc-policy-only: yes */
/* Preserves the original KCC assembly checks. */
/* codegen-kcc-check: "adjbp-shared-scratch-v66g" */
char *f(char *p, int i) { return p + i; }
char *g(char *p, int i) { return p + i + 1; }
