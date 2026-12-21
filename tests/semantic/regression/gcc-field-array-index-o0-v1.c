/* EXPAND_SUM must not leave a memory-held record pointer inside the
 * address of a narrow field extraction. At -O0 that invalid address used
 * to reach instantiate_virtual_regs_1 when the field indexed an array. */
struct record {
    unsigned char kind;
    short opcode;
    unsigned char reg;
    short index;
    long rest;
};

static unsigned table[512];
static struct record sample;

unsigned __attribute__((noinline))
field_lookup(struct record *p)
{
    return table[p->reg];
}

int main(void)
{
    static unsigned inputs[] = {0, 1, 7, 63, 255, 256, 510, 511};
    unsigned i, index;
    for (i = 0; i < 512; ++i)
        table[i] = i * 37 + 19;
    sample.kind = 511;
    sample.opcode = -7;
    sample.index = 123;
    sample.rest = 456;
    for (i = 0; i < sizeof(inputs) / sizeof(inputs[0]); ++i) {
        index = inputs[i];
        sample.reg = index;
        if (field_lookup(&sample) != index * 37 + 19)
            return 1;
    }
    if (sample.kind != 511 || sample.opcode != -7 || sample.index != 123
        || sample.rest != 456)
        return 2;
    return 0;
}
