/* Exercise real standalone output and error propagation.  Indirect calls
 * keep the adapter contract independent of stdio builtin folding. */
#include <stdio.h>

volatile int fail_id;
static int (*volatile emit_char)(int, FILE *) = fputc;
static int (*volatile emit_text)(const char *, FILE *) = fputs;
static size_t (*volatile emit_items)(const void *, size_t, size_t, FILE *) = fwrite;
static int (*volatile emit_format)(FILE *, const char *, ...) = fprintf;

#define CHECK(n, c) do { fail_id = (n); if (!(c)) return 1; } while (0)

int main(void)
{
    static const char partial[] = { 'A', 'B', 'C', 0400, 'D', 'E' };
    static const char rejected[] = { 0400, 'X', 0 };

    CHECK(1, stdout != stderr && !ferror(stdout) && !ferror(stderr));
    CHECK(2, emit_text("BEGIN-STREAM-V1\n", stdout) >= 0);
    CHECK(3, emit_char('Q', stderr) == 'Q');
    CHECK(4, emit_items("xyz!", 2, 2, stdout) == 2);
    CHECK(5, emit_format(stderr, ":%d:%s:%c\n", -12, "ok", 'Z') == 10);
    CHECK(6, emit_items("X", 0, (size_t)-1, stdout) == 0);
    CHECK(7, emit_items("X", (size_t)-1, 0, stdout) == 0);
    CHECK(8, emit_items(partial, 2, 3, stdout) == 1);
    CHECK(9, ferror(stdout) && !ferror(stderr));
    clearerr(stdout);
    CHECK(10, !ferror(stdout));
    CHECK(11, emit_char(0400, stderr) == -1 && ferror(stderr));
    CHECK(12, !ferror(stdout));
    clearerr(stderr);
    CHECK(13, emit_text(rejected, stderr) == -1 && ferror(stderr));
    clearerr(stderr);
    CHECK(14, emit_format(stdout, "%cBAD", 0400) == -1 && ferror(stdout));
    clearerr(stdout);
    CHECK(15, !ferror(stdout) && !ferror(stderr));
    CHECK(16, emit_text("\nEND-STREAM-V1\n", stdout) >= 0);
    fail_id = 0;
    return 0;
}
