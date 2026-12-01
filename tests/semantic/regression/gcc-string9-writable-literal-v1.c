/* codegen-gcc-extra: -fwritable-strings */
/* The GNU writable-string extension forbids constant-value folds
   after a string may have been modified through an escaped pointer. */
#include <string.h>
extern void abort(void);
volatile unsigned fail_id;
#define NI __attribute__((noinline))
#define CHECK(e,n) do { if (!(e)) { fail_id = n; abort(); } } while (0)
static void NI mutate(char *p)
{
    volatile unsigned char *v = (volatile unsigned char *)p;
    v[0] = 0400;
    v[1] = 0777;
    v[2] = 0;
}
int main(void)
{
    char *const s = "abcdef";
    char out[8];
    volatile unsigned char *v = (volatile unsigned char *)out;
    mutate(s);
    CHECK(strlen(s) == 2, 1);
    CHECK(strchr(s, 0400) == s, 2);
    CHECK(strrchr(s, 0777) == s+1, 3);
    CHECK(strstr(s, "\400\777") == s, 4);
    CHECK(strpbrk(s, "\777") == s+1, 5);
    CHECK(strspn(s, "\400\777") == 2, 6);
    CHECK(strcspn(s, "\777") == 1, 7);
    CHECK(strcmp(s, "\400\777") == 0, 8);
    CHECK(strncmp(s, "\400\777", 6) == 0, 9);
    CHECK(strcpy(out, s) == out, 10);
    CHECK(v[0] == 0400 && v[1] == 0777 && v[2] == 0, 11);
    CHECK(memcpy(out, s, 3) == out, 12);
    CHECK(v[0] == 0400 && v[1] == 0777 && v[2] == 0, 13);
    fail_id = 0;
    return 0;
}
