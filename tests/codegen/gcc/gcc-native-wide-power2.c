/* codegen-forbid-regex: "__(div|mod|udiv|umod)di3" */
/* Optimized native71 signed power-of-two quotients must not import
   a wide division runtime member.  Semantic boundary cases live in
   tests/semantic/c99/c99-signed-wide-power2.c. */
long long q2(long long x) { return x / 2LL; }
long long q65536(long long x) { return x / 65536LL; }
long long qneg(long long x) { return x / -65536LL; }
long long q34(long long x) { return x / (1LL << 34); }
