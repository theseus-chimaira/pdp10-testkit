/* codegen-kcc-extra: "-Pc99" */
/* Parameter adjustment, qualifier placement and prototype-only extents. */
static volatile int calls;
static int bound(int n) { ++calls; return n; }
static int last(int n, int a[const static bound(n)]);
static int last(int n, int a[static const restrict bound(n++)])
{
    if (sizeof(a) != sizeof(int *)) return -1;
    a[0] += 1; /* pointer is const, element is not */
    return n + a[n-2];
}
static int rows(int n, int m, int a[*][*]);
static int rows(int n, int m, int a[static bound(n++)][bound(m++)])
{
    if (sizeof(*a) != 3*sizeof(int)) return -2;
    return n*100+m*10+a[1][2];
}
static int (*fp)(int n, int m, int a[*][*]) = rows;
static int rowptr(int n, int (*p)[*]);
static int rowptr(int n, int (*p)[n]) { return p[1][n-1]; }
static int fixed(int a[*][*]);
static int fixed(int a[][3]) { return a[1][2]; }
static int deref(int *n, int a[*n]) { return a[0]; }
static int vol(int a[volatile]) { a++; return a[0]; }
static int unnamed(int [const *]);
static int unnamed(int *a) { return a[0]; }
static int old(a) int a[const 3]; { return a[1]; }
int main(void)
{
    int a[2][3]={{1,2,3},{4,5,6}};
    int n = 3;
    if (calls || last(3,a[0]) != 7 || calls != 1 || a[0][0] != 2) return 1;
    if (rows(2,3,a) != 346 || calls != 3) return 2;
    if (fp(2,3,a) != 346 || calls != 5) return 3;
    if (rowptr(3,a) != 6 || fixed(a) != 6) return 4;
    if (deref(&n,a[0]) != 2 || vol(a[0]) != 2 || unnamed(a[0]) != 2 || old(a[0]) != 2) return 5;
    return 0;
}
