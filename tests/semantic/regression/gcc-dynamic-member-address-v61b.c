/* The address of a runtime-selected member must retain the index
 * regardless of how the containing record's address was constructed. */
#define NOINLINE __attribute__((noinline))
#define CHECK(n,c) do { fail_id=(n); if (!(c)) return 1; } while (0)

typedef unsigned char byte;
typedef unsigned short half;
struct wide {
    unsigned long before;
    byte b[12];
    half h[6];
    unsigned long after;
};
struct narrow {
    half tag;
    byte b[6];
};
struct packed {
    byte prefix;
    byte b[3];
} __attribute__((packed));
static struct wide w[3];
static struct narrow n;
static struct packed p;
volatile unsigned fail_id, vi, calls;

static unsigned NOINLINE index_once(unsigned i)
{
    ++calls;
    return i;
}
static byte *NOINLINE narrow_at(struct narrow *r, unsigned i)
{
    return &r->b[i];
}
static byte *NOINLINE packed_at(struct packed *r, unsigned i)
{
    return &r->b[i];
}
static byte *NOINLINE wide_at(struct wide *r, unsigned i)
{
    return &r->b[i];
}
static half *NOINLINE half_at(struct wide *r, unsigned i)
{
    return &r->h[i];
}
static int NOINLINE check_wide(void)
{
    unsigned i;
    struct wide local;
    byte *b=w[1].b, *lb=local.b;
    half *h=w[1].h, *lh=local.h;
    w[1].before=0123456701234UL;
    w[1].after=0765432107654UL;
    for (i=0;i<12;++i) {
        b[i]=0400+i;
        lb[i]=0300+i;
    }
    for (i=0;i<6;++i) {
        h[i]=0400000+i;
        lh[i]=0300000+i;
    }
    for (i=0;i<12;++i) {
        vi=i;
        CHECK(1,&w[1].b[vi]==b+i);
        CHECK(2,wide_at(&w[1],vi)==b+i);
        CHECK(3,&local.b[vi]==lb+i);
        CHECK(4,*wide_at(&local,vi)==0300+i);
        CHECK(5,*wide_at(&w[1],vi)==0400+i);
    }
    for (i=0;i<6;++i) {
        vi=i;
        CHECK(6,&w[1].h[vi]==h+i);
        CHECK(7,half_at(&w[1],vi)==h+i);
        CHECK(8,&local.h[vi]==lh+i);
        CHECK(9,*half_at(&local,vi)==0300000+i);
        CHECK(10,*half_at(&w[1],vi)==0400000+i);
    }
    calls=0;
    CHECK(11,&w[1].b[index_once(7)]==b+7 && calls==1);
    calls=0;
    CHECK(12,&w[1].h[index_once(3)]==h+3 && calls==1);
    CHECK(13,w[1].before==0123456701234UL && w[1].after==0765432107654UL);
    return 0;
}
static int NOINLINE check_narrow(void)
{
    unsigned i;
    byte *b=n.b, *pb=p.b;
    n.tag=0654321U;
    p.prefix=0777;
    for (i=0;i<6;++i) b[i]=0400+i;
    for (i=0;i<3;++i) pb[i]=0200+i;
    for (i=0;i<6;++i) {
        vi=i;
        CHECK(14,&n.b[vi]==b+i);
        CHECK(15,narrow_at(&n,vi)==b+i);
        CHECK(16,*narrow_at(&n,vi)==0400+i);
    }
    for (i=0;i<3;++i) {
        vi=i;
        CHECK(17,&p.b[vi]==pb+i);
        CHECK(18,packed_at(&p,vi)==pb+i);
        CHECK(19,*packed_at(&p,vi)==0200+i);
    }
    CHECK(20,n.tag==0654321U && p.prefix==0777);
    return 0;
}
/* The selected field is fixed, but its containing record moves.  Use
 * independently relocated constant addresses as the stride oracle. */
struct row {
    unsigned long tag;
    byte b;
    half h;
    unsigned long tail;
};
static struct row rows[4];
static byte *const rb[4]={&rows[0].b,&rows[1].b,&rows[2].b,&rows[3].b};
static half *const rh[4]={&rows[0].h,&rows[1].h,&rows[2].h,&rows[3].h};
static byte *NOINLINE row_byte_at(struct row *r, unsigned i)
{
    return &r[i].b;
}
static half *NOINLINE row_half_at(struct row *r, unsigned i)
{
    return &r[i].h;
}
static int NOINLINE check_stride(void)
{
    unsigned i;
    for (i=0;i<4;++i) {
        *rb[i]=0400+i;
        *rh[i]=0400000+i;
    }
    for (i=0;i<4;++i) {
        vi=i;
        CHECK(21,&rows[vi].b==rb[i]);
        CHECK(22,&rows[vi].h==rh[i]);
        CHECK(23,row_byte_at(rows,vi)==rb[i]);
        CHECK(24,*row_byte_at(rows,vi)==0400+i);
        CHECK(25,row_half_at(rows,vi)==rh[i]);
        CHECK(26,*row_half_at(rows,vi)==0400000+i);
    }
    calls=0;
    CHECK(27,&rows[index_once(2)].b==rb[2] && calls==1);
    return 0;
}
int main(void)
{
    if (check_wide() || check_narrow() || check_stride()) return 1;
    fail_id=0;
    return 0;
}
