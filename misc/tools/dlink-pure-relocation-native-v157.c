/* Execute the real resident DLINK and DOBJ reader using bounded mock
 * word-file I/O. Only file/console services are substituted. */
#define main native_link_main
#include "dlink.c"
#undef main
#include "dlink-pure-relocation-fixture-v157.h"

#define FILE_COUNT 4U
#define FD_COUNT 8U
#define OUTPUT_CAPACITY 80U
static kword_t output[OUTPUT_CAPACITY];
static unsigned int file_size[FILE_COUNT];
static unsigned int fd_file[FD_COUNT], fd_pos[FD_COUNT];
static int partial;
/* Capture the real linker's symbol map output. Console diagnostics
 * remain outside the word-file fixture. */
static char map_text[64];
static unsigned int map_used;
volatile int __test_exit;

/* Real DAIMOS libc realloc/malloc is linked into this harness. Supply
 * a bounded mock process break instead of invoking a monitor UUO. */
static kword_t test_heap[2048];
static kword_t test_break;

kword_t dsys_brk(kword_t next)
{
    kword_t base = (kword_t)(unsigned long)test_heap;
    if (test_break == 0UL) test_break = base;
    if (next == 0UL) return test_break;
    if (next < base || next > base + 2048UL) return (kword_t)-1;
    test_break = next;
    return next;
}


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
    else if (u_s6_eq(p, "MAP")) file = 3U;
    else return -1;
    if (file == 2U && (flags & SYS_O_TRUNC)) file_size[file] = 0U;
    if (file == 3U && (flags & SYS_O_TRUNC)) map_used = 0U;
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
    if (u_s6_eq(p, "MAP")) {
        map_used = 0U;
        return 0;
    }
    if (!u_s6_eq(p, "OUT")) return -1;
    file_size[2] = 0U;
    return 0;
}
int u_putc(int fd, int c)
{
    if (fd >= 3 && fd < 3 + FD_COUNT && fd_file[fd - 3] == 4U) {
        if (map_used + 1U >= sizeof(map_text)) return -1;
        map_text[map_used++] = (char)c;
        map_text[map_used] = 0;
    }
    return 0;
}
int u_puts(int fd, const char *s) { (void)fd; (void)s; return 0; }
int u_put_s6(int fd, const kword_t *s) { (void)fd; (void)s; return 0; }
int u_put_uint(int fd, kword_t v) { (void)fd; (void)v; return 0; }
int u_put_octal(int fd, kword_t v, unsigned int d)
{
    if (!d || d > 12U) return -1;
    while (d != 0U) {
        --d;
        if (u_putc(fd, '0' + (int)((v >> (d * 3U)) & 7UL))) return -1;
    }
    return 0;
}
int u_crlf(int fd) { return u_putc(fd, '\r') || u_putc(fd, '\n'); }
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
    file_size[2] = file_size[3] = 0U;
    map_used = 0U;
    map_text[0] = 0;
}


/* Exercise both bitmap halves, word boundaries and a streaming boundary.
 * The oracle derives the original target section and address directly. */
int main(void)
{
    unsigned int s, t, b, op, pure, i, j;
    unsigned int site, sec, off;
    kword_t ea, mask, flags, want, base;
    int rc, accept, argc;
    kword_t *args[8];
    args[0] = arg_name; args[1] = arg_out; args[2] = arg_file;
    args[3] = arg_base;
    for (partial = 0; partial < 2; ++partial) {
        for (s = 0U; s < 8U; ++s) {
            site = (unsigned int)sites[s];
            for (t = 0U; t < 8U; ++t) {
                sec = (unsigned int)target_sec[t];
                off = (unsigned int)target_off[t];
                /* First and last opcode classes needed here: direct
                 * store and direct read; host covers index/indirect too. */
                for (op = 0U; op < 2U; ++op) {
                    root_words[5U + site] = nd_halves(ops[op], sec ? 0UL : off);
                    root_words[3] = nd_halves(sec ? 1UL : 0UL, 0UL);
                    root_words[REL_INDEX] = nd_halves(0110000UL |
                        ((kword_t)sec << 9), site);
                    root_words[REL_INDEX + 2U] = off;
                    for (b = 0U; b < 2U; ++b) {
                        base = b ? 020UL : 0UL;
                        args[4] = bases[b];
                        for (pure = 0U; pure < 2U; ++pure) {
                            /* Cover every target at zero base with a
                             * direct store. Sample read, fixed-base
                             * and ordinary-link controls at each site. */
                            if (!pure) {
                                if (b || op || t != 0U) continue;
                            } else if (b) {
                                if (op || (t != 0U && t != 6U)) continue;
                            } else if (op && t != 0U && t != 4U)
                                continue;
                            reset_link();
                            if (!sec) file_size[0] -= 3U;
                            argc = 5;
                            if (pure) args[argc++] = arg_pure;
                            args[argc++] = arg_root;
                            accept = !(pure && op == 0U && sec == 1U);
#ifdef EXPECT_OLD
                            if (!b && off < 020U) accept = 1;
#endif
                            rc = native_link_main(argc, args);
                            if ((rc == 0) != accept) return 1;
                            if (!accept) {
                                if (file_size[2]) return 2;
                                continue;
                            }
                            if (file_size[2] != TEXT_WORDS + 6U) return 3;
                            flags = pure ? 0200000UL : 0UL;
                            if (output[0] != nd_halves(nd_lh(nd_magic("DXR2  ")),0UL) ||
                                output[1] != nd_halves(TEXT_WORDS+1U,flags|1UL) ||
                                output[2] != nd_halves(TEXT_WORDS,nd_lh(nd_magic("TX2   "))))
                                return 4;
                            ea = off;
                            if (sec) {
                                ea += base;
                                if (sec == 2U) ea += TEXT_WORDS;
                                if (sec == 3U) ea += TEXT_WORDS + 1U;
                            }
                            for (i = 0U; i < TEXT_WORDS; ++i) {
                                want = i == site ? nd_halves(ops[op],ea) : 0254200000000UL;
                                if (output[3U+i] != want) return 5;
                            }
                            if (output[3U+TEXT_WORDS] != 0UL) return 6;
                            for (j = 0U; j < 2U; ++j) {
                                mask = sec && !b && j == site/36U ?
                                    1UL << (35U - site%36U) : 0UL;
                                if (output[4U+TEXT_WORDS+j] != mask) return 7;
                            }
                        }
                    }
                    root_words[5U + site] = 0254200000000UL;
                }
            }
        }
    }
    return 0;
}
