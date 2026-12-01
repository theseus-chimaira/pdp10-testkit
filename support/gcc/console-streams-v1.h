#ifndef P10_TEST_CONSOLE_STREAMS_V1_H
#define P10_TEST_CONSOLE_STREAMS_V1_H

/* Explicit standalone, unbuffered output streams; not a hosted libc.
 * Both logical streams use the real executive-mode console device. */
#include <stddef.h>

typedef struct p10_test_stream_v1 FILE;
extern FILE p10_test_stdout_v1;
extern FILE p10_test_stderr_v1;
#define stdout (&p10_test_stdout_v1)
#define stderr (&p10_test_stderr_v1)

int fputc(int character, FILE *stream);
int fputs(const char *text, FILE *stream);
size_t fwrite(const void *data, size_t size, size_t count, FILE *stream);
int fprintf(FILE *stream, const char *format, ...);
int ferror(FILE *stream);
void clearerr(FILE *stream);

#endif
