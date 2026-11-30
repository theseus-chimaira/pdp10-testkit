/* Exercise whole-word and partial-word pointer steps directly into
 * outgoing argument slots.  The callee checks actual target characters,
 * adjacent word arguments, and the complete encoded pointer. */
extern void abort(void);
volatile unsigned fail_id;
static char text_v60t[] = "0123456789abcdefghijk";
static unsigned short half_v60t[] = {011,022,033,044,055,066,077,0100};
static char *volatile byte_base = text_v60t;
static unsigned short *volatile half_base = half_v60t;
static void check_byte(int a,int b,int c,int d,char *p,int n,char expected)
    __attribute__((noinline));
static void check_byte(int a,int b,int c,int d,char *p,int n,char expected)
{
    if (a!=1 || b!=2 || c!=3 || d!=4 || *p!=expected ||
        p!=&text_v60t[n]) abort();
}
static void check_half(int a,int b,int c,int d,unsigned short *p,int n,
                       unsigned expected) __attribute__((noinline));
static void check_half(int a,int b,int c,int d,unsigned short *p,int n,
                       unsigned expected)
{
    if (a!=1 || b!=2 || c!=3 || d!=4 || *p!=expected ||
        p!=&half_v60t[n]) abort();
}
int main(void)
{
    char *p = byte_base;
    unsigned short *h = half_base;
    fail_id=1; check_byte(1,2,3,4,p+5,5,'5');
    fail_id=2; check_byte(1,2,3,4,p+9,9,'9');
    fail_id=3; check_byte(1,2,3,4,p+14,14,'e');
    fail_id=4; p+=13; check_byte(1,2,3,4,p-5,8,'8');
    fail_id=5; check_byte(1,2,3,4,p-9,4,'4');
    fail_id=6; check_half(1,2,3,4,h+3,3,044);
    fail_id=7; check_half(1,2,3,4,h+5,5,066);
    fail_id=8; h+=6; check_half(1,2,3,4,h-3,3,044);
    fail_id=0; return 0;
}
