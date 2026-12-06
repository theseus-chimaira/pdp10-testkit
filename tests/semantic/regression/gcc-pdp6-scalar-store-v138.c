/* Preserve live promoted results and exact full-word stores. */
volatile unsigned fail_id;
static volatile unsigned input;
static unsigned char q;
static unsigned short h;
static volatile unsigned char vq;
static volatile unsigned short vh;
static volatile unsigned word;
static unsigned char bytes[8];
static unsigned short halves[4];
#define NI __attribute__((noinline))

static unsigned NI q_live(unsigned x) { unsigned char y=x; q=y; return y; }
static unsigned NI h_live(unsigned x) { unsigned short y=x; h=y; return y; }
static unsigned NI vq_live(unsigned x) { unsigned char y=x; vq=y; return y; }
static unsigned NI vh_live(unsigned x) { unsigned short y=x; vh=y; return y; }
static void NI q_dead(unsigned x) { unsigned char y=x; q=y; }
static void NI h_dead(unsigned x) { unsigned short y=x; h=y; }
static void NI q_word(unsigned x) { word=(unsigned char)x; }
static void NI h_word(unsigned x) { word=(unsigned short)x; }
static unsigned NI q_index(unsigned x, unsigned i)
{
    unsigned char y=x;
    bytes[i]=y;
    return y;
}
static unsigned NI h_index(unsigned x, unsigned i)
{
    unsigned short y=x;
    halves[i]=y;
    return y;
}
static unsigned NI q_slot(unsigned x)
{
    volatile unsigned char y=x;
    return y;
}
static unsigned NI h_slot(unsigned x)
{
    volatile unsigned short y=x;
    return y;
}
static unsigned NI q_full_slot(unsigned x)
{
    volatile unsigned y=(unsigned char)x;
    return y;
}
static unsigned NI h_full_slot(unsigned x)
{
    volatile unsigned y=(unsigned short)x;
    return y;
}
static unsigned NI q_address(unsigned x)
{
    unsigned y=(unsigned char)x;
    bytes[y&7U]=1;
    return y;
}
static unsigned NI h_address(unsigned x)
{
    unsigned y=(unsigned short)x;
    halves[y&3U]=2;
    return y;
}
#ifndef CASE
#define CASE 0
#endif
int main(void)
{
    static const unsigned values[]={0123456701234U,0,0777,01000,
        0777777,01000000,0400000000000U,0777777777777U,0401,0400001};
    unsigned i,x,eq,eh;
    for(i=0;i<sizeof(values)/sizeof(values[0]);++i) {
        input=values[i]; x=input; eq=x&0777U; eh=x&0777777U;
#if CASE == 0 || CASE == 1
        fail_id=1; if(q_live(x)!=eq || q!=eq) return 1;
#endif
#if CASE == 0 || CASE == 2
        fail_id=2; if(h_live(x)!=eh || h!=eh) return 1;
#endif
#if CASE == 0 || CASE == 3
        fail_id=3; if(vq_live(x)!=eq || vq!=eq) return 1;
#endif
#if CASE == 0 || CASE == 4
        fail_id=4; if(vh_live(x)!=eh || vh!=eh) return 1;
#endif
#if CASE == 0
        fail_id=5; q_dead(x); if(q!=eq) return 1;
        fail_id=6; h_dead(x); if(h!=eh) return 1;
        fail_id=7; q_word(x); if(word!=eq) return 1;
        fail_id=8; h_word(x); if(word!=eh) return 1;
        bytes[1]=0777; bytes[3]=0401;
        fail_id=9; if(q_index(x,2)!=eq || bytes[2]!=eq ||
            bytes[1]!=0777 || bytes[3]!=0401) return 1;
        halves[0]=0777777; halves[2]=0400001;
        fail_id=10; if(h_index(x,1)!=eh || halves[1]!=eh ||
            halves[0]!=0777777 || halves[2]!=0400001) return 1;
        fail_id=11; if(q_slot(x)!=eq) return 1;
        fail_id=12; if(h_slot(x)!=eh) return 1;
        fail_id=13; if(q_full_slot(x)!=eq) return 1;
        fail_id=14; if(h_full_slot(x)!=eh) return 1;
        fail_id=15; if(q_address(x)!=eq || bytes[eq&7U]!=1) return 1;
        fail_id=16; if(h_address(x)!=eh || halves[eh&3U]!=2) return 1;
#endif
    }
    fail_id=0; return 0;
}
