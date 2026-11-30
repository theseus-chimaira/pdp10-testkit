/* Execute the real resident DLINK and DOBJ reader using bounded mock
 * word-file I/O. Only file/console services are substituted. */
#define main native_link_main
#include "dlink.c"
#undef main
#include "dobj3-fixture-v65f.h"

#define FILE_COUNT 3U
#define FD_COUNT 8U
#define OUTPUT_CAPACITY 32U
static kword_t output[OUTPUT_CAPACITY];
static unsigned int file_size[FILE_COUNT];
static unsigned int fd_file[FD_COUNT], fd_pos[FD_COUNT];
static int partial;
volatile int __test_exit;

/* S6 path and option decoding is independent of the linker. */
int u_s6_eq(const kword_t *p, const char *s)
{
    unsigned int i, n;
    n = (unsigned int)p[0];
    for (i = 0U; i < n; ++i) {
        if (!s[i] || (((p[1U + i / 6U] >>
            (30U - 6U * (i % 6U))) & 077UL) + 040UL) !=
            (kword_t)s[i])
            return 0;
    }
    return s[n] == 0;
}

int dsys_open(kword_t *p, unsigned int flags)
{
    unsigned int file, i;
    if (u_s6_eq(p, "ROOT")) file = 0U;
    else if (u_s6_eq(p, "LIB")) file = 1U;
    else if (u_s6_eq(p, "OUT")) file = 2U;
    else return -1;
    if (file == 2U && (flags & SYS_O_TRUNC)) file_size[file] = 0U;
    for (i = 0U; i < FD_COUNT; ++i) {
        if (fd_file[i] == 0U) {
            fd_file[i] = file + 1U;
            fd_pos[i] = 0U;
            return (int)i + 3;
        }
    }
    return -1;
}

int dsys_close(int fd)
{
    if (fd < 3 || fd >= 3 + FD_COUNT || !fd_file[fd - 3])
        return -1;
    fd_file[fd - 3] = 0U;
    return 0;
}

kword_t dsys_seek(int fd, kword_t offset, unsigned int whence)
{
    unsigned int i;
    if (fd < 3 || fd >= 3 + FD_COUNT || whence != SYS_SEEK_SET)
        return (kword_t)-1;
    i = (unsigned int)(fd - 3);
    if (!fd_file[i] || offset > file_size[fd_file[i] - 1U])
        return (kword_t)-1;
    fd_pos[i] = (unsigned int)offset;
    return offset;
}

int dsys_read_words(int fd, kword_t *buf, unsigned int n)
{
    unsigned int i, file, pos, j;
    const kword_t *src;
    if (fd < 3 || fd >= 3 + FD_COUNT) return -1;
    i = (unsigned int)(fd - 3);
    if (!fd_file[i]) return -1;
    file = fd_file[i] - 1U;
    pos = fd_pos[i];
    if (pos > file_size[file]) return -1;
    if (n > file_size[file] - pos) n = file_size[file] - pos;
    if (partial && n > 1U) n = 1U;
    src = file == 0U ? root_words : file == 1U ? archive_words : output;
    for (j = 0U; j < n; ++j) buf[j] = src[pos + j];
    fd_pos[i] += n;
    return (int)n;
}

int u_write_words_all(int fd, const kword_t *buf, unsigned int n)
{
    unsigned int i, pos, j;
    if (fd < 3 || fd >= 3 + FD_COUNT) return -1;
    i = (unsigned int)(fd - 3);
    if (fd_file[i] != 3U) return -1;
    pos = fd_pos[i];
    if (pos > OUTPUT_CAPACITY || n > OUTPUT_CAPACITY - pos) return -1;
    for (j = 0U; j < n; ++j) output[pos + j] = buf[j];
    fd_pos[i] += n;
    if (fd_pos[i] > file_size[2]) file_size[2] = fd_pos[i];
    return 0;
}

int dsys_unlink(kword_t *p)
{
    if (!u_s6_eq(p, "OUT")) return -1;
    file_size[2] = 0U;
    return 0;
}
int u_putc(int fd, int c) { (void)fd; (void)c; return 0; }
int u_puts(int fd, const char *s) { (void)fd; (void)s; return 0; }
int u_put_s6(int fd, const kword_t *s) { (void)fd; (void)s; return 0; }
int u_put_uint(int fd, kword_t v) { (void)fd; (void)v; return 0; }
int u_put_octal(int fd, kword_t v, unsigned int d)
{ (void)fd; (void)v; (void)d; return 0; }
int u_crlf(int fd) { (void)fd; return 0; }
int u_text_sink_attach(int fd) { (void)fd; return 0; }
int u_text_sink_detach(void) { return 0; }

/* Reset only the same zero-initialized process state a new invocation
 * would receive. All file and relocation handling is the real linker. */
static void reset_link(void)
{
    unsigned int i;
    nl_object_count = nl_archive_count = nl_def_count = 0U;
    nl_def_name_used = nl_local_count = nl_local_name_used = 0U;
    for (i = 0U; i < FD_COUNT; ++i) fd_file[i] = 0U;
    file_size[0] = sizeof(root_words) / sizeof(root_words[0]);
    file_size[1] = sizeof(archive_words) / sizeof(archive_words[0]);
    file_size[2] = 0U;
}

int main(void)
{
    unsigned int mode, i, j;
    kword_t saved;
    kword_t *args[8];
    args[0] = arg_name; args[1] = arg_out; args[2] = arg_file;
    args[3] = arg_base; args[5] = arg_relax;
    args[6] = arg_root; args[7] = arg_lib;
    for (partial = 0; partial < 2; ++partial) {
        for (mode = 0U; mode < 3U; ++mode) {
            reset_link();
            args[4] = bases[mode];
            if (native_link_main(8, args) != 0) return 1;
            if (file_size[2] != EXPECTED_WORDS) return 2;
            for (i = 0U; i < EXPECTED_WORDS; ++i)
                if (output[i] != expected[mode][i]) return 3;
            for (i = 0U; i < FD_COUNT; ++i)
                if (fd_file[i] != 0U) return 4;
        }
        reset_link();
        args[4] = arg_zero;
        if (native_link_main(8, args) == 0 || file_size[2] != 0U) return 5;
        args[4] = bases[0];
        /* Mutations must fail before producing a usable image. */
        for (j = 0U; j < BAD_COUNT; ++j) {
            reset_link();
            saved = root_words[bad_offsets[j]];
            root_words[bad_offsets[j]] = bad_values[j];
            if (native_link_main(8, args) == 0 || file_size[2] != 0U)
                return 6;
            root_words[bad_offsets[j]] = saved;
        }
        reset_link();
        if (native_link_main(7, args) == 0 || file_size[2] != 0U) return 7;
    }
    return 0;
}
