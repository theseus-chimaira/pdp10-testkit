/* Explicit GNU stdio builtins must use the library ABI even if a
 * local function has the ordinary library name. Check real output,
 * return values, invalid streams and the device's seven-bit limit. */
extern int *stdout, *stderr;
volatile unsigned fail_id;
#define CHECK(n,c) do { fail_id=(n); if (!(c)) return 1; } while (0)

static int printf(const char *format, ...)
{
    return *format == 'L' ? 123 : -1;
}

int main(void)
{
    char bytes[] = "ABCD";
    char partial[] = { 'X', 0400, 'Y', 'Z' };
    int local;
    int *s;
    CHECK(1,stdout && stderr && stdout != stderr);
    CHECK(2,printf("Local", 7)==123);
    CHECK(3,__builtin_puts("BEGIN-V65S")>=0);
    CHECK(4,__builtin_printf("%d:%s:%c\n",-17,"ok",'Q')==9);
    s=stderr;
    CHECK(5,__builtin_fprintf(s,"%u:%s\n",42U,"err")==7);
    CHECK(6,__builtin_fputs("F:",stdout)>=0);
    CHECK(7,__builtin_fputc('P',stderr)=='P');
    CHECK(8,__builtin_putchar('\n')=='\n');
    CHECK(9,__builtin_fwrite(bytes,2,2,stdout)==2);
    CHECK(10,__builtin_fputc('\n',stdout)=='\n');
    CHECK(11,__builtin_fwrite(bytes,0,20,stdout)==0);
    CHECK(12,__builtin_fwrite(bytes,1,0,stdout)==0);
    CHECK(13,__builtin_fputs("BAD",&local)==-1);
    CHECK(14,__builtin_fprintf((int *)0,"BAD")==-1);
    CHECK(15,__builtin_fputc('B',(int *)0)==-1);
    CHECK(16,__builtin_fwrite(bytes,1,4,&local)==0);
    CHECK(17,__builtin_fputc(0400,stdout)==-1);
    CHECK(18,__builtin_fwrite(partial,2,2,stderr)==0);
    CHECK(19,__builtin_fputc('\n',stderr)=='\n');
    CHECK(20,__builtin_puts("END-V65S")>=0);
    fail_id=0;
    return 0;
}
