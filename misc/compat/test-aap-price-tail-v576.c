/* Exact Type 166 tail operands. Reuse the isolated IT0 harness.
 * Initial physical cells are supplied once, so aliases are not guessed.
 * Independent result oracle applies pointer increment before inner EA.
 * A second, separate 16K bank is attached only for high-address SKIP.
 */
#include <stdint.h>
static void tail_flags_v576(const char *, uint64_t);
#define PRICE_PULSE_HOOK tail_flags_v576
#define PRICE_OPERANDS_NO_MAIN
#define attachmem attach_tail_v576
#include "test-aap-price-operands-v1.c"
#undef attachmem
#undef PRICE_OPERANDS_NO_MAIN
#undef PRICE_PULSE_HOOK

extern void attachmem(Mem *, int, Membus *, int);
static Mem *second_bank_v576;
static unsigned int seed_v576, final_flags_v576, overflow_v576;
static int stack_v576, high_v576;

void attach_tail_v576(Mem *m, int p, Membus *b, int n)
{
    attachmem(m, p, b, n);
    if (high_v576 && n == 0) {
        second_bank_v576 = makecoremem("/dev/null", 040000);
        assert(second_bank_v576);
        second_bank_v576->poweron(second_bank_v576);
        attachmem(second_bank_v576, p, b, 1);
    }
}

static void tail_flags_v576(const char *name, uint64_t ticks)
{
    unsigned int flags;
    (void)ticks;
    if (!stack_v576 || strcmp(name, "it0")) return;
    if (!fetches) {
        current->ar_ov_flag = !!(seed_v576 & 8);
        current->ar_cry0_flag = !!(seed_v576 & 4);
        current->ar_cry1_flag = !!(seed_v576 & 2);
        current->ar_pc_chg_flag = !!(seed_v576 & 1);
    } else if (fetches == 1) {
        flags = (current->ar_ov_flag ? 8 : 0) |
                (current->ar_cry0_flag ? 4 : 0) |
                (current->ar_cry1_flag ? 2 : 0) |
                (current->ar_pc_chg_flag ? 1 : 0);
        if (flags != final_flags_v576 || !!current->cpa_pdl_ov != overflow_v576) {
            fprintf(stderr, "tail stack flags got %u/%u expected %u/%u\n",
                    flags, !!current->cpa_pdl_ov, final_flags_v576, overflow_v576);
            exit(1);
        }
    }
}

struct tail_cell_v576 {
    unsigned int addr;
    word before, after;
};
static struct tail_cell_v576 cells_v576[64];
static unsigned int count_v576;

static struct tail_cell_v576 *lookup_v576(unsigned int addr)
{
    unsigned int i;
    for (i = 0; i < count_v576; ++i)
        if (cells_v576[i].addr == addr) return &cells_v576[i];
    fprintf(stderr, "missing initial physical cell %06o\n", addr);
    exit(2);
}

static word read_v576(unsigned int addr)
{
    return lookup_v576(addr)->after;
}

static void write_v576(unsigned int addr, word value)
{
    lookup_v576(addr)->after = value & FW;
}

static void byte_v576(unsigned int op, unsigned int ac, unsigned int ptr)
{
    unsigned int pos, size, ix, ea, roll;
    word bp, mask, data;
    bp = read_v576(ptr);
    pos = (bp >> 30) & 077;
    size = (bp >> 24) & 077;
    assert(size >= 1 && size <= 36 && !(bp & ((word)1 << 22)));
    if (op == 0134 || op == 0136) {
        assert(pos <= 36);
        roll = pos < size;
        pos = roll ? 36 - size : pos - size;
        assert(!roll || (bp & RT) != RT);
        bp = (bp & (((word)1 << 30) - 1)) + roll + ((word)pos << 30);
        write_v576(ptr, bp);
    }
    assert(pos + size <= 36);
    ix = (bp >> 18) & 017;
    ea = ((bp & RT) + (ix ? read_v576(ix) : 0)) & RT;
    mask = ((word)1 << size) - 1;
    data = read_v576(ea);
    if (op == 0134 || op == 0135)
        write_v576(ac, (data >> pos) & mask);
    else {
        assert(op == 0136 || op == 0137);
        write_v576(ea, (data & ~(mask << pos)) | ((read_v576(ac) & mask) << pos));
    }
}

static unsigned int push_v576(unsigned int op, unsigned int ea)
{
    word sp = read_v576(017), pushed, value;
    unsigned int top;
    pushed = (sp + 01000001) & FW;
    top = pushed & RT;
    assert(top != 017 && top != ENTRY && top != ENTRY+1 && top != ea);
    assert(op == 0260 || op == 0261);
    value = op == 0260 ? ((word)seed_v576 << 32) | (ENTRY+1) : read_v576(ea);
    write_v576(top, value);
    write_v576(017, pushed);
    final_flags_v576 = seed_v576 | (op == 0260 ? 1 : 0);
    overflow_v576 = (sp >> 18) == RT;
    return op == 0260 ? ea : ENTRY+1;
}

int threadmain(int argc, char **argv)
{
    char kind;
    unsigned int key, op, ac, x, ind, y, n, j, addr, ea, pc;
    unsigned long long value;
    int got, skip;
    (void)argc; (void)argv; debugfp = stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    while ((got = scanf(" %c %u %o %u %u %u %o %u %u", &kind,
                        &key, &op, &ac, &x, &ind, &y, &seed_v576, &n)) == 9) {
        assert(ac < 16 && x < 16 && ind <= 1 && seed_v576 < 16);
        assert(n <= sizeof cells_v576 / sizeof cells_v576[0]);
        high_v576 = kind == 'H'; stack_v576 = kind == 'S';
        count_v576 = n;
        for (j = 0; j < n; ++j) {
            unsigned int k;
            assert(scanf("%o %llo", &addr, &value) == 2);
            assert(addr < (high_v576 ? 0100000U : 040000U) && value <= FW);
            for (k = 0; k < j; ++k) assert(cells_v576[k].addr != addr);
            cells_v576[j].addr = addr;
            cells_v576[j].before = cells_v576[j].after = value;
        }
        ea = (y + (x ? read_v576(x) : 0)) & RT;
        if (ind) {
            word ptr = read_v576(ea);
            assert(!(ptr & ((word)037 << 18)));
            ea = ptr & RT;
        }
        pc = ENTRY + 1;
        if (kind == 'B') {
            assert(!ind);
            byte_v576(op, ac, ea);
        } else if (stack_v576) {
            assert(ac == 017);
            pc = push_v576(op, ea);
        } else {
            assert(high_v576 && !ind && !x && ea == 040000);
            assert(op == 0331 || op == 0335);
            value = read_v576(ea);
            if (ac) write_v576(ac, value);
            skip = op == 0331 ? !!(value & F0) : !(value & F0);
            pc += skip;
        }
        for (j = 0; j < n; ++j) {
            assert(cells_v576[j].addr != ENTRY && cells_v576[j].addr != pc);
            cell(cells_v576[j].addr, cells_v576[j].before, cells_v576[j].after, FW);
        }
        probe("tail-v576", op, ac, x, ind, y, pc, key);
        if (second_bank_v576) {
            CMem *c = second_bank_v576->module;
            free(c->filename); free(c->core); free(c); free(second_bank_v576);
            second_bank_v576 = NULL;
        }
    }
    return got != EOF || ferror(stdin);
}
