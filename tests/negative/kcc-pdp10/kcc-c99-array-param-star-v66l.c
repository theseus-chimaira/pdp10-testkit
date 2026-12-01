/* codegen-kcc-extra: "-Pc99" */
/* Explicit [*] cannot occur in a definition. */
int f(int a[*]) { return a[0]; }
