/* codegen-kcc-extra: "-Pc99" */
/* External definitions can be decided only after the last file-scope
 * declaration. Unused inline-only bodies may have undefined providers. */
extern int undefined_inline_provider(void);
inline int unused(void) { return undefined_inline_provider(); }
inline int unused_const(void) { static const int x = 9; return x; }
static int shared = 3;
inline int late(int x) { static int n; return shared + x + ++n; }
extern inline int late(int);
int early(int);
inline int early(int x) { return x+2; }
extern inline int provider(int x) { return x+3; }
static inline int internal(int x) { static int n; return x + ++n; }
inline int late_noninline(int x) { return x+4; }
int late_noninline(int);
inline int unused_proto(int);
inline int unused_proto(int x) { return x+5; }
int (*volatile fp)(int) = late;
int main(void)
{
    if (late(4) != 8 || fp(4) != 9) return 1;
    if (early(2) != 4 || provider(2) != 5) return 2;
    if (internal(5) != 6 || internal(5) != 7) return 3;
    if (late_noninline(2) != 6 || fp != late) return 4;
    return 0;
}
