/* Native byte-pointer subtraction can cancel a common record address.
   The member's offset is known even if the stack address is not.
   Do not cancel expressions that evaluate an object's address twice. */
#include <stddef.h>
#define NI __attribute__((noinline))
struct record {
    char a;
    char b __attribute__((aligned(2)));
    char c;
    char d __attribute__((aligned(4)));
};
union variant { char c; unsigned word; };
static struct record object;
static volatile unsigned calls;
volatile unsigned fail_id;

int NI component_offset(void)
{
    struct record r;
    return (char *)&r.d - (char *)&r;
}

static int NI reverse_offset(void)
{
    struct record r;
    return (char *)&r - (char *)&r.b;
}

static int NI union_offset(void)
{
    union variant u;
    return (char *)&u.c - (char *)&u;
}

static struct record *NI address(void)
{
    ++calls;
    return &object;
}

int main(void)
{
    fail_id = 1;
    if (component_offset() != (int)offsetof(struct record, d)) return 1;
    fail_id = 2;
    if (reverse_offset() != -(int)offsetof(struct record, b)) return 1;
    fail_id = 3;
    if (union_offset() != 0) return 1;
    fail_id = 4;
    if ((char *)&address()->b - (char *)address() !=
        (int)offsetof(struct record, b)) return 1;
    fail_id = 5;
    if (calls != 2) return 1;
    fail_id = 0;
    return 0;
}
