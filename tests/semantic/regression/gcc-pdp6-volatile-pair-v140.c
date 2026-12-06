/* Volatile pair accesses must survive word splitting, even when the
   value is discarded.  A volatile pointer is evaluated only once per
   pair access.  The companion checker verifies accesses in assembly. */
typedef unsigned long W;
typedef unsigned long long U;
typedef union { double d; W w[2]; } DF;
#define NI __attribute__((noinline))
volatile unsigned fail_id;
struct di_record { W before; U value; W after; };
struct df_record { W before; DF value; W after; };
static volatile struct di_record di[2];
static volatile struct df_record df[2];
static volatile unsigned index_value;

void NI discard_di(volatile U *p)
{
    volatile U *volatile q=p;
    (void)*q;
}
void NI discard_df(volatile double *p)
{
    volatile double *volatile q=p;
    (void)*q;
}
void NI repeat_di(volatile U *p)
{
    volatile U *volatile q=p;
    (void)*q;
    (void)*q;
}
void NI discard_direct_di(volatile struct di_record *p)
{
    (void)p->value;
}
void NI discard_direct_df(volatile struct df_record *p)
{
    (void)p->value.d;
}
U NI load_di(volatile U *p)
{
    volatile U *volatile q=p;
    return *q;
}
double NI load_df(volatile double *p)
{
    volatile double *volatile q=p;
    return *q;
}
unsigned NI low_di(volatile U *p)
{
    volatile U *volatile q=p;
    return (unsigned)*q;
}
void NI store_di(volatile U *p,U x)
{
    volatile U *volatile q=p;
    *q=x;
}
void NI store_df(volatile double *p,double x)
{
    volatile double *volatile q=p;
    *q=x;
}
void NI copy_di(volatile struct di_record *d,
                const volatile struct di_record *s)
{
    d->value=s->value;
}
void NI copy_df(volatile struct df_record *d,
                const volatile struct df_record *s)
{
    d->value.d=s->value.d;
}
int main(void)
{
    const U wide=0123456701234567012345ULL;
    unsigned n;
    di[0].before=0123; di[0].after=0456;
    di[1].before=0765; di[1].after=0432;
    df[0].before=0111; df[0].after=0222;
    df[1].before=0333; df[1].after=0444;
    di[0].value=wide; di[1].value=0;
    df[0].value.w[0]=0201400000000UL;
    df[0].value.w[1]=0123456701234UL;
    df[1].value.d=0.0;
    index_value=0; n=index_value;
    discard_di(&di[n].value);
    discard_df(&df[n].value.d);
    repeat_di(&di[n].value);
    discard_direct_di(&di[n]);
    discard_direct_df(&df[n]);
    fail_id=1; if(load_di(&di[n].value)!=wide) return 1;
    fail_id=2; if(low_di(&di[n].value)!=(unsigned)wide) return 1;
    fail_id=3; store_di(&di[1].value,wide);
    if(di[1].value!=wide) return 1;
    fail_id=4; copy_di(&di[1],&di[0]); copy_di(&di[0],&di[0]);
    if(di[1].value!=wide || di[0].value!=wide) return 1;
    fail_id=5; store_df(&df[1].value.d,load_df(&df[n].value.d));
    if(df[1].value.w[0]!=df[0].value.w[0] ||
       df[1].value.w[1]!=df[0].value.w[1]) return 1;
    fail_id=6; df[1].value.d=0.0; copy_df(&df[1],&df[0]);
    copy_df(&df[0],&df[0]);
    if(df[1].value.w[0]!=0201400000000UL ||
       df[1].value.w[1]!=0123456701234UL) return 1;
    fail_id=7; if(di[0].before!=0123 || di[0].after!=0456 ||
       di[1].before!=0765 || di[1].after!=0432 ||
       df[0].before!=0111 || df[0].after!=0222 ||
       df[1].before!=0333 || df[1].after!=0444) return 1;
    fail_id=0; return 0;
}
