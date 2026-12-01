/* Null-derived offsets must be C storage coordinates, not encoded
 * PDP-10 pointers.  The historical table remains an unchanged input. */
#include <stddef.h>
#include "../../codegen/upstream-gcc/compile/920928-4.c"
#define NOINLINE __attribute__((noinline))
#define CHECK(n,c) do { fail_id=(n); if (!(c)) return 1; } while (0)
#define OFFSET(T,M) ((unsigned char *)&((T *)0)->M-(unsigned char *)0)
#define REVERSE(T,M) ((unsigned char *)0-(unsigned char *)&((T *)0)->M)

struct row {
    unsigned char c;
    unsigned short h;
    unsigned long w;
    unsigned char a[3];
    unsigned long end;
};
struct outer {
    unsigned long prefix;
    struct row r;
    unsigned char matrix[2][3];
    unsigned long end;
};
struct aligned {
    unsigned char c;
    unsigned char a __attribute__((aligned(4)));
    unsigned long end;
};
union variant { unsigned long w; unsigned char a[4]; };
static struct outer obj;
static struct aligned aligned_obj;
static union variant union_obj;
/* Independently inspect the word containing c, padding and h. */
static volatile union {
    struct row r;
    unsigned long words[4];
} physical;
volatile unsigned fail_id, vi;
static volatile int offsets[] = {
    OFFSET(struct row,c), OFFSET(struct row,h), OFFSET(struct row,w),
    OFFSET(struct row,a[2]), OFFSET(struct row,end),
    OFFSET(struct outer,r.h), OFFSET(struct outer,r.a[2]),
    OFFSET(struct outer,matrix[1][2]), OFFSET(struct outer,end),
    REVERSE(struct outer,r.h), REVERSE(struct outer,matrix[1][2]),
    OFFSET(struct aligned,a), OFFSET(union variant,a[3]),
    offsetof(struct outer,r.h), offsetof(struct outer,matrix[1][2]),
    offsetof(struct outer,r.end), offsetof(struct row,h)
};
/* Ordinary native scalar records use declared field alignment.
 * The 18-bit halfword starts at C byte 2, not byte 1; the padding
 * after c is required by the native halfword layout. */
static const int expected[] = {0,2,4,10,12,6,14,25,28,-6,-25,4,3,6,25,16,2};
static unsigned short *volatile hp = &((struct row *)0)->h;
static unsigned long *volatile wp = &((struct row *)0)->end;
static unsigned char *volatile cp = &((struct outer *)0)->matrix[1][2];

/* Decode the architectural P/S and Y fields of an actual object address.
 * Do not use the compiler's pointer-difference implementation as oracle. */
static unsigned NOINLINE raw_h(unsigned short *p) { return (unsigned)p; }
static unsigned NOINLINE raw_c(unsigned char *p) { return (unsigned)p; }
static unsigned NOINLINE raw_w(unsigned long *p) { return (unsigned)p; }
static unsigned NOINLINE coord(unsigned raw, unsigned base, unsigned width)
{
    unsigned word=(raw&0777777U)-(base&0777777U);
    if (width==36) return 4*word;
    return 4*word+(36-((raw>>30)&077U)-width)/9;
}
int main(void)
{
    unsigned i, base;
    for (i=0;i<sizeof expected/sizeof expected[0];++i) {
        vi=i;
        CHECK(1,offsets[vi]==expected[i]);
    }
    CHECK(2,IDL_offset_vec[2]==0 && IDL_offset_vec[3]==1028 && IDL_offset_vec[4]==1032);
    CHECK(3,IDL_offset_vec[6]==0 && IDL_offset_vec[7]==4 && IDL_offset_vec[8]==6);
    CHECK(4,IDL_offset_vec[10]==8 && IDL_offset_vec[11]==9 && IDL_offset_vec[12]==10);
    CHECK(5,IDL_offset_vec[13]==16 && IDL_offset_vec[14]==20 && IDL_offset_vec[16]==0 && IDL_offset_vec[17]==4);
    base=raw_w(&obj.prefix);
    CHECK(6,coord(raw_h(&obj.r.h),base,18)==6);
    CHECK(7,coord(raw_w(&obj.r.w),base,36)==8);
    CHECK(8,coord(raw_c(&obj.r.a[2]),base,9)==14);
    CHECK(9,coord(raw_w(&obj.r.end),base,36)==16);
    CHECK(10,coord(raw_c(&obj.matrix[1][2]),base,9)==25);
    CHECK(11,coord(raw_w(&obj.end),base,36)==28);
    CHECK(12,coord(raw_c(&aligned_obj.a),raw_c(&aligned_obj.c),9)==4);
    CHECK(13,coord(raw_c(&union_obj.a[3]),raw_w(&union_obj.w),9)==3);
    CHECK(14,coord(raw_h(hp),0,18)==2 && ((raw_h(hp)>>24)&077U)==18);
    CHECK(15,coord(raw_w(wp),0,36)==12 && raw_w(wp)==3);
    CHECK(16,coord(raw_c(cp),0,9)==25 && ((raw_c(cp)>>24)&077U)==9);
    CHECK(17,hp==&((struct row *)0)->h && wp==&((struct row *)0)->end && cp==&((struct outer *)0)->matrix[1][2]);
    CHECK(18,OFFSET(struct outer,r.h)==6 && REVERSE(struct outer,r.h)==-6);
    physical.words[0] = 0777U << 18;
    physical.r.c = 0123U;
    physical.r.h = 04567U;
    CHECK(19,physical.words[0] == ((0123U << 27) | (0777U << 18) | 04567U));
    physical.words[0] = (0321U << 27) | (0555U << 18) | 07654U;
    CHECK(20,physical.r.c == 0321U && physical.r.h == 07654U);
    fail_id=0;
    return 0;
}
