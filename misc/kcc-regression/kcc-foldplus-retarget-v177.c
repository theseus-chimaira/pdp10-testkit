/* Exercise the actual ADD optimizer and interpret its bounded PCODE window. */
#include "cckpcode.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

extern void codefnreset(void), foldplus(PCODE *);

static PCODE *put(int op, int type, int reg, int operand)
{
    PCODE *p = &codes[maxcode++ & (MAXCODE-1)];
    p->Pop = op;
    p->Ptype = type;
    p->Preg = reg;
    if (type == PTA_REGIS) p->Pr2 = operand;
    else p->Pvalue = operand;
    previous = p;
    return p;
}

static void execute(INT *ac)
{
    PCODE *p;
    INT operand;
    int i;
    for (i = mincode; i < maxcode; ++i) {
        p = &codes[i & (MAXCODE-1)];
        if (p->Pop == P_NOP) continue;
        assert(p->Ptype == PTA_REGIS || p->Ptype == PTV_IMMED);
        operand = p->Ptype == PTA_REGIS ? ac[p->Pr2] : p->Pvalue;
        if (p->Pop == P_MOVE) ac[p->Preg] = operand;
        else if (p->Pop == P_ADD) ac[p->Preg] += operand;
        else assert(0);
    }
}

static int check(int base, int source, int live, int pattern)
{
    PCODE *p;
    VREG *allocated = NULL;
    INT ac[NREGS], expected[NREGS];
    int i, bad, writes = 0;
    vrinit();
    memset(codes, 0, sizeof(codes));
    mincode = maxcode = base;
    previous = NULL;
    codefnreset();
    optobj = 1;
    r_minnopreserve = 1;
    r_maxnopreserve = R_MAX_NOPRESERVE;
    fnargkeepmask = live == 1 ? (1 << source) : 0;
    if (pattern == 5) fnargkeepmask |= 1 << 2;
    if (live == 2) {
        assert(source == 1);
        allocated = vrretget();
        assert(!rfree(1));
    }
    for (i = 0; i < NREGS; ++i) ac[i] = 100 + 11*i;
    put(P_MOVE, PTA_REGIS, 5, source);
    switch (pattern) {
    case 0: p = put(P_ADD, PTA_REGIS, 5, 2); break;
    case 1: case 5:
        put(P_ADD, PTV_IMMED, 2, 7);
        p = put(P_ADD, PTA_REGIS, 5, 2); break;
    case 2:
        put(P_ADD, PTA_REGIS, 5, 2);
        p = put(P_ADD, PTV_IMMED, 5, 7); break;
    case 3: p = put(P_ADD, PTA_REGIS, 5, 5); break;
    case 4:
        put(P_ADD, PTA_REGIS, 2, 5);
        p = put(P_ADD, PTA_REGIS, 5, 2); break;
    case 6:
        put(P_ADD, PTA_REGIS, 5, source);
        p = put(P_ADD, PTV_IMMED, 5, 7); break;
    default: assert(0); return 1;
    }
    memcpy(expected, ac, sizeof(ac));
    execute(expected);
    foldplus(p);
    execute(ac);
    for (i = mincode; i < maxcode; ++i) {
        p = &codes[i & (MAXCODE-1)];
        if (p->Pop != P_NOP && p->Preg == source) ++writes;
    }
    bad = ac[5] != expected[5] ||
        ((live || source < r_minnopreserve || source > r_maxnopreserve) && (ac[source] != expected[source] || writes)) ||
        (pattern == 5 && ac[2] != expected[2]);
    if (!live && source == 1 && (pattern == 0 || pattern == 1))
        bad |= !writes || ac[1] != expected[5];
    if (bad) fprintf(stderr, "wrong ADD fold base=%d source=%o live=%d pattern=%d writes=%d result=%ld expected=%ld src=%ld expected_src=%ld ac2=%ld expected_ac2=%ld\n",
        base, source, live, pattern, writes, (long)ac[5], (long)expected[5], (long)ac[source], (long)expected[source], (long)ac[2], (long)expected[2]);
    if (allocated) vrfree(allocated);
    return bad;
}

int main(void)
{
    int base, pattern, bad = 0, total = 0;
    for (base = 0; base < MAXCODE; base += MAXCODE-1)
        for (pattern = 0; pattern < 7; ++pattern) {
            bad += check(base, 1, 1, pattern);
            bad += check(base, 1, 2, pattern);
            bad += check(base, 1, 0, pattern);
            bad += check(base, 010, 0, pattern);
            bad += check(base, R_ZERO, 0, pattern);
            bad += check(base, 015, 0, pattern);
            bad += check(base, R_SCRREG, 0, pattern);
            bad += check(base, R_SP, 0, pattern);
            total += 8;
        }
    printf("%d/%d ADD retargeting controls passed\n", total-bad, total);
    return bad != 0;
}
