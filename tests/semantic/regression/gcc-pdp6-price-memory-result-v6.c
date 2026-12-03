/* Memory-result arithmetic and byte-pointer load/deposit regression.
 * Volatile pointer slots force the pointer value to be loaded at run time.
 * Unsigned word arithmetic has defined modulo-36-bit semantics. */
volatile int __test_exit, fail_id;
static volatile unsigned words[3] = {17U, 31U, 63U};
static volatile unsigned *volatile wp = words + 1;
static volatile unsigned char bytes[8] = {1,2,3,4,5,6,7,8};
static volatile unsigned char *volatile bp = bytes + 2;
static volatile unsigned char *volatile endp = bytes + 3;
static volatile unsigned sink;

static unsigned __attribute__((noinline)) word_update(unsigned a)
{
    *wp += a;
    return *wp;
}

static void __attribute__((noinline)) word_ops(unsigned a)
{
    *wp = a - *wp;
    *wp ^= 077U;
    *wp &= 0177U;
    *wp |= 0200U;
}

static unsigned __attribute__((noinline)) byte_update(unsigned a)
{
    volatile unsigned char *p = bp;
    *p = (unsigned char)a;
    return *p;
}

static unsigned __attribute__((noinline)) byte_next(unsigned a)
{
    volatile unsigned char *p = endp;
    *++p = (unsigned char)a;
    return *p;
}

int main(void)
{
    fail_id = 0;
    sink = word_update(9U);
    if (sink != 40U || words[1] != 40U) { fail_id=1; return 1; }
    word_ops(100U);
    if (words[1] != 0203U || words[0] != 17U || words[2] != 63U)
        { fail_id=2; return 1; }
    if (byte_update(0777U) != 0777U || bytes[2] != 0777U)
        { fail_id=3; return 1; }
    if (byte_next(0401U) != 0401U || bytes[4] != 0401U)
        { fail_id=4; return 1; }
    if (bytes[0]!=1 || bytes[1]!=2 || bytes[3]!=4 ||
        bytes[5]!=6 || bytes[6]!=7 || bytes[7]!=8)
        { fail_id=5; return 1; }
    return 0;
}
