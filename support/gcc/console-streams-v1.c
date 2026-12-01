/* Standalone output stream adapter.  No heap, buffering or fake output.
 * The existing hardware sink reports failures and waits for completion.
 * Only the requested entry points are built, preserving test definitions. */
#include <stdarg.h>
#include "console-streams-v1.h"

struct p10_test_stream_v1 {
    int error;
};

FILE p10_test_stdout_v1;
FILE p10_test_stderr_v1;

extern int p10_test_console_emit_v61e(void *, int);
extern int __p10stdio_vformat_v2(const char *, va_list,
                               int (*)(void *, int), void *);

#if defined(P10_STREAM_FPUTC) || defined(P10_STREAM_FPUTS) || \
    defined(P10_STREAM_FWRITE) || defined(P10_STREAM_FPRINTF)
static int stream_emit(void *context, int character)
{
    FILE *stream = (FILE *)context;

    if (p10_test_console_emit_v61e((void *)0, character)) {
        stream->error = 1;
        return -1;
    }
    return 0;
}
#endif

#ifdef P10_STREAM_FPUTC
int fputc(int character, FILE *stream)
{
    int ch = (unsigned char)character;

    return stream_emit(stream, ch) ? -1 : ch;
}
#endif

#ifdef P10_STREAM_FPUTS
int fputs(const char *text, FILE *stream)
{
    while (*text) {
        if (stream_emit(stream, (unsigned char)*text++))
            return -1;
    }
    return 0;
}
#endif

#ifdef P10_STREAM_FWRITE
size_t fwrite(const void *data, size_t size, size_t count, FILE *stream)
{
    const unsigned char *p = (const unsigned char *)data;
    size_t i, j;

    if (!size || !count)
        return 0;
    /* Count completed objects, without overflowing size * count. */
    for (i = 0; i < count; ++i)
        for (j = 0; j < size; ++j)
            if (stream_emit(stream, *p++))
                return i;
    return count;
}
#endif

#ifdef P10_STREAM_FPRINTF
int fprintf(FILE *stream, const char *format, ...)
{
    va_list ap;
    int result;

    va_start(ap, format);
    result = __p10stdio_vformat_v2(format, ap, stream_emit, stream);
    va_end(ap);
    return result;
}
#endif

#ifdef P10_STREAM_FERROR
int ferror(FILE *stream)
{
    return stream->error;
}
#endif

#ifdef P10_STREAM_CLEARERR
void clearerr(FILE *stream)
{
    stream->error = 0;
}
#endif
