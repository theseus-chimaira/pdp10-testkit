/* KCC codegen assertion migrated from legacy shell. */
#include "pdp10-types.h"
typedef pdp10_int6_t s6;
typedef pdp10_uint6_t u6;
typedef pdp10_int7_t s7;
typedef pdp10_uint7_t u7;
typedef pdp10_int8_t s8;
typedef pdp10_uint8_t u8;
typedef pdp10_int9_t s9;
typedef pdp10_uint9_t u9;
typedef pdp10_int16_t s16;
typedef pdp10_uint16_t u16;
typedef pdp10_int18_t s18;
typedef pdp10_uint18_t u18;

struct mixed_bytes {
    s6 a;
    u6 b;
    s7 c;
    u7 d;
    s8 e;
    u8 f;
    s9 g;
    u9 h;
    s16 i;
    u16 j;
    s18 k;
    u18 l;
};

static struct mixed_bytes m = {
    -1, 077, -2, 0177, -3, 0377, -4, 0777,
    -0100, 0177777, -0200000, 0777777
};

int
probe(void)
{
    if ((int)m.a != -1) return 1;
    if ((unsigned int)m.b != 077) return 2;
    if ((int)m.c != -2) return 3;
    if ((unsigned int)m.d != 0177) return 4;
    if ((int)m.e != -3) return 5;
    if ((unsigned int)m.f != 0377) return 6;
    if ((int)m.g != -4) return 7;
    if ((unsigned int)m.h != 0777) return 8;
    if ((int)m.i != -0100) return 9;
    if ((unsigned int)m.j != 0177777) return 10;
    if ((int)m.k != -0200000) return 11;
    if ((unsigned int)m.l != 0777777) return 12;
    return 0;
}
