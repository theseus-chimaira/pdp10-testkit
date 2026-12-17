/* Exercise a word-aligned field relative to an unaligned record pointer. */
#define NI __attribute__((noinline))
struct rec { double d; unsigned char tail; } __attribute__((packed));
static struct rec a[4];
static struct rec *volatile p = a + 1;
static struct rec *volatile q = &a[3];
static volatile double value = -1.5;
volatile unsigned fail_id;
static double NI put(struct rec *r, double d) { return r->d = d; }
static double NI get(struct rec *r) { return r->d; }
static struct rec NI copy(struct rec *r) { return *r; }
static struct rec NI copy_index(unsigned i) { return a[i]; }
static struct rec NI copy_value(struct rec r) { return r; }
struct envelope { unsigned char lead; struct rec inner; unsigned char end; }
    __attribute__((packed));
static struct envelope box[4];
static struct rec NI copy_field(struct envelope *r) { return r->inner; }
static volatile unsigned cursor;
static struct rec NI copy_next(void) { return a[cursor++]; }
static void NI assign(struct rec *d, struct rec *s) { *d = *s; }
int main(void)
{
    unsigned i;
    unsigned long base, addr, raw;
    struct rec *r;
    fail_id = 1;
    if (sizeof(struct rec) != 9) return 1;
    base = (unsigned long)&a[0];
    addr = base & 07777777777UL;
    for (i = 0; i < 4; ++i) {
        a[i].tail = 0123+i;
        a[i].d = 1.25;
    }
    fail_id = 2;
    if (p != &a[1] || q != p+2 || q-p != 2 || p-q != -2) return 2;
    for (i = 0; i < 4; ++i) {
        r = p + (int)i - 1;
        raw = ((070UL + (9*i)%4) << 30) | (addr + (9*i)/4);
        fail_id = 010+i;
        if ((unsigned long)r != raw || (struct rec *)(void *)r != r) return 3;
        fail_id = 020+i;
        if (put(r,value) != value || get(r) != value || r->tail != 0123+i) return 4;
    }
    for (i = 0; i < 4; ++i) if (a[i].d != value || a[i].tail != 0123+i) return 5;
    fail_id = 030;
    a[1].d = 1.25;
    assign(&a[2], &a[1]);
    if (a[2].d != 1.25 || a[2].tail != 0124 || a[1].tail != 0124
        || a[0].tail != 0123 || a[3].tail != 0126) return 6;
    fail_id = 031;
    a[3] = copy(&a[1]);
    if (a[3].d != 1.25 || a[3].tail != 0124 || a[2].tail != 0124
        || a[0].tail != 0123) return 7;
    for (i = 0; i < 4; ++i) {
        struct rec t;
        fail_id = 040+i;
        t = copy(&a[i]);
        if (t.d != a[i].d || t.tail != a[i].tail) return 8;
        fail_id = 050+i;
        t = copy_index(i);
        if (t.d != a[i].d || t.tail != a[i].tail) return 9;
        fail_id = 060+i;
        t = copy_value(a[i]);
        if (t.d != a[i].d || t.tail != a[i].tail) return 10;
        fail_id = 070+i;
        box[i].lead = 0310+i; box[i].end = 0410+i;
        box[i].inner.d = value; box[i].inner.tail = 0200+i;
        t = copy_field(&box[i]);
        if (t.d != value || t.tail != 0200+i || box[i].lead != 0310+i
            || box[i].end != 0410+i) return 11;
        fail_id = 0100+i;
        cursor = i; t = copy_next();
        if (cursor != i+1 || t.d != a[i].d || t.tail != a[i].tail) return 12;
    }
    fail_id = 0;
    return 0;
}
