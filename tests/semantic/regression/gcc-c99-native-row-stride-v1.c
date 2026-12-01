/* codegen-gcc-extra: "-std=c99" "-pedantic-errors" "-ffreestanding" */
/* Array rows retain their declared extent, even below one word.
   Direct, static and pointer-indexed accesses must agree. */
struct record {
    char lead;
    char c[3][3];
    short h[3][3];
    int tail;
};
static struct record global = {
    17, {{1,2,3},{4,5,6},{7,8,9}},
    {{101,102,103},{104,105,106},{107,108,109}}, 23
};
static char (*gc)[3]=&global.c[1];
static short (*gh)[3]=&global.h[1];
static volatile int index_row=1, index_col=2;

static int check(char (*c)[3], short (*h)[3], int i, int j)
{
    if (c[i][j]!=6 || h[i][j]!=106) return 1;
    c[i][j]=41;
    h[i][j]=141;
    return 0;
}

static int small(void)
{
    char a[3][2][1];
    char (*p)[2][1]=a;
    char (*q)[1]=a[1];
    short b[3][1];
    short (*s)[1]=b;
    a[1][1][0]=42;
    a[2][0][0]=43;
    b[1][0]=1234;
    if (p[1][1][0]!=42 || q[1][0]!=42 || p[2][0][0]!=43) return 1;
    if (&a[2]-p!=2 || &a[1][1]-q!=1 || s[1][0]!=1234) return 2;
    return 0;
}

int main(void)
{
    struct record r;
    char (*c)[3]=r.c;
    short (*h)[3]=r.h;
    int i=index_row, j=index_col;
    r.lead=17;
    r.tail=23;
    r.c[0][2]=3;
    r.c[1][0]=4;
    r.c[1][1]=5;
    r.c[1][2]=6;
    r.c[2][0]=7;
    r.h[0][2]=103;
    r.h[1][0]=104;
    r.h[1][1]=105;
    r.h[1][2]=106;
    r.h[2][0]=107;
    if (&r.c[1]!=c+1 || &r.h[1]!=h+1) return 1;
    if (&r.c[2]-c!=2 || &r.h[2]-h!=2) return 2;
    if (gc!=global.c+1 || gh!=global.h+1) return 3;
    if ((*gc)[2]!=6 || (*gh)[2]!=106) return 4;
    if (check(c,h,i,j)) return 5;
    if (r.c[1][2]!=41 || r.h[1][2]!=141) return 6;
    if (r.lead!=17 || r.tail!=23 ||
        r.c[0][2]!=3 || r.c[1][0]!=4 || r.c[1][1]!=5 || r.c[2][0]!=7 ||
        r.h[0][2]!=103 || r.h[1][0]!=104 || r.h[1][1]!=105 || r.h[2][0]!=107)
        return 7;
    if (check(global.c,global.h,i,j)) return 8;
    if (global.c[1][2]!=41 || global.h[1][2]!=141 ||
        global.c[0][2]!=3 || global.c[2][0]!=7 ||
        global.h[0][2]!=103 || global.h[2][0]!=107 ||
        global.lead!=17 || global.tail!=23) return 9;
    if (small()) return 10;
    return 0;
}
