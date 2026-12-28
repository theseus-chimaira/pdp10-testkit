/* Local byte-pointer advances must preserve both address and descriptor
 * when the index or pointer accumulator can be reused destructively.
 * Exercise the constant residual loop and the signed dynamic quotient.
 */
#include "insns.h"

static uchar6 six[24] = { 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 };
static uchar9 nine[24] = { 11, 12, 13, 14, 15, 16, 17, 18,
                          19, 20, 21, 22, 23, 24, 25, 26 };
static volatile int base = 2;
static volatile int delta = 5;
volatile unsigned int semantic_fail_id;

static int read_five(uchar6 *p) __attribute__((noinline));
static int read_five(uchar6 *p)
{
    return (int)p[5];
}

static int read_sum(uchar6 *p) __attribute__((noinline));
static int read_sum(uchar6 *p)
{
    return (int)p[0] + (int)p[1] + (int)p[3] + (int)p[4];
}

static uchar9 *advance(uchar9 *p, int i) __attribute__((noinline));
static uchar9 *advance(uchar9 *p, int i)
{
    return p + i;
}

static int read_index(uchar9 *p, int i) __attribute__((noinline));
static int read_index(uchar9 *p, int i)
{
    return (int)p[i];
}

static void write_index(uchar9 *p, int i, int value)
    __attribute__((noinline));
static void write_index(uchar9 *p, int i, int value)
{
    p[i] = (uchar9)value;
}

int main(void)
{
    uchar6 *p6 = six + base;
    uchar9 *p9 = nine + 7;
    int i = delta;

    semantic_fail_id = 1;
    if (read_five(p6) != 8 || read_sum(p6) != 20)
        return 1;
    semantic_fail_id = 2;
    if (advance(p9, i) != &nine[12] || read_index(p9, i) != 23)
        return 2;
    semantic_fail_id = 3;
    if (advance(p9, -i) != &nine[2] || read_index(p9, -i) != 13)
        return 3;
    semantic_fail_id = 4;
    write_index(p9, i, 101);
    write_index(p9, -i, 102);
    if (nine[12] != 101 || nine[2] != 102 || nine[11] != 22
        || nine[13] != 24 || nine[1] != 12 || nine[3] != 14)
        return 4;
    semantic_fail_id = 5;
    delta = 0;
    if (advance(p9, delta) != p9 || read_index(p9, delta) != 18)
        return 5;
    semantic_fail_id = 0;
    return 0;
}
