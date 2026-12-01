/* Compare target characters, including values that do not fit in
   host char.  The optimizable calls must not reach the fallback
   definitions, as in the upstream string-opt tests. */
#include <string.h>
extern void abort(void);
extern char *index(const char *, int);
extern char *rindex(const char *, int);
volatile unsigned fail_id;
#define CHECK(e,n) do { if (!(e)) { fail_id = n; abort(); } } while (0)
int main(void)
{
    const char *const s = "\377\400a\777\400\0b\400";
    const char *const p = "\400\777\400\377";
    CHECK(strchr(s, 0400) == s+1, 1);
    CHECK(strchr(s, 0777) == s+3, 2);
    CHECK(strchr(s, 01777) == s+3, 3);
    CHECK(strchr(s, -1) == s+3, 4);
    CHECK(strchr(s, 0) == s+5, 5);
    CHECK(strchr(s, 'b') == 0, 6);
    CHECK(strchr(s+6, 0400) == s+7, 7);
    CHECK(__builtin_strchr(s+5, 0400) == 0, 8);
    CHECK(strrchr(s, 0400) == s+4, 9);
    CHECK(strrchr(s, 0) == s+5, 10);
    CHECK(strrchr(s+6, 0) == s+8, 11);
    CHECK(__builtin_strrchr(s+1, 0777) == s+3, 12);
    CHECK(strstr(s, "\400a\777") == s+1, 13);
    CHECK(strstr(s, "\377\400") == s, 14);
    CHECK(strstr(s+2, "\777\400") == s+3, 15);
    CHECK(strstr(s, "\400b") == 0, 16);
    CHECK(strstr(s, "\400\0b") == s+1, 17);
    CHECK(strstr(s+5, "") == s+5, 18);
    CHECK(__builtin_strstr(p, "\400\377") == p+2, 19);
    CHECK(strpbrk(s, "\777a") == s+2, 20);
    CHECK(strpbrk(s, "\400") == s+1, 21);
    CHECK(strpbrk(s, "\0\400") == 0, 22);
    CHECK(__builtin_strpbrk(s+6, "\400\377") == s+7, 23);
    CHECK(strspn(s, "\377\400") == 2, 24);
    CHECK(strspn(p, "\777\400") == 3, 25);
    CHECK(strspn(s+5, "\400") == 0, 26);
    CHECK(__builtin_strspn(p, "\377\400\777") == 4, 27);
    CHECK(strcspn(s, "\777") == 3, 28);
    CHECK(strcspn(s, "") == 5, 29);
    CHECK(strcspn(s+6, "\377") == 2, 30);
    CHECK(__builtin_strcspn(p, "\377") == 3, 31);
    CHECK(strcmp("\400", "\377") > 0, 32);
    CHECK(strcmp("\777", "\400") > 0, 33);
    CHECK(strcmp(s+5, "") == 0, 34);
    CHECK(strcmp(s+6, "b\400") == 0, 35);
    CHECK(__builtin_strcmp("\377a", "\377\400") < 0, 36);
    CHECK(strncmp("\400a", "\400b", 1) == 0, 37);
    CHECK(strncmp("\400a", "\400b", 2) < 0, 38);
    CHECK(strncmp("a\0\777", "a\0\400", 100) == 0, 39);
    CHECK(__builtin_strncmp("\400", "\377", 100) > 0, 40);
    fail_id = 0;
    return 0;
}
#ifdef __OPTIMIZE__
char *strchr(const char *s, int c) { abort(); return 0; }
char *strrchr(const char *s, int c) { abort(); return 0; }
char *strstr(const char *s, const char *t) { abort(); return 0; }
char *strpbrk(const char *s, const char *t) { abort(); return 0; }
size_t strspn(const char *s, const char *t) { abort(); return 0; }
size_t strcspn(const char *s, const char *t) { abort(); return 0; }
int strcmp(const char *s, const char *t) { abort(); return 0; }
int strncmp(const char *s, const char *t, size_t n) { abort(); return 0; }
#endif
