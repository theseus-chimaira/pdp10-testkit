/* codegen-kcc-policy-only: yes */
/* codegen-require-regex: "(?im)^\$helper:" */
/* codegen-kcc-diagnostic-count-regex: "1:\[Warning\] inline function given attribute noinline" "2:\[Warning\] return statement in noreturn function" */
extern void die(void) __attribute__((__noreturn__));
static inline void __attribute__((__noinline__)) helper(void) { }
__attribute__((noreturn)) void bad(void) { return; }
#if defined(__COMPILER_KCC__)
_Noreturn void bad2(void) { return; }
#else
__attribute__((noreturn)) void bad2(void) { return; }
#endif
void use(void) { helper(); die(); }
