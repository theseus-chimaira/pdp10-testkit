/* codegen-forbid: ROT IDPB */
/* codegen-require: DPB */
/* A native HI pointer remains in a preserved AC across a call and
   conditional fallthrough.  Its store must not emit an S=1 stream.
   Unknown and merged logical pointers are covered independently by
   gcc-pdp6-known-hi-selector-v812.c. */
extern int check(int, int, int);
typedef int h16 __attribute__((size(16)));
static volatile h16 sink;

int probe(int seed)
{
    h16 x = 123;
    h16 *p;
    sink = *&x;
    if (!check(sink, 123, 0)) return 0;
    p = &x;
    if (!check(*p, 123, 1)) return 0;
    *p = seed;
    if (!check(x, seed, 2)) return 0;
    if (!check(*p, seed, 3)) return 0;
    return 1;
}
