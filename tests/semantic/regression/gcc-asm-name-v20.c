/* Assembler names and file-scope asm are host text, even when the
   default target literal representation stores two octets per byte. */
volatile int __test_exit, fail_id;

static unsigned first(unsigned x) __asm__("asm_first_v20");
static unsigned __attribute__((noinline)) first(unsigned x)
{
    return x + 17;
}

static unsigned second(unsigned x) __asm__("asm_second_v20");
static unsigned __attribute__((noinline)) second(unsigned x)
{
    return x ^ 053;
}

extern unsigned alias_first(unsigned) __asm__("asm_first_" "v20");
extern unsigned alias_first(unsigned) __asm__("asm_first_v20");
extern unsigned alias_second(unsigned) __asm__("asm_second_v20");

static volatile unsigned data __asm__("asm_data_v20") = 0123456;
extern volatile unsigned data_alias __asm__("asm_data_v20");

__asm__(".text\n\t.globl asm_raw_v20\n"
        "asm_raw_v20:\n\tmovei 1,077\n\tpopj 17,");
extern unsigned raw(void) __asm__("asm_raw_v20");

int main(void)
{
    fail_id = 1;
    if (first(9) != 26 || second(5) != (5 ^ 053)) return 1;
    fail_id = 2;
    if (alias_first(23) != 40 || alias_second(4) != (4 ^ 053)) return 1;
    fail_id = 3;
    if (data != 0123456 || data_alias != 0123456) return 1;
    data_alias = 0765432;
    if (data != 0765432) return 1;
    fail_id = 4;
    if (raw() != 077) return 1;
    fail_id = 0;
    return 0;
}
