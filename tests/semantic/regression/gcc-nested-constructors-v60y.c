/* Nested automatic constructors must retain their physical bit origin.
 * Neighboring initialized fields detect an over-wide zero fill. */
#define PACKED __attribute__((packed))
#define NOINLINE __attribute__((noinline))
#define CHECK(n, cond) do { fail_id = (n); if (!(cond)) return 1; } while (0)
struct pair { int a, b; };
struct outer { int lead; struct pair p[3]; int tail; };
union choice { int word; struct pair p; };
struct selected { int lead; union choice u; int tail; };
struct small { unsigned char a, b, c; } PACKED;
struct small_outer { unsigned char lead; struct small p; unsigned char tail; } PACKED;
struct cross { unsigned char lead; struct pair p; unsigned char tail; } PACKED;
struct tiny { unsigned char a, b; } PACKED;
struct many { unsigned char lead; struct tiny p[3]; unsigned char tail; } PACKED;
struct range_box { unsigned char lead, a[80], tail; } PACKED;
volatile unsigned fail_id;
static volatile int source = 0123456701234;
static volatile unsigned calls;

static int NOINLINE next(int v)
{
    ++calls;
    return v;
}

static int NOINLINE check_native(int v)
{
    struct outer x = { next(11), { {v,v+1}, {.b=v+2}, {v+3,v+4} }, next(12) };
    struct selected y = { 13, {.p.b=v+5}, 14 };
    int a[2][3] = { {v,v+1,v+2}, {[2]=v+3} };
    CHECK(1, x.lead==11 && x.tail==12 && calls==2);
    CHECK(2, x.p[0].a==v && x.p[0].b==v+1 && x.p[1].a==0 && x.p[1].b==v+2);
    CHECK(3, x.p[2].a==v+3 && x.p[2].b==v+4);
    CHECK(4, y.lead==13 && y.u.p.a==0 && y.u.p.b==v+5 && y.tail==14);
    CHECK(5, a[0][0]==v && a[0][2]==v+2 && a[1][0]==0 && a[1][1]==0 && a[1][2]==v+3);
    CHECK(6, ((struct selected){.lead=3,.u.p.a=v,.tail=4}).u.p.a==v);
    return 0;
}

static int NOINLINE check_packed(int v)
{
    unsigned char n = (unsigned char)v;
    struct small_outer a = { 0123, {.b=n}, 0456 };
    struct cross b = { 017, {.b=v}, 025 };
    struct many c = { 011, { {n,1}, {.b=n}, {2,n} }, 022 };
    struct cross d = { 037, {v,v+1}, 042 };
    CHECK(7, a.lead==0123 && a.p.a==0 && a.p.b==n && a.p.c==0 && a.tail==0456);
    CHECK(8, b.lead==017 && b.p.a==0 && b.p.b==v && b.tail==025);
    CHECK(9, c.lead==011 && c.tail==022 && c.p[0].a==n && c.p[0].b==1);
    CHECK(10, c.p[1].a==0 && c.p[1].b==n && c.p[2].a==2 && c.p[2].b==n);
    CHECK(11, d.lead==037 && d.p.a==v && d.p.b==v+1 && d.tail==042);
    return 0;
}

/* A long GNU range inside a packed subobject must evaluate its value
 * once and preserve the neighboring bytes without per-element code growth. */
static int NOINLINE check_range(int v)
{
    unsigned char n = (unsigned char)v;
    struct range_box a = { 023, {[1 ... 70] = next(n)}, 024 };
    unsigned i;
    CHECK(12, calls==3 && a.lead==023 && a.tail==024);
    for (i=0; i<80; ++i)
        CHECK(13, a.a[i]==((i>=1 && i<=70) ? n : 0));
    return 0;
}

int main(void)
{
    int v=source;
    calls=0;
    if (check_native(v) || check_packed(v) || check_range(v)) return 1;
    fail_id=0;
    return 0;
}
