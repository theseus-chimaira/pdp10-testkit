/* Exercise real output, nine-bit literals and argument evaluation.
   Extra arguments are intentional: their side effects must survive.
*/
#include <stdio.h>
extern int printf(const char *, ...);

volatile int fail_id;
static volatile int effects;
#define CHECK(n, c) do { fail_id = (n); if (!(c)) return 1; } while (0)

int main(void)
{
    FILE *streams[] = {stdout, 0}, **p;
    const char *const strings[] = {"word", 0}, *const *s;
    const char *const literal = "AB";
    printf("BEGIN-FOLD-V1\n");
    p = streams;
    fputs("", *p++);
    CHECK(1, p == streams + 1 && !*p);
    p = streams;
    fputs(literal + 1, *p++);
    CHECK(2, p == streams + 1 && !*p);
    fputs("XY", stdout);
    s = strings;
    printf("%s\n", *s++);
    CHECK(3, s == strings + 1 && !*s);
    p = streams;
    s = strings;
    fprintf(*p++, "%s", *s++);
    CHECK(4, p == streams + 1 && !*p && s == strings + 1 && !*s);
    p = streams;
    fprintf(*p++, "%c", '!');
    CHECK(5, p == streams + 1 && !*p);
    printf("%c", '\n');
    printf("extra:%s\n", "ok", ++effects);
    printf("%s\n", "arg", ++effects);
    fprintf(stdout, "ignored\n", ++effects);
    CHECK(6, effects == 3);
    CHECK(7, printf("count:%c\n", 'Z') == 8);
    /* 0400 is not a NUL; 0445 is not a percent sign.  The real CTY
       adapter must reject both, including after a folded call. */
    fputs("\400", stdout);
    CHECK(8, ferror(stdout));
    clearerr(stdout);
    fprintf(stdout, "\445");
    CHECK(9, ferror(stdout));
    clearerr(stdout);
    printf("high\400\n");
    printf("\400");
    printf("A\0B\n");
    CHECK(10, !ferror(stdout));
    __builtin_printf("%s\n", "END-FOLD-V1");
    fail_id = 0;
    return 0;
}
