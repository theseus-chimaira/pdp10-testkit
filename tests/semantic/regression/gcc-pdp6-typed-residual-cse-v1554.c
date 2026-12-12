/* Native9 symbolic residuals across calls, branches and mutable definitions.
 * Compare pointer bits and raw-word contents independently of CSE. */
#define NI __attribute__((noinline))
union data_v1554 { unsigned long w[4]; unsigned char b[16]; };
static union data_v1554 g, h;
volatile unsigned fail_id, selector_v1554, effect_v1554;

static void NI touch_v1554(unsigned v)
{
    effect_v1554 += v;
}

static unsigned NI raw_v1554(union data_v1554 *p, unsigned i)
{
    unsigned long w=p->w[i/4];
    return (unsigned)((w>>(27-9*(i%4)))&0777UL);
}

#define CONST_ORIGIN(N) \
static int NI constant_##N(unsigned flag) \
{ \
    unsigned char *p=&g.b[N]; \
    if(flag) touch_v1554(flag); \
    else touch_v1554(2); \
    if ((unsigned long)(p+1)!=(unsigned long)&g.b[(N)+1]) return 1; \
    if (*(p+1)!=raw_v1554(&g,(N)+1)) return 2; \
    if (flag) touch_v1554(3); \
    if ((unsigned long)(p+2)!=(unsigned long)&g.b[(N)+2]) return 3; \
    if (*(p+2)!=raw_v1554(&g,(N)+2)) return 4; \
    if ((unsigned long)(p+3)!=(unsigned long)&g.b[(N)+3]) return 5; \
    if (*(p+3)!=raw_v1554(&g,(N)+3)) return 6; \
    return 0; \
}
CONST_ORIGIN(0)
CONST_ORIGIN(1)
CONST_ORIGIN(2)
CONST_ORIGIN(3)

static int NI variable_v1554(unsigned flag)
{
    unsigned char *p;
    union data_v1554 *which;
    unsigned i, origin;
    if (flag) { p=&g.b[1]; which=&g; origin=1; }
    else { p=&h.b[2]; which=&h; origin=2; }
    touch_v1554(flag);
    for (i=0;i<4;i++) {
        if (*(p+1)!=raw_v1554(which,origin+i+1)) return 1;
        if (*(p+2)!=raw_v1554(which,origin+i+2)) return 2;
        if (*(p+3)!=raw_v1554(which,origin+i+3)) return 3;
        p++;
    }
    if (flag) p=&h.b[3];
    else p=&g.b[0];
    touch_v1554(flag);
    if (flag) return (unsigned long)(p+3)!=(unsigned long)&h.b[6];
    return (unsigned long)(p+3)!=(unsigned long)&g.b[3];
}

int main(void)
{
    unsigned i, f;
    for(i=0;i<4;i++) {
        g.w[i]=0123456701234UL+i*01001001001UL;
        h.w[i]=0765432107654UL-i*01001001001UL;
    }
    for(i=0;i<2;i++) {
        selector_v1554=i; f=selector_v1554;
        fail_id=1; if(constant_0(f)) return 1;
        fail_id=2; if(constant_1(f)) return 2;
        fail_id=3; if(constant_2(f)) return 3;
        fail_id=4; if(constant_3(f)) return 4;
        fail_id=5; if(variable_v1554(f)) return 5;
    }
    fail_id=0; return 0;
}
