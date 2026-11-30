/* Exercise the actual streaming formatter and native console device.
 * The special host test also checks the literal emitted byte sequence.
 * No fake putchar, printf or success-only console implementation. */
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>

extern int printf(const char *, ...);
extern int vprintf(const char *, va_list);
extern int putchar(int);
extern int puts(const char *);
volatile unsigned fail_id;
static int (*volatile emit_char)(int) = putchar;
static int (*volatile emit_format)(const char *, ...) = printf;
#define CHECK(n,c) do { fail_id=(n); if (!(c)) return 1; } while (0)

static int __attribute__((noinline)) forward(const char *fmt, ...)
{
    va_list ap;
    int n;
    va_start(ap,fmt);
    n=vprintf(fmt,ap);
    va_end(ap);
    return n;
}

int main(void)
{
    char buf[32];
    int n;
    CHECK(1,puts("BEGIN-V61E")>=0);
    n=emit_format("%d:%s:%04x:%c\n",-27,"ok",10U,'Q');
    CHECK(2,n==14);
    n=forward("%u:%.2f:%d\n",512U,1.25,36);
    CHECK(3,n==12);
    CHECK(4,emit_char('Z')=='Z');
    CHECK(5,emit_char('\n')=='\n');
    CHECK(6,snprintf(buf,sizeof buf,"%d:%s",42,"mix")==6);
    CHECK(7,strcmp(buf,"42:mix")==0);
    CHECK(8,emit_char(0400)==-1);
    CHECK(9,emit_format("%cBAD",0400)==-1);
    CHECK(10,puts("END-V61E")>=0);
    fail_id=0;
    return 0;
}
