/* An inactive secondary register must not affect optimizer decisions. */
#include "cckpcode.h"
#include <assert.h>
#include <string.h>

extern void codefnreset(void), code00(int, int, int);
extern void codr1_force(int, int, INT), foldskip(PCODE *, int);
extern PCODE *before(PCODE *);

static void reset(int base)
{
    memset(codes, 0, sizeof(codes));
    mincode = maxcode = base;
    previous = NULL;
    codefnreset();
    optobj = 1;
    r_minnopreserve = 1;
    r_maxnopreserve = R_MAX_NOPRESERVE;
    fnargkeepmask = 0;
}

static PCODE *put(int op, int type, int reg)
{
    PCODE *p = &codes[maxcode++ & (MAXCODE-1)];
    p->Pop = op;
    p->Ptype = type;
    p->Preg = reg;
    previous = p;
    return p;
}

static void compare(int base, int stale)
{
    PCODE *p;
    reset(base);
    codr1_force(P_MOVE, 2, 0123);
    previous->Pr2 = stale; /* not an operand of this constant instruction */
    code00(P_CAM+POF_ISSKIP+POS_SKPE, 1, 2);
    p = previous;
    assert(p != NULL);
    assert(p->Pop == P_CAI+POF_ISSKIP+POS_SKPE);
    assert((p->Ptype & PTF_ADRMODE) == PTA_RCONST);
    assert(p->Preg == 1 && p->Pvalue == 0123);
    assert(before(p) == NULL);
}

static void immediate_skip(int base, int stale)
{
    PCODE *add, *test;
    reset(base);
    add = put(P_ADD, PTV_IMMED, 1);
    add->Pvalue = 7;
    test = put(P_CAI+POF_ISSKIP+POS_SKPE, PTA_RCONST, 1);
    test->Pvalue = 20;
    test->Pr2 = stale; /* no secondary register in CAI */
    foldskip(test, 1);
    assert(add->Pop == P_NOP);
    assert(test->Pvalue == 13);
}

static void preserved_operand(void)
{
    PCODE *p;
    reset(0);
    p = put(P_CAM+POF_ISSKIP+POS_SKPE, PTA_REGIS, 1);
    p->Pr2 = 010; /* real, call-preserved operand */
    foldskip(p, 1);
    assert(p->Pop == P_CAM+POF_ISSKIP+POS_SKPE);
    assert(p->Pr2 == 010);
}

int main(void)
{
    int i, base;
    for (base = 0; base < MAXCODE; base += MAXCODE-1)
        for (i = 0; i < 16; ++i) {
            compare(base, i);
            immediate_skip(base, i);
        }
    preserved_operand();
    return 0;
}
