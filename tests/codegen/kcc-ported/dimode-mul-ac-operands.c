/* codegen-kcc-policy-only: yes */
/* Full MUL retains modular bit 35; IMUL cannot on overflow. */
/* codegen-kcc-check: "dimode-mul-ac-operands-v65z" */
long long smul(long long a, long long b) { return a * b; }
unsigned long long umul(unsigned long long a, unsigned long long b) { return a * b; }
