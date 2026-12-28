/* Local byte-pointer subtraction must retain the descriptor and address
 * when the negated offset and the pointer update reuse accumulators.
 */
#include "insns.h"

static uchar9 nine[24] = { 10, 11, 12, 13, 14, 15, 16, 17,
                          18, 19, 20, 21, 22, 23, 24, 25,
                          26, 27, 28, 29, 30, 31, 32, 33 };
static uchar6 six[18] = { 1, 2, 3, 4, 5, 6, 7, 8, 9,
                         10, 11, 12, 13, 14, 15, 16, 17, 18 };
static uchar9 * volatile cursor = nine + 11;
static volatile int delta = 5;
volatile unsigned int semantic_fail_id;

static uchar9 *subtract(uchar9 *p, int n) __attribute__((noinline));
static uchar9 *subtract(uchar9 *p, int n)
{
    return p - n;
}

static uchar9 *subassign(uchar9 *p, int n) __attribute__((noinline));
static uchar9 *subassign(uchar9 *p, int n)
{
    p -= n;
    return p;
}

static uchar9 *sub_cursor(int n) __attribute__((noinline));
static uchar9 *sub_cursor(int n)
{
    uchar9 *p = cursor;
    p -= n;
    cursor = p;
    return p;
}

static int displacement(uchar9 *p, int n) __attribute__((noinline));
static int displacement(uchar9 *p, int n)
{
    uchar9 *q = p - n;
    return (int)(p - q);
}

static void store_before(uchar9 *p, int n, int value)
    __attribute__((noinline));
static void store_before(uchar9 *p, int n, int value)
{
    *(p - n) = (uchar9)value;
}

static uchar6 *subassign_six(uchar6 *p, int n) __attribute__((noinline));
static uchar6 *subassign_six(uchar6 *p, int n)
{
    p -= n;
    return p;
}

int main(void)
{
    uchar9 *p = nine + 11;
    uchar6 *q = six + 10;
    int n = delta;

    semantic_fail_id = 1;
    if (subtract(p, n) != nine + 6 || subassign(p, n) != nine + 6
        || displacement(p, n) != 5)
        return 1;
    semantic_fail_id = 2;
    if (subtract(p, -n) != nine + 16 || subassign(p, -n) != nine + 16
        || displacement(p, -n) != -5)
        return 2;
    semantic_fail_id = 3;
    if (sub_cursor(n) != nine + 6 || cursor != nine + 6
        || sub_cursor(-n) != p || cursor != p)
        return 3;
    semantic_fail_id = 4;
    store_before(p, n, 101);
    store_before(p, -n, 102);
    if (nine[6] != 101 || nine[16] != 102 || nine[5] != 15
        || nine[7] != 17 || nine[15] != 25 || nine[17] != 27)
        return 4;
    semantic_fail_id = 5;
    if (subassign_six(q, n) != six + 5 || subassign_six(q, -n) != six + 15)
        return 5;
    semantic_fail_id = 6;
    delta = 4;
    n = delta;
    if (subassign(p, n) != nine + 7 || subassign(p, -n) != nine + 15)
        return 6;
    semantic_fail_id = 7;
    delta = 0;
    n = delta;
    if (subtract(p, n) != p || subassign(p, n) != p
        || sub_cursor(n) != p || displacement(p, n) != 0
        || subassign_six(q, n) != q)
        return 7;
    semantic_fail_id = 0;
    return 0;
}
