/* G5 control-flow acceptance. Every group runs, even on failure.
 * Keep volatile inputs and separate functions so the optimizer must
 * generate the actual branches, promotions, switches and pointer loops.
 * fail_id bit i denotes failure of G5 requirement i+1.
 */
#define NI __attribute__((noinline))
volatile unsigned int fail_id;
static volatile signed char cv[] = {-128, -1, 0, 1, 127};
static volatile signed short hv[] = {-16384, -1, 0, 1, 16383};
static volatile int iv[] = {-200000, -2, 0, 1, 2, 3, 4, 200000, 99};
static volatile unsigned char uc[] = {0, 1, 255, 256, 511};
static volatile unsigned short uh[] = {0, 1, 16383, 16384, 32767};
static volatile int marks;

static int NI char_cmp(signed char a, signed char b)
{
    if (a < b) return 1;
    else if (a == b) return 2;
    else return 3;
}
static int NI uchar_cmp(unsigned char a, unsigned char b)
{
    if (a < b) return 1;
    else if (a == b) return 2;
    else return 3;
}
static int NI short_cmp(signed short a, signed short b)
{
    if (a < b) return 1;
    else if (a == b) return 2;
    else return 3;
}
static int NI ushort_cmp(unsigned short a, unsigned short b)
{
    if (a < b) return 1;
    else if (a == b) return 2;
    else return 3;
}
static int NI choose_int(int a)
{
    switch (a) {
    case -200000: return 10;
    case -2: return 11;
    case 0: return 12;
    case 1: return 13;
    case 2: return 14;
    case 3: return 15;
    case 4: return 16;
    case 200000: return 17;
    default: return 18;
    }
}
static int NI choose_char(signed char a)
{
    switch (a) {
    case -128: return 10;
    case -1: return 11;
    case 0: return 12;
    case 1: return 13;
    default: return 14;
    }
}
static int NI choose_short(signed short a)
{
    switch (a) {
    case -16384: return 10;
    case -1: return 11;
    case 0: return 12;
    case 1: return 13;
    default: return 14;
    }
}
static int NI nested(signed char a, signed short b)
{
    switch (a) {
    case -128:
        switch (b) {
        case -16384: return 10;
        case -1: return 11;
        default: return 12;
        }
    case -1:
        switch (b) {
        case 0: return 20;
        case 1: return 21;
        default: return 22;
        }
    default: return 30;
    }
}

struct __attribute__((packed)) row_v581 {
    unsigned int op : 3;
    signed int count : 7;
    unsigned char guard;
};
static volatile struct row_v581 rows[4] = {
    {1, 10, 81}, {2, -4, 82}, {3, 7, 83}, {7, 12, 84}
};
static int NI packed_switch(void)
{
    int i = 0, sum = 0;
    while (i < 4) {
        switch (rows[i++].op) {
        case 1:
            rows[i-1].count += 2;
            /* fall through */
        case 2:
            sum += rows[i-1].count;
            break;
        case 3:
            rows[i-1].op = 5;
            rows[i-1].count--;
            sum += rows[i-1].count;
            continue;
        default:
            sum -= rows[i-1].count;
            break;
        }
        marks++;
    }
    return sum == 2 && i == 4 && marks == 3 &&
        rows[0].count == 12 && rows[1].count == -4 &&
        rows[2].op == 5 && rows[2].count == 6 &&
        rows[3].count == 12 && rows[0].op == 1 &&
        rows[1].op == 2 && rows[3].op == 7 &&
        rows[0].guard == 81 && rows[1].guard == 82 &&
        rows[2].guard == 83 && rows[3].guard == 84;
}
static int NI char_walk(volatile signed char *p, volatile signed char *end)
{
    int sum = 0;
    volatile signed char *first = p;
    while (p != end) sum += *p++;
    while (p != first) sum += 2 * *--p;
    return sum;
}
static int NI short_walk(volatile signed short *p, volatile signed short *end)
{
    int sum = 0;
    volatile signed short *first = p;
    while (p != end) sum += *p++;
    while (p != first) sum += 2 * *--p;
    return sum;
}
int main(void)
{
    int i, j, want, ok;
    fail_id = 0;
    ok = 1;
    for (i=0;i<5;i++) for (j=0;j<5;j++) {
        want = i<j ? 1 : i==j ? 2 : 3;
        if (char_cmp(cv[i],cv[j]) != want) ok = 0;
        if (uchar_cmp(uc[i],uc[j]) != want) ok = 0;
    }
    if (!ok) fail_id |= 1;
    ok = 1;
    for (i=0;i<5;i++) for (j=0;j<5;j++) {
        want = i<j ? 1 : i==j ? 2 : 3;
        if (short_cmp(hv[i],hv[j]) != want) ok = 0;
        if (ushort_cmp(uh[i],uh[j]) != want) ok = 0;
    }
    if (!ok) fail_id |= 2;
    for (i=0;i<9;i++)
        if (choose_int(iv[i]) != i+10) fail_id |= 4;
    for (i=0;i<5;i++)
        if (choose_char(cv[i]) != i+10) fail_id |= 8;
    for (i=0;i<5;i++)
        if (choose_short(hv[i]) != i+10) fail_id |= 16;
    for (i=0;i<5;i++) for (j=0;j<5;j++) {
        want = i==0 ? (j==0 ? 10 : j==1 ? 11 : 12) :
               i==1 ? (j==2 ? 20 : j==3 ? 21 : 22) : 30;
        if (nested(cv[i],hv[j]) != want) fail_id |= 32;
    }
    marks = 0;
    if (!packed_switch()) fail_id |= 64;
    if (char_walk(cv,cv+5) != -3 ||
        char_walk(cv+1,cv+4) != 0 ||
        char_walk(cv+5,cv+5) != 0) fail_id |= 128;
    if (short_walk(hv,hv+5) != -3 ||
        short_walk(hv+1,hv+4) != 0 ||
        short_walk(hv+5,hv+5) != 0) fail_id |= 256;
    return fail_id != 0;
}
