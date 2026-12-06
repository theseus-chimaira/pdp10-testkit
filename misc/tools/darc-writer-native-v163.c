/* Run the real resident DARC writer against bounded mock word files.
 * Large sparse fixtures exercise preflight without allocating payloads.
 * Small fixtures exercise the complete byte-exact word stream. */
#define main native_darc_main
#include "darc.c"
#undef main
#include "darc-writer-fixture-v163.h"

#define OUTPUT_CAPACITY 80U
static kword_t output[OUTPUT_CAPACITY];
static kword_t *src[2];
static kword_t lengths[2], pos[3], output_size, truncated_size;
static unsigned int opened[3], output_attempts;
static int partial, sparse, stop_at_open;
volatile int __test_exit;

int u_s6_eq(const kword_t *p, const char *s)
{
    unsigned int i, n;
    n = (unsigned int)p[0];
    for (i = 0U; i < n; ++i) {
        if (!s[i] || (((p[1U+i/6U] >>
             (30U-6U*(i%6U))) & 077UL)+040UL) != (kword_t)s[i])
            return 0;
    }
    return s[n] == 0;
}

int dsys_open(kword_t *path, unsigned int flags)
{
    unsigned int i;
    (void)flags;
    if (u_s6_eq(path,"ROOT")) i=0U;
    else if (u_s6_eq(path,"LIB")) i=1U;
    else if (u_s6_eq(path,"OUT")) {
        ++output_attempts;
        if (stop_at_open) return -1;
        i=2U;
        output_size=0UL;
    } else return -1;
    if (opened[i]) return -1;
    opened[i]=1U;
    pos[i]=0UL;
    return (int)i+3;
}

int dsys_close(int fd)
{
    if (fd<3 || fd>5 || !opened[fd-3]) return -1;
    opened[fd-3]=0U;
    return 0;
}

kword_t dsys_seek(int fd,kword_t off,unsigned int whence)
{
    if (fd<3 || fd>5 || !opened[fd-3] || whence!=SYS_SEEK_SET)
        return (kword_t)-1;
    if (off>(fd==5 ? output_size : lengths[fd-3])) return (kword_t)-1;
    pos[fd-3]=off;
    return off;
}

int dsys_read_words(int fd,kword_t *buf,unsigned int n)
{
    unsigned int i,j;
    kword_t at;
    if (fd<3 || fd>4 || !opened[fd-3]) return -1;
    i=(unsigned int)(fd-3);
    if ((kword_t)n>lengths[i]-pos[i]) n=(unsigned int)(lengths[i]-pos[i]);
    if (partial && n>1U) n=1U;
    for (j=0U;j<n;++j) {
        at=pos[i]++;
        if (sparse && i==0U) {
            if (at==0UL) buf[j]=nd_magic("DOBJ1 ");
            else if (at==1UL) buf[j]=nd_halves(lengths[0]-5UL,0UL);
            else if (at<5UL) buf[j]=0UL;
            else buf[j]=0254200000000UL;
        } else buf[j]=src[i][at];
    }
    return (int)n;
}

int u_write_words_all(int fd,const kword_t *buf,unsigned int n)
{
    unsigned int j;
    if (fd!=5 || !opened[2] || pos[2]+n>OUTPUT_CAPACITY) return -1;
    for (j=0U;j<n;++j) output[pos[2]++]=buf[j];
    if (pos[2]>output_size) output_size=pos[2];
    return 0;
}

int dsys_truncate(kword_t *path,kword_t n)
{
    if (!u_s6_eq(path,"OUT") || n>OUTPUT_CAPACITY) return -1;
    truncated_size=n;
    return 0;
}

int dsys_unlink(kword_t *path)
{
    if (!u_s6_eq(path,"OUT")) return -1;
    output_size=0UL;
    return 0;
}
int u_puts(int fd,const char *s) {(void)fd;(void)s;return 0;}
int u_put_s6(int fd,const kword_t *s) {(void)fd;(void)s;return 0;}
int u_crlf(int fd) {(void)fd;return 0;}
int u_putc(int fd,int c) {(void)fd;(void)c;return 0;}
int u_put_uint(int fd,kword_t v) {(void)fd;(void)v;return 0;}
int u_put_octal(int fd,kword_t v,unsigned int d) {(void)fd;(void)v;(void)d;return 0;}

static void reset(void)
{
    unsigned int i;
    for (i=0U;i<3U;++i) opened[i]=0U;
    output_attempts=0U;
    output_size=truncated_size=0UL;
}

int main(void)
{
    unsigned int i,j,allow;
    int rc;
    kword_t *args[5];
    args[0]=arg_name;args[1]=arg_out;args[2]=arg_file;
    args[3]=arg_root;args[4]=arg_lib;
    for (partial=0;partial<2;++partial) {
        for (i=0U;i<sizeof(small_cases)/sizeof(small_cases[0]);++i) {
            reset();sparse=stop_at_open=0;
            src[0]=small_cases[i].a;src[1]=small_cases[i].b;
            lengths[0]=small_cases[i].an;lengths[1]=small_cases[i].bn;
            rc=native_darc_main(lengths[1]?5:4,args);
            if (rc || output_attempts!=1U ||
                output_size!=small_cases[i].wn || truncated_size!=output_size)
                return 1;
            for (j=0U;j<output_size;++j)
                if (output[j]!=small_cases[i].want[j]) return 2;
        }
        /* The mock output OPEN deliberately fails. Verify whether
         * preflight reached it, independently of the final return code. */
        for (i=0U;i<sizeof(large_cases)/sizeof(large_cases[0]);++i) {
            reset();sparse=stop_at_open=1;
            lengths[0]=large_cases[i].length;
            if (large_cases[i].second==1U) {
                src[1]=indexed;lengths[1]=sizeof(indexed)/sizeof(*indexed);
            } else if (large_cases[i].second==2U) {
                src[1]=unindexed;lengths[1]=sizeof(unindexed)/sizeof(*unindexed);
            } else lengths[1]=0UL;
            allow=large_cases[i].allow;
#ifdef EXPECT_OLD
            allow=1U;
#endif
            rc=native_darc_main(lengths[1]?5:4,args);
            if (!rc || output_attempts!=allow || output_size || truncated_size)
                return 3;
        }
    }
    return 0;
}
