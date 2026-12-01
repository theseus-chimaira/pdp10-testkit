/* Unary & suppresses array/function decay; array stride is retained. */
static int f(int n) { return n+1; }
static int a[2][3]={{1,2,3},{4,5,6}};
static int (*whole)[2][3]=&a;
static int (*row)[3]=&a[1];
static int (*fun)(int)=&f;
struct record { char c[2][3]; short h[2][3]; };
int main(void)
{
    struct record r;
    int (*p)[2][3]=&a;
    char (*c)[3]=&r.c[0];
    short (*h)[3]=&r.h[0];
    if (whole!=p || sizeof(*p)!=sizeof(a)) return 1;
    if (row!=&a[1] || row-&a[0]!=1 || (*row)[2]!=6) return 2;
    if (&*p!=p || p+1!=&a+1) return 3;
    if (fun!=f || (&f)(7)!=8 || (&*fun)(8)!=9) return 4;
    r.c[1][2]=11; r.h[1][2]=1234;
    if (&r.c[1]-c!=1 || c[1][2]!=11) return 5;
    if (&r.h[1]-h!=1 || h[1][2]!=1234) return 6;
    return 0;
}
