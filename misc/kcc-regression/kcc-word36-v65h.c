extern void anchor;
extern unsigned long word;
extern unsigned char byte;
static unsigned long local;
volatile unsigned long v0 = (unsigned long)&anchor - 0x10000000L - 1;
volatile unsigned long v1 = (unsigned long)&word + 0777777UL;
volatile unsigned long v2 = 1UL + (unsigned long)&byte;
volatile unsigned long v3 = (unsigned long)&local - 0777777777777UL;
volatile unsigned long v4 = (unsigned long)&word - 0400000000000UL;
volatile unsigned long v5 = (unsigned long)&anchor + 0777777777777UL;
volatile int __test_exit;
int main(void)
{
    volatile unsigned long a = (unsigned long)&anchor;
    volatile unsigned long w = (unsigned long)&word;
    volatile unsigned long b = (unsigned long)&byte;
    volatile unsigned long l = (unsigned long)&local;
    if (v0 != a - 0x10000000L - 1) return 1;
    if (v1 != w + 0777777UL) return 2;
    if (v2 != 1UL + b) return 3;
    if (v3 != l - 0777777777777UL) return 4;
    if (v4 != w - 0400000000000UL) return 5;
    if (v5 != a + 0777777777777UL) return 6;
    return 0;
}
