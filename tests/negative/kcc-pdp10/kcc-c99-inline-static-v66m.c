/* codegen-kcc-extra: "-Pc99" */
inline int f(void) { static int x; return ++x; }
