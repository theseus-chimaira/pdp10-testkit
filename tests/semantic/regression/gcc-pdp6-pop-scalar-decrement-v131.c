/* Ordinary word pointers are not pushdown pointers.  Test integer and
   floating loads, and a load whose original temporary remains live.
   POP_CASE selects individual checks for old-compiler negative controls. */
#ifndef POP_CASE
#define POP_CASE 0
#endif

#define NI __attribute__((noinline))
volatile unsigned fail_id;
static volatile long sink;
static volatile float fsink;
static long words[4]={11,22,33,44};
static float floats[4]={1.0,2.0,3.0,4.0};

static NI long *prev(long *p)
{
    sink=*p;
    return p-1;
}

static NI float *fprev(float *p)
{
    fsink=*p;
    return p-1;
}

static NI long live(long *p,long **q)
{
    long t=*p;
    sink=t;
    --p;
    *q=p;
    return t;
}

int main(void)
{
    long *q;
    if (POP_CASE==0 || POP_CASE==1) {
        fail_id=1;
        if (prev(words+2)!=words+1 || sink!=33) return 1;
    }
    if (POP_CASE==0 || POP_CASE==2) {
        fail_id=2;
        if (fprev(floats+2)!=floats+1 || fsink!=3.0) return 1;
    }
    if (POP_CASE==0 || POP_CASE==3) {
        fail_id=3;
        if (live(words+2,&q)!=33) return 1;
        fail_id=4;
        if (q!=words+1 || sink!=33) return 1;
    }
    fail_id=0;
    return 0;
}
