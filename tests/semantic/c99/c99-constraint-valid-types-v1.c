/* Legal C99 types adjacent to the rejected constraint cases. */
struct incomplete;
typedef int *P;
typedef int *PA[2];
typedef int F(int);
static inline int add1(int x) { return x+1; }
static int invoke(F **restrict p, int x) { return (*p)(x); }
static int check(int n, int a[restrict static 2])
{
    int v[2];
    P restrict p = v;
    PA restrict pairs = {&a[0], &a[1]};
    void *restrict vp = a;
    struct incomplete *restrict ip = 0;
    int (*restrict row)[n] = (int (*)[n]){0};
    F *fp = add1;
    p[0]=3; p[1]=5;
    if (row != 0 || ip != 0 || vp != (void *)a) return 1;
    if (invoke(&fp,p[0]) != 4 || p[1] != 5) return 2;
    if (*pairs[0] != 7 || *pairs[1] != 9) return 3;
    if (sizeof((int[]){1,2,3}) != 3*sizeof(int)) return 4;
    return 0;
}
int main(void) { int a[2]={7,9}; return check(2,a); }
