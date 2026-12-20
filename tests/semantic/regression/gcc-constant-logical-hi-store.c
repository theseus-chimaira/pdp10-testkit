/* A constant store through an unknown pointer must select either the
 * native byte or all sixteen logical bits, including a word crossing.
 * Volatile neighbours expose changes outside the selected field. */
#define NI __attribute__((noinline))
typedef unsigned int u16 __attribute__((size(16)));
struct packed16 {
    unsigned before:3;
    u16 a[4];
    unsigned after:5;
} __attribute__((packed));
static volatile struct packed16 packed;
static volatile u16 native[4];
static volatile u16 *volatile saved;
volatile unsigned fail_id, __test_exit;
static void NI put_zero(volatile u16 *p) { *p=0; }
static void NI put_ones(volatile u16 *p) { *p=0177777; }
static void NI put_alternating(volatile u16 *p) { *p=0125252; }
static void NI put_runs(volatile u16 *p) { *p=0170074; }
static void NI put_reloaded(void) { *saved=0177777; }
int main(void)
{
    unsigned i,j;
    for(i=0;i<4;++i) {
        packed.before=5;
        packed.after=027;
        for(j=0;j<4;++j) {
            packed.a[j]=010+j;
            native[j]=020+j;
        }
        fail_id=1;
        put_zero(&packed.a[i]); put_zero(&native[i]);
        if(packed.a[i]!=0 || native[i]!=0) return 1;
        fail_id=2;
        put_ones(&packed.a[i]); put_ones(&native[i]);
        if(packed.a[i]!=0177777 || native[i]!=0177777) return 1;
        fail_id=3;
        put_alternating(&packed.a[i]); put_alternating(&native[i]);
        if(packed.a[i]!=0125252 || native[i]!=0125252) return 1;
        fail_id=4;
        put_runs(&packed.a[i]); put_runs(&native[i]);
        if(packed.a[i]!=0170074 || native[i]!=0170074) return 1;
        fail_id=5;
        saved=&packed.a[i]; put_reloaded();
        saved=&native[i]; put_reloaded();
        if(packed.a[i]!=0177777 || native[i]!=0177777) return 1;
        fail_id=6;
        if(packed.before!=5 || packed.after!=027) return 1;
        for(j=0;j<4;++j)
            if(j!=i && (packed.a[j]!=010+j || native[j]!=020+j)) return 1;
    }
    fail_id=0;
    return 0;
}
