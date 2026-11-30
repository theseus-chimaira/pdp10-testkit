/* Full-word integer addresses must not inherit 18-bit EA truncation. */
unsigned long words[8];
unsigned char bytes[8];
volatile int __test_exit;

unsigned long borrow(void) { return (unsigned long)&words[0] - 0400000000000UL; }
#ifndef EA_BORROW_ONLY
unsigned long carry(void) { return (unsigned long)&words[0] + 0777777UL; }
unsigned long reverse(unsigned long n) { return n + (unsigned long)&words[0]; }
unsigned long variable(unsigned long n) { return (unsigned long)&words[0] + n; }
unsigned long subtract(unsigned long n) { return (unsigned long)&words[0] - n; }
unsigned long byteadd(void) { return (unsigned long)&bytes[0] + 0777777UL; }
unsigned long byterevert(unsigned long n) { return n + (unsigned long)&bytes[0]; }
unsigned long chain(void) { return (unsigned long)&words[0] + 0777777UL + 3UL; }
unsigned long *pointer(int n) { return words + n; }
unsigned long *back(int n) { return &words[5] - n; }

int main(void)
{
    volatile unsigned long w = (unsigned long)&words[0];
    volatile unsigned long b = (unsigned long)&bytes[0];
    volatile unsigned long n = 0777777UL;
    volatile int i = 3;
    if (carry() != w + n) return 1;
    if (borrow() != w - 0400000000000UL) return 2;
    if (reverse(n) != w + n) return 3;
    if (variable(n) != w + n) return 4;
    if (subtract(n) != w - n) return 5;
    if (byteadd() != b + n) return 6;
    if (byterevert(n) != b + n) return 7;
    if (chain() != w + n + 3UL) return 8;
    if (pointer(i) != &words[3]) return 9;
    if (back(i) != &words[2]) return 10;
    *pointer(i) = 0123456701234UL;
    if (words[3] != 0123456701234UL) return 11;
    return 0;
}
#else
/* Test subtraction separately: a rejected carry relocation must not
 * prevent the old compiler's bad subtraction from executing. */
int main(void)
{
    volatile unsigned long w = (unsigned long)&words[0];
    return borrow() != w - 0400000000000UL;
}
#endif
