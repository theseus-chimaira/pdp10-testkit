/* Native member arrays following unlike narrow fields.  The declared
 * field coordinate includes padding; a sum of payload widths does not.
 * Check direct, indirect, static and dynamic element addresses. */
#include "insns.h"

struct octets {
    int6 lead;
    uchar7 guard;
    char8 value[2];
    char9 tail;
};

struct halves {
    int6 lead;
    uchar7 guard;
    short18 value[2];
    int tail;
};

static struct octets global_octets;
static struct halves global_halves;
static char8 *volatile octet0 = &global_octets.value[0];
static char8 *volatile octet1 = &global_octets.value[1];
static short18 *volatile half0 = &global_halves.value[0];
static short18 *volatile half1 = &global_halves.value[1];
volatile int fail_id;

static __attribute__((noinline)) char8 *octet_at(struct octets *p, int i)
{
    return &p->value[i];
}

static __attribute__((noinline)) short18 *half_at(struct halves *p, int i)
{
    return &p->value[i];
}

static __attribute__((noinline)) int check_octets(struct octets *p)
{
    char8 *volatile q;

    p->lead = -31;
    p->guard = 127;
    p->value[0] = -127;
    p->value[1] = 126;
    p->tail = -17;
    q = &p->value[0];
    q = q + 1;
    *q = -12;
    if (p->value[0] != -127 || p->value[1] != -12)
        return 1;
    if (p->lead != -31 || p->guard != 127 || p->tail != -17)
        return 2;
    return 0;
}

static __attribute__((noinline)) int check_halves(struct halves *p)
{
    short18 *volatile q;

    p->lead = -31;
    p->guard = 127;
    p->value[0] = -012345;
    p->value[1] = 012345;
    p->tail = 012345670123;
    q = &p->value[0];
    q = q + 1;
    *q = -0345;
    if (p->value[0] != -012345 || p->value[1] != -0345)
        return 1;
    if (p->lead != -31 || p->guard != 127 || p->tail != 012345670123)
        return 2;
    return 0;
}

#define CHECK(n, c) do { fail_id = (n); if (!(c)) return (n); } while (0)

int main(void)
{
    struct octets local_octets;
    struct halves local_halves;
    volatile int i = 1;

    CHECK(1, check_octets(&local_octets) == 0);
    CHECK(2, check_octets(&global_octets) == 0);
    CHECK(3, check_halves(&local_halves) == 0);
    CHECK(4, check_halves(&global_halves) == 0);
    CHECK(5, *octet0 == -127 && *octet1 == -12);
    CHECK(6, *half0 == -012345 && *half1 == -0345);
    *octet_at(&global_octets, i) = 27;
    CHECK(7, global_octets.value[0] == -127 && global_octets.value[1] == 27);
    *half_at(&global_halves, i) = 03456;
    CHECK(8, global_halves.value[0] == -012345 && global_halves.value[1] == 03456);
    CHECK(9, global_octets.lead == -31 && global_octets.guard == 127 &&
             global_octets.tail == -17);
    CHECK(10, global_halves.lead == -31 && global_halves.guard == 127 &&
              global_halves.tail == 012345670123);
    fail_id = 0;
    return 0;
}
