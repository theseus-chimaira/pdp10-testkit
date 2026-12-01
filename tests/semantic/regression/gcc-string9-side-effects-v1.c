/* Operations on unknown pointers with known literal operands must
   preserve pointer/count side effects and use native target chars. */
#include <string.h>
extern void abort(void);
#define NI __attribute__((noinline))
volatile unsigned fail_id;
static volatile unsigned calls_v1;
static char text_v1[16];
static char other_v1[16];
static volatile char *result_v1;
#define CHECK(e,n) do { if (!(e)) { fail_id = n; abort(); } } while (0)

static char *NI pointer_v1(char *p)
{
    ++calls_v1;
    return p;
}

static size_t NI count_v1(size_t n)
{
    ++calls_v1;
    return n;
}

static void NI exercise(char *p, char *q)
{
    char *r;
    calls_v1 = 0;
    CHECK(strstr(pointer_v1(p), "") == p, 1);
    CHECK(calls_v1 == 1, 2);
    CHECK(strstr(pointer_v1(p), "\400") == p+1, 3);
    CHECK(calls_v1 == 2, 4);
    CHECK(strpbrk(pointer_v1(p), "") == 0, 5);
    CHECK(calls_v1 == 3, 6);
    CHECK(strpbrk(pointer_v1(p), "\777") == p+2, 7);
    CHECK(calls_v1 == 4, 8);
    CHECK(strspn(pointer_v1(p), "") == 0, 9);
    CHECK(strspn("", pointer_v1(q)) == 0, 10);
    CHECK(strcspn("", pointer_v1(q)) == 0, 11);
    CHECK(strcspn(pointer_v1(p), "") == 3, 12);
    CHECK(calls_v1 == 8, 13);
    CHECK(strrchr(pointer_v1(p), 0) == p+3, 14);
    CHECK(strcmp(pointer_v1(p+1), "") > 0, 15);
    CHECK(strcmp("", pointer_v1(p+1)) < 0, 16);
    CHECK(strncmp(pointer_v1(p+2), "", 7) > 0, 17);
    CHECK(strncmp(pointer_v1(p), pointer_v1(q), 0) == 0, 18);
    CHECK(calls_v1 == 14, 19);
    r = p;
    CHECK(strcat(++r, "") == p+1 && r == p+1, 20);
    CHECK(strncat(pointer_v1(p), "\400", count_v1(0)) == p, 21);
    CHECK(strncat(pointer_v1(p), "", count_v1(9)) == p, 22);
    CHECK(calls_v1 == 18, 23);
    CHECK(strncat(pointer_v1(p), "\400\777", 2) == p, 24);
    CHECK(calls_v1 == 19, 25);
    CHECK((unsigned char)p[3] == 0400 &&
          (unsigned char)p[4] == 0777 && p[5] == 0, 26);
    result_v1 = p;
}
int main(void)
{
    volatile unsigned char *p = (volatile unsigned char *)text_v1;
    volatile unsigned char *q = (volatile unsigned char *)other_v1;
    p[0] = 0377; p[1] = 0400; p[2] = 0777; p[3] = 0;
    q[0] = 0777; q[1] = 0;
    exercise(text_v1, other_v1);
    CHECK(result_v1 == text_v1, 27);
    fail_id = 0;
    return 0;
}
