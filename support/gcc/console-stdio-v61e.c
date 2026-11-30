/* Standalone test-runtime console entry points.  Not DAIMOS libc.
 * Compile only the requested public definitions; a fixture may supply its
 * own printf, puts or putchar.  The compiler-matched v3 formatter owns all
 * format parsing and private va_list handling.  No buffer or heap here.
 */
#include <stdarg.h>
#include <stddef.h>

extern int p10_test_console_emit_v61e(void *, int);
extern int __p10stdio_vformat_v2(const char *, va_list,
                               int (*)(void *, int), void *);

#ifdef P10_CONSOLE_PRINTF
int printf(const char *format, ...)
{
    va_list ap;
    int result;
    va_start(ap, format);
    result = __p10stdio_vformat_v2(format, ap, p10_test_console_emit_v61e,
                                  (void *)0);
    va_end(ap);
    return result;
}
#endif

#ifdef P10_CONSOLE_VPRINTF
int vprintf(const char *format, va_list ap)
{
    return __p10stdio_vformat_v2(format, ap, p10_test_console_emit_v61e,
                                (void *)0);
}
#endif

#ifdef P10_CONSOLE_PUTCHAR
int putchar(int character)
{
    int ch = (unsigned char)character;
    return p10_test_console_emit_v61e((void *)0, ch) ? -1 : ch;
}
#endif

#ifdef P10_CONSOLE_PUTS
int puts(const char *text)
{
    while (*text) {
        if (p10_test_console_emit_v61e((void *)0, (unsigned char)*text++))
            return -1;
    }
    return p10_test_console_emit_v61e((void *)0, '\n') ? -1 : 0;
}
#endif
