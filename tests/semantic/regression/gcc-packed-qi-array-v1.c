/* Packed native byte arrays keep the incoming record's P/S selector.
 * Check nonzero record positions, both signs, volatile accesses and
 * assignment values independently of the original QImode fixture. */
typedef int qi __attribute__((mode(QI)));
typedef unsigned int uqi __attribute__((mode(QI)));
struct record {
    unsigned char tag;
    qi q[5];
    uqi u[5];
} __attribute__((packed));

static struct record records[3];
volatile int index_value, fail_id;

static __attribute__((noinline)) void fill(struct record *p, int seed)
{
    p->q[0] = seed;
    p->q[1] = -0400;
    p->q[2] = 0377;
    p->q[3] = -1;
    p->q[4] = -seed;
    p->u[0] = 0400 + seed;
    p->u[1] = 0777;
    p->u[2] = 0;
    p->u[3] = 0377;
    p->u[4] = seed;
}

static __attribute__((noinline)) int check(volatile struct record *p, int seed)
{
    return p->q[0] == seed && p->q[1] == -0400 && p->q[2] == 0377
        && p->q[3] == -1 && p->q[4] == -seed && p->u[0] == 0400 + seed
        && p->u[1] == 0777 && p->u[2] == 0 && p->u[3] == 0377
        && p->u[4] == seed;
}

static __attribute__((noinline)) int update(volatile struct record *p, int i)
{
    qi result = (p->q[i++] -= 2);
    return result * 16 + i;
}

static __attribute__((noinline)) void through_pointer(struct record *p)
{
    qi *q = &p->q[1];
    uqi *u = &p->u[1];
    q[2] = -17;
    u[2] = 0401;
}

#define CHECK(n, c) do { fail_id = (n); if (!(c)) return (n); } while (0)
int main(void)
{
    struct record local[2];
    unsigned char *raw;
    records[0].tag = 11; records[1].tag = 22; records[2].tag = 33;
    local[0].tag = 44; local[1].tag = 55;
    fill(&records[0], 5); fill(&records[1], 6); fill(&records[2], 7);
    fill(&local[0], 8); fill(&local[1], 9);
    CHECK(1, check(&records[0], 5) && check(&records[1], 6)
             && check(&records[2], 7));
    CHECK(2, check(&local[0], 8) && check(&local[1], 9));
    CHECK(3, records[0].tag == 11 && records[1].tag == 22
             && records[2].tag == 33 && local[0].tag == 44 && local[1].tag == 55);
    raw = (unsigned char *)&records[1];
    CHECK(4, raw[0] == 22 && raw[1] == 6 && raw[2] == 0400
             && raw[3] == 0377 && raw[4] == 0777 && raw[5] == 0772
             && raw[6] == 0406 && raw[7] == 0777 && raw[8] == 0
             && raw[9] == 0377 && raw[10] == 6);
    index_value = 3;
    CHECK(5, update(&records[1], index_value) == -44);
    CHECK(6, records[1].q[3] == -3 && records[1].q[2] == 0377
             && records[1].q[4] == -6);
    through_pointer(&records[1]);
    CHECK(7, records[1].q[3] == -17 && records[1].u[3] == 0401);
    CHECK(8, check(&records[0], 5) && check(&records[2], 7));
    CHECK(9, records[1].tag == 22);
    fail_id = 0;
    return 0;
}
