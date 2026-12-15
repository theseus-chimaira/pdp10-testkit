static volatile int divisor, table[4];
static volatile int result;
volatile int fail_id;
static int remainder;
#define NI __attribute__((noinline))
static int NI qreg(int a,int b) { return a/b; }
static int NI rreg(int a,int b) { return a%b; }
static int NI qr(int a,int b,int *p) { *p=a%b; return a/b; }
static int NI qmem(int a) { return a/divisor; }
static int NI rmem(int a) { return a%divisor; }
static int NI qidx(int a,volatile int *p,int i) { return a/p[i]; }
static int NI ridx(int a,volatile int *p,int i) { return a%p[i]; }
static const int cases[][4] = {
 {(-34359738367L-1L),-123457L,278313L,-50327L},
 {(-34359738367L-1L),-3L,11453246122L,-2L},
 {(-34359738367L-1L),-2L,17179869184L,0L},
 {(-34359738367L-1L),1L,(-34359738367L-1L),0L},
 {(-34359738367L-1L),2L,-17179869184L,0L},
 {(-34359738367L-1L),3L,-11453246122L,-2L},
 {(-34359738367L-1L),123457L,-278313L,-50327L},
 {(-34359738367L-1L),34359738367L,-1L,-1L},
 {-34359738367L,-123457L,278313L,-50326L},
 {-34359738367L,-3L,11453246122L,-1L},
 {-34359738367L,-2L,17179869183L,-1L},
 {-34359738367L,-1L,34359738367L,0L},
 {-34359738367L,1L,-34359738367L,0L},
 {-34359738367L,2L,-17179869183L,-1L},
 {-34359738367L,3L,-11453246122L,-1L},
 {-34359738367L,123457L,-278313L,-50326L},
 {-34359738367L,34359738367L,-1L,0L},
 {-1234567L,-123457L,9L,-123454L},
 {-1234567L,-3L,411522L,-1L},
 {-1234567L,-2L,617283L,-1L},
 {-1234567L,-1L,1234567L,0L},
 {-1234567L,1L,-1234567L,0L},
 {-1234567L,2L,-617283L,-1L},
 {-1234567L,3L,-411522L,-1L},
 {-1234567L,123457L,-9L,-123454L},
 {-1234567L,34359738367L,0L,-1234567L},
 {-7L,-123457L,0L,-7L},
 {-7L,-3L,2L,-1L},
 {-7L,-2L,3L,-1L},
 {-7L,-1L,7L,0L},
 {-7L,1L,-7L,0L},
 {-7L,2L,-3L,-1L},
 {-7L,3L,-2L,-1L},
 {-7L,123457L,0L,-7L},
 {-7L,34359738367L,0L,-7L},
 {0L,-123457L,0L,0L},
 {0L,-3L,0L,0L},
 {0L,-2L,0L,0L},
 {0L,-1L,0L,0L},
 {0L,1L,0L,0L},
 {0L,2L,0L,0L},
 {0L,3L,0L,0L},
 {0L,123457L,0L,0L},
 {0L,34359738367L,0L,0L},
 {7L,-123457L,0L,7L},
 {7L,-3L,-2L,1L},
 {7L,-2L,-3L,1L},
 {7L,-1L,-7L,0L},
 {7L,1L,7L,0L},
 {7L,2L,3L,1L},
 {7L,3L,2L,1L},
 {7L,123457L,0L,7L},
 {7L,34359738367L,0L,7L},
 {34359738367L,-123457L,-278313L,50326L},
 {34359738367L,-3L,-11453246122L,1L},
 {34359738367L,-2L,-17179869183L,1L},
 {34359738367L,-1L,-34359738367L,0L},
 {34359738367L,1L,34359738367L,0L},
 {34359738367L,2L,17179869183L,1L},
 {34359738367L,3L,11453246122L,1L},
 {34359738367L,123457L,278313L,50326L},
 {34359738367L,34359738367L,1L,0L},
};
int main(void)
{
    unsigned i; int a,b,q,r;
    for(i=0;i<sizeof(cases)/sizeof(cases[0]);++i) {
        a=cases[i][0]; b=cases[i][1]; q=cases[i][2]; r=cases[i][3];
        divisor=b; table[2]=b;
        result=qreg(a,b); if(result!=q) return 1;
        result=rreg(a,b); if(result!=r) return 2;
        result=qmem(a); if(result!=q) return 3;
        result=rmem(a); if(result!=r) return 4;
        result=qidx(a,table,2); if(result!=q) return 5;
        result=ridx(a,table,2); if(result!=r) return 6;
        result=qr(a,b,&remainder); if(result!=q || remainder!=r) return 7;
    }
    fail_id=0; return 0;
}
