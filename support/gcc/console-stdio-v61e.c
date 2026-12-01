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

/* Standalone KCC stream handles. Both streams address the same physical
 * console; no hosted files, buffering or fabricated successful writes.
 * Only explicitly selected public symbols are emitted. */
#if defined(P10_CONSOLE_STDOUT) || defined(P10_CONSOLE_STDERR) || \
    defined(P10_CONSOLE_FPRINTF) || defined(P10_CONSOLE_FPUTS) || \
    defined(P10_CONSOLE_FPUTC) || defined(P10_CONSOLE_FWRITE)
static int p10_stdout_handle_v65s;
static int p10_stderr_handle_v65s;

#ifdef P10_CONSOLE_STDOUT
int *stdout = &p10_stdout_handle_v65s;
#endif
#ifdef P10_CONSOLE_STDERR
int *stderr = &p10_stderr_handle_v65s;
#endif

#if defined(P10_CONSOLE_FPRINTF) || defined(P10_CONSOLE_FPUTS) || \
    defined(P10_CONSOLE_FPUTC) || defined(P10_CONSOLE_FWRITE)
static int p10_console_valid_v65s(int *stream)
{
    return stream == &p10_stdout_handle_v65s ||
           stream == &p10_stderr_handle_v65s;
}
#endif

#ifdef P10_CONSOLE_FPRINTF
int fprintf(int *stream, const char *format, ...)
{
    va_list ap;
    int result;

    if (!p10_console_valid_v65s(stream))
        return -1;
    va_start(ap, format);
    result = __p10stdio_vformat_v2(format, ap, p10_test_console_emit_v61e,
                                  (void *)0);
    va_end(ap);
    return result;
}
#endif

#ifdef P10_CONSOLE_FPUTC
int fputc(int character, int *stream)
{
    int ch = (unsigned char)character;

    if (!p10_console_valid_v65s(stream))
        return -1;
    return p10_test_console_emit_v61e((void *)0, ch) ? -1 : ch;
}
#endif

#ifdef P10_CONSOLE_FPUTS
int fputs(const char *text, int *stream)
{
    if (!p10_console_valid_v65s(stream))
        return -1;
    while (*text) {
        if (p10_test_console_emit_v61e((void *)0, (unsigned char)*text++))
            return -1;
    }
    return 0;
}
#endif

#ifdef P10_CONSOLE_FWRITE
size_t fwrite(const void *data, size_t size, size_t count, int *stream)
{
    const unsigned char *p = data;
    size_t i, j;

    if (!size || !p10_console_valid_v65s(stream))
        return 0;
    for (i = 0; i < count; ++i)
        for (j = 0; j < size; ++j)
            if (p10_test_console_emit_v61e((void *)0, *p++))
                return i;
    return count;
}
#endif
#endif
