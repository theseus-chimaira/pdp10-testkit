/* Exercise all four legacy min/max fusions, inside and outside their
   supported constant domain. Check the memory update independently. */
volatile unsigned fail_id;
#define NI __attribute__((noinline))
#define FN(name,op,cmp,k) static int NI name(int *p) \
{ int x = op *p; return x cmp (k) ? x : (k); }
#define GROUP(tag,k) \
 FN(imax##tag,++,>,k) FN(imin##tag,++,<,k) \
 FN(dmax##tag,--,>,k) FN(dmin##tag,--,<,k)
GROUP(m5,-5) GROUP(m2,-2) GROUP(m1,-1) GROUP(z,0)
GROUP(p1,1) GROUP(p2,2) GROUP(p5,5)
static volatile int word;
static int NI vbranch(int d)
{
    if (d) ++word; else --word;
    if (word > 0) return 7;
    return 3;
}
/* Preserve the address when a returned update is used beside a load. */
static int NI branchcopy(int *p, int d)
{
    int x;
    if (d) x = ++*p; else x = --*p;
    if (x > 0) return x + p[1];
    return x - p[1];
}
#define CHECK(fn,k,delta,rel) do { \
    int actual, expected, updated; \
    x = i; updated = i + (delta); \
    expected = updated rel (k) ? updated : (k); \
    ++fail_id; actual = fn(&x); \
    if (actual != expected || x != updated) return 1; \
} while (0)
#define TEST(tag,k) \
 CHECK(imax##tag,k,1,>); CHECK(imin##tag,k,1,<); \
 CHECK(dmax##tag,k,-1,>); CHECK(dmin##tag,k,-1,<)
int main(void)
{
    int i, x, a[2];
    fail_id = 0;
    for (i=-8; i<=8; ++i) {
        TEST(m5,-5); TEST(m2,-2); TEST(m1,-1); TEST(z,0);
        TEST(p1,1); TEST(p2,2); TEST(p5,5);
        ++fail_id; word=i;
        if (vbranch(1) != (i+1>0 ? 7:3) || word!=i+1) return 1;
        ++fail_id; word=i;
        if (vbranch(0) != (i-1>0 ? 7:3) || word!=i-1) return 1;
        ++fail_id; a[0]=i; a[1]=19;
        if (branchcopy(a,1) != i+1+(i+1>0?19:-19) || a[0]!=i+1 || a[1]!=19) return 1;
        ++fail_id; a[0]=i; a[1]=19;
        if (branchcopy(a,0) != i-1+(i-1>0?19:-19) || a[0]!=i-1 || a[1]!=19) return 1;
    }
    fail_id=0; return 0;
}
