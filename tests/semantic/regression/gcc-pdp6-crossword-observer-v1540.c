/* V1540: V186 crossword access bodies at every native byte origin.
 * V202 markers delimit one store.  Check raw word values independently. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, phase_v1540, input_v1540;
struct rec_1 { unsigned before : 9; unsigned word; unsigned after : 9; } __attribute__((packed));
static void NI write_1(struct rec_1 *p, unsigned value)
{
    struct rec_1 *volatile saved = p;
    saved->word = value;
}
static void NI vwrite_1(volatile struct rec_1 *p, unsigned value)
{
    volatile struct rec_1 *volatile saved = p;
    saved->word = value;
}
struct wrap_1_1 { unsigned char pad[1]; struct rec_1 r; } __attribute__((packed));
struct wrap_1_2 { unsigned char pad[2]; struct rec_1 r; } __attribute__((packed));
struct wrap_1_3 { unsigned char pad[3]; struct rec_1 r; } __attribute__((packed));
struct rec_2 { unsigned before : 18; unsigned word; unsigned after : 9; } __attribute__((packed));
static void NI write_2(struct rec_2 *p, unsigned value)
{
    struct rec_2 *volatile saved = p;
    saved->word = value;
}
static void NI vwrite_2(volatile struct rec_2 *p, unsigned value)
{
    volatile struct rec_2 *volatile saved = p;
    saved->word = value;
}
struct wrap_2_1 { unsigned char pad[1]; struct rec_2 r; } __attribute__((packed));
struct wrap_2_2 { unsigned char pad[2]; struct rec_2 r; } __attribute__((packed));
struct wrap_2_3 { unsigned char pad[3]; struct rec_2 r; } __attribute__((packed));
struct rec_3 { unsigned before : 27; unsigned word; unsigned after : 9; } __attribute__((packed));
static void NI write_3(struct rec_3 *p, unsigned value)
{
    struct rec_3 *volatile saved = p;
    saved->word = value;
}
static void NI vwrite_3(volatile struct rec_3 *p, unsigned value)
{
    volatile struct rec_3 *volatile saved = p;
    saved->word = value;
}
struct wrap_3_1 { unsigned char pad[1]; struct rec_3 r; } __attribute__((packed));
struct wrap_3_2 { unsigned char pad[2]; struct rec_3 r; } __attribute__((packed));
struct wrap_3_3 { unsigned char pad[3]; struct rec_3 r; } __attribute__((packed));
union watch_v1540 { unsigned long raw[4];
    struct rec_1 r1_0;
    struct wrap_1_1 r1_1;
    struct wrap_1_2 r1_2;
    struct wrap_1_3 r1_3;
    struct rec_2 r2_0;
    struct wrap_2_1 r2_1;
    struct wrap_2_2 r2_2;
    struct wrap_2_3 r2_3;
    struct rec_3 r3_0;
    struct wrap_3_1 r3_1;
    struct wrap_3_2 r3_2;
    struct wrap_3_3 r3_3;
};
union watch_v1540 watch_scalar;
static void insert_v1540(unsigned long *w, unsigned pos, unsigned long value)
{
    unsigned b;
    for (b=0;b<36;++b) {
        unsigned n=pos+b;
        unsigned long mask=1UL<<(35-n%36);
        if ((value>>(35-b))&1UL) w[n/36]|=mask;
        else w[n/36]&=~mask;
    }
}
static void init_v1540(unsigned long *w)
{
    volatile unsigned long *p=watch_scalar.raw;
    unsigned i;
    for(i=0;i<4;i++) p[i]=w[i]=0123456701234UL+i;
}
static int verify_v1540(unsigned long *w)
{
    volatile unsigned long *p=watch_scalar.raw;
    unsigned i;
    for(i=0;i<4;i++) if(p[i]!=w[i]) return 0;
    return 1;
}
static int NI check_1_v1540(unsigned value)
{
    unsigned long w[4];
    struct rec_1 *p;
    unsigned i;
    for(i=0;i<4;i++) {
        switch(i) {
        case 0:p=&watch_scalar.r1_0;break;
        case 1:p=&watch_scalar.r1_1.r;break;
        case 2:p=&watch_scalar.r1_2.r;break;
        case 3:p=&watch_scalar.r1_3.r;break;
        default:return 1;
        }
        fail_id=100+i*2;
        init_v1540(w);insert_v1540(w,9+i*9,value);
        phase_v1540=1;write_1(p,value);phase_v1540=0;
        if(!verify_v1540(w)) return 1;
        fail_id=101+i*2;
        init_v1540(w);insert_v1540(w,9+i*9,~value);
        phase_v1540=1;vwrite_1(p,~value);phase_v1540=0;
        if(!verify_v1540(w)) return 1;
    }
    return 0;
}
static int NI check_2_v1540(unsigned value)
{
    unsigned long w[4];
    struct rec_2 *p;
    unsigned i;
    for(i=0;i<4;i++) {
        switch(i) {
        case 0:p=&watch_scalar.r2_0;break;
        case 1:p=&watch_scalar.r2_1.r;break;
        case 2:p=&watch_scalar.r2_2.r;break;
        case 3:p=&watch_scalar.r2_3.r;break;
        default:return 1;
        }
        fail_id=200+i*2;
        init_v1540(w);insert_v1540(w,18+i*9,value);
        phase_v1540=1;write_2(p,value);phase_v1540=0;
        if(!verify_v1540(w)) return 1;
        fail_id=201+i*2;
        init_v1540(w);insert_v1540(w,18+i*9,~value);
        phase_v1540=1;vwrite_2(p,~value);phase_v1540=0;
        if(!verify_v1540(w)) return 1;
    }
    return 0;
}
static int NI check_3_v1540(unsigned value)
{
    unsigned long w[4];
    struct rec_3 *p;
    unsigned i;
    for(i=0;i<4;i++) {
        switch(i) {
        case 0:p=&watch_scalar.r3_0;break;
        case 1:p=&watch_scalar.r3_1.r;break;
        case 2:p=&watch_scalar.r3_2.r;break;
        case 3:p=&watch_scalar.r3_3.r;break;
        default:return 1;
        }
        fail_id=300+i*2;
        init_v1540(w);insert_v1540(w,27+i*9,value);
        phase_v1540=1;write_3(p,value);phase_v1540=0;
        if(!verify_v1540(w)) return 1;
        fail_id=301+i*2;
        init_v1540(w);insert_v1540(w,27+i*9,~value);
        phase_v1540=1;vwrite_3(p,~value);phase_v1540=0;
        if(!verify_v1540(w)) return 1;
    }
    return 0;
}
int main(void)
{
    static const unsigned values[]={0,1,0777,01000,0777777,
        01000000,0123456701234U,0400000000000U,0777777777777U};
    unsigned i;
    for(i=0;i<sizeof(values)/sizeof(values[0]);i++) {
        input_v1540=values[i];
        if(check_1_v1540(input_v1540)||check_2_v1540(input_v1540)||
           check_3_v1540(input_v1540)) return 1;
    }
    fail_id=0;return 0;
}
