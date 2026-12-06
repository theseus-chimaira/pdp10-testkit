/* Exercise physical field positions and union argument sizes.
 * Only the record member is active, including in the small union. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, input;
#define TEST(N,B) \
struct rec_##N { unsigned before:B; unsigned word; unsigned after:9; } \
    __attribute__((packed)); \
union u_##N { struct rec_##N r; unsigned words[3]; }; \
static union u_##N g_##N; \
static unsigned NI put_##N(volatile union u_##N *p,unsigned v) \
{ return p->r.word=v; } \
static unsigned NI param_##N(union u_##N u,unsigned v) \
{ \
    u.r.word=v; \
    if(u.r.before!=0123 || u.r.after!=0456)return ~v; \
    return u.r.word; \
} \
static int NI check_##N(unsigned v) \
{ \
    g_##N.r.before=0123; g_##N.r.after=0456; g_##N.r.word=0; \
    fail_id=(N)*10+1; if(put_##N(&g_##N,v)!=v || g_##N.r.word!=v)return 1; \
    fail_id=(N)*10+2; if(g_##N.r.before!=0123 || g_##N.r.after!=0456)return 1; \
    fail_id=(N)*10+3; if(param_##N(g_##N,~v)!=~v || g_##N.r.word!=v)return 1; \
    return 0; \
}
TEST(1,9)
TEST(2,18)
TEST(3,27)
struct small { unsigned before:9; signed int field:9; unsigned after:18; }
    __attribute__((packed));
union one { struct small r; unsigned word; };
static union one single;
static int NI tiny(union one u,int v)
{
    u.r.field=v;
    if(u.r.before!=0123 || u.r.after!=0456)return 01000;
    return u.r.field;
}
static int NI tinyv(volatile union one u,int v)
{
    u.r.field=v;
    if(u.r.before!=0123 || u.r.after!=0456)return 01000;
    return u.r.field;
}
int main(void)
{
    static const unsigned values[]={0,1,0377,0400,0777,01000,0777777,
        0123456701234U,0400000000000U,0777777777777U};
    unsigned k,v,low;
    int e;
    single.r.before=0123;single.r.after=0456;single.r.field=-1;
    for(k=0;k<sizeof(values)/sizeof(values[0]);++k) {
        input=values[k]; v=input;
        if(check_1(v)||check_2(v)||check_3(v))return 1;
        low=v&0777;e=(int)(low&0400?low|~0777U:low);
        fail_id=41;if(tiny(single,(int)v)!=e)return 1;
        fail_id=42;if(tinyv(single,(int)v)!=e)return 1;
        fail_id=43;if(single.r.before!=0123 || single.r.after!=0456 ||
                      single.r.field!=-1)return 1;
    }
    fail_id=0;return 0;
}
