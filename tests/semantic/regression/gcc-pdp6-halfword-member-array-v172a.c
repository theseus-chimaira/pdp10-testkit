/* A record array starts at the right half of its containing word.
 * Direct and pointer-derived accesses must agree. */
struct record { unsigned guard; unsigned short member; unsigned short a[8]; unsigned tail; };
static volatile struct record r;
volatile unsigned fail_id, index_value, observed, expected;
#define NI __attribute__((noinline))
static void NI direct_write(unsigned i, unsigned v) { r.a[i]=v; }
static unsigned NI direct_read(unsigned i) { return r.a[i]; }
static void NI indirect_write(volatile struct record *p, unsigned i, unsigned v) { p->a[i]=v; }
static unsigned NI indirect_read(volatile struct record *p, unsigned i) { return p->a[i]; }
int main(void)
{
    r.guard=0123456701234U; r.member=01234; r.tail=0765432107654U;
    r.a[0]=1; r.a[1]=2; r.a[2]=3; r.a[3]=4;
    index_value=0;
    fail_id=1; observed=direct_read(index_value); expected=1;
    if(observed!=expected) return 1;
    fail_id=2; observed=indirect_read(&r,index_value);
    if(observed!=expected) return 1;
    fail_id=3; direct_write(index_value,0777);
    observed=r.a[0]; expected=0777;
    if(observed!=expected) return 1;
    fail_id=4; indirect_write(&r,index_value,0401);
    observed=r.a[0]; expected=0401;
    if(observed!=expected) return 1;
    fail_id=5;
    if(r.guard!=0123456701234U || r.tail!=0765432107654U ||
       r.member!=01234 || r.a[1]!=2 || r.a[2]!=3 || r.a[3]!=4) return 1;
    fail_id=0; return 0;
}
