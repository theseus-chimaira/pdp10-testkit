/* Native narrow stack homes, packed neighbors, and bounded counters. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, __test_exit, input;
typedef int h18 __attribute__((mode(HI)));
typedef unsigned int uh18 __attribute__((mode(HI)));
struct result_v959 { unsigned w[8]; };
static NI struct result_v959 narrow_v959(unsigned char b, signed char sb,
    unsigned short h, short sh, uh18 n, h18 sn, unsigned x)
{
    struct result_v959 r;
    volatile unsigned char *bp=&b;
    volatile signed char *sbp=&sb;
    volatile unsigned short *hp=&h;
    volatile short *shp=&sh;
    volatile uh18 *np=&n;
    volatile h18 *snp=&sn;
    r.w[0]=b; r.w[1]=h;
    *bp=(unsigned char)x; *sbp=(signed char)x;
    *hp=(unsigned short)x; *shp=(short)x;
    *np=(uh18)x; *snp=(h18)x;
    r.w[2]=b; r.w[3]=(unsigned)sb;
    r.w[4]=h; r.w[5]=(unsigned)sh;
    r.w[6]=n; r.w[7]=(unsigned)sn;
    return r;
}
static NI unsigned packed_v959(unsigned x)
{
    volatile unsigned char b[8];
    volatile uh18 h[4];
    volatile unsigned char *bp=&b[3];
    volatile uh18 *hp=&h[1];
    unsigned i;
    for(i=0;i<8;i++)b[i]=(unsigned char)(0100+i);
    for(i=0;i<4;i++)h[i]=(uh18)(0123400+i);
    *bp=(unsigned char)x; *hp=(uh18)x;
    for(i=0;i<8;i++)if(b[i]!=(i==3?(x&0777U):0100+i))return 1;
    for(i=0;i<4;i++)if(h[i]!=(i==1?(x&0777777U):0123400+i))return 2;
    return 0;
}
static NI unsigned loops_v959(unsigned x)
{
    volatile unsigned a[19]; unsigned i;
    for(i=0;i<19;++i)a[i]=~x;
    for(i=3;i<16;++i)a[i]=x;
    for(i=0;i<19;++i)if(a[i]!=((i>=3&&i<16)?x:~x))return 1;
    for(i=5;i<5;++i)a[i]=0;
    if(a[5]!=x || i!=5)return 2;
    for(i=0;i<19;++i){if(i==7)break; a[i]=i;}
    if(i!=7 || a[6]!=6 || a[7]!=x)return 3;
    return 0;
}
int main(void)
{
    static const unsigned patterns[]={0,1,0377,0400,0777,077777,
       0100000,0177777,0400000,0777777,0777777777777U};
    unsigned k,x; struct result_v959 r;
    for(k=0;k<sizeof(patterns)/sizeof(patterns[0]);++k) {
        input=patterns[k]; x=input;
        fail_id=1; r=narrow_v959(0377,-1,012345,-1,1,-1,x);
        if(r.w[0]!=0377 || r.w[1]!=012345 || r.w[2]!=(x&0777U)
           || r.w[3]!=(unsigned)(signed char)x
           || r.w[4]!=(unsigned)(unsigned short)x
           || r.w[5]!=(unsigned)(short)x
           || r.w[6]!=(x&0777777U) || r.w[7]!=(unsigned)(h18)x)return 1;
        fail_id=2; if(packed_v959(x))return 2;
        fail_id=3; if(loops_v959(x))return 3;
    }
    fail_id=0; return 0;
}
