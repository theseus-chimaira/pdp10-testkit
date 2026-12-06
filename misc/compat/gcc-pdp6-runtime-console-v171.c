/* Exercise the actual console adapter with a mock monitor service.
 * This is not booted DAIMOS syscall qualification. */
#include <p10stdio-daimos-v1.h>
#include <stdarg.h>
#include <string.h>
static char output[32];
static unsigned int count, limit, wrong_fd;
volatile int fail_id;
int dsys_writechar(int fd,int ch)
{
    if (fd!=1) { wrong_fd=1; return -1; }
    if (count>=limit) return -1;
    output[count++]=(char)ch;
    return 0;
}
static int forward(const char *fmt,...)
{
    va_list ap;
    int r;
    va_start(ap,fmt);
    r=vprintf(fmt,ap);
    va_end(ap);
    return r;
}
int main(void)
{
    limit=32;
    fail_id=1;
    if (printf("%d:%s",12,"ok")!=5 || puts("!")!=0 ||
        forward("%c:%d",'X',-2)!=4 || putchar(0400)!=0400 ||
        count!=12 || memcmp(output,"12:ok!\nX:-2",11) ||
        (unsigned char)output[11]!=0400 || wrong_fd) return 1;
    fail_id=2;
    count=0;limit=2;
    if (printf("%s","abc")!=-1 || count!=2 ||
        memcmp(output,"ab",2) || putchar('x')!=-1 ||
        puts("x")!=-1 || forward("%d",7)!=-1 || wrong_fd) return 2;
    fail_id=3;
    if (puts((const char *)0)!=-1) return 3;
    fail_id=0;
    return 0;
}
