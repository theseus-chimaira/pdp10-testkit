/* Explicit callback contract: context, output, null sink and failure. */
#include <stdarg.h>
#include <string.h>
extern int __p10stdio_vformat_v2(const char *, va_list,
                                int (*)(void *, int), void *);
struct sink {
    char text[24];
    unsigned int count, limit;
};
volatile int fail_id;
static struct sink state;
static int emit(void *context, int ch)
{
    struct sink *s = (struct sink *)context;
    if (s != &state || s->count >= s->limit) return -1;
    s->text[s->count++] = (char)ch;
    return 0;
}
static int forward(int (*fn)(void *, int), const char *fmt, ...)
{
    va_list ap;
    int r;
    va_start(ap,fmt);
    r=__p10stdio_vformat_v2(fmt,ap,fn,&state);
    va_end(ap);
    return r;
}
int main(void)
{
    state.count=0; state.limit=24;
    fail_id=1;
    if (forward(emit,"%d:%s:%c",-12,"ok",0400)!=8 ||
        state.count!=8 || memcmp(state.text,"-12:ok:",7) ||
        (unsigned char)state.text[7]!=0400) return 1;
    fail_id=2;
    state.count=0; state.limit=3;
    if (forward(emit,"%s","abcdef")!=-1 || state.count!=3 ||
        memcmp(state.text,"abc",3)) return 2;
    fail_id=3;
    if (forward(0,"x")!=-1 || state.count!=3) return 3;
    fail_id=0;
    return 0;
}
