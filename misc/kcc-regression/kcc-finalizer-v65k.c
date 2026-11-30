/* Test real allocator-ring finalization and the KGEN stream writer. */
#include "cckpcode.h"
#include <assert.h>
#include <string.h>

extern void flushcode(void), codefnreset(void);
extern PCODE *test_newcode_v65k(int, int, int);

static char *path;

static void reset(int base)
{
    memset(codes, 0, sizeof(codes));
    mincode = maxcode = base;
    previous = NULL;
    codefnreset();
    optobj = 0;
    out = fopen(path, "w+b");
    assert(out != NULL);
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

static void triple(int skipped)
{
    put(P_TRN+POF_ISSKIP+POS_SKPA, PTA_RCONST | skipped, 0);
    put(P_JRST, PTA_MINDEXED | PTF_SKIPPED, 0)->Poffset = 0200;
    put(P_MOVE, PTA_REGIS, 1)->Pr2 = 2;
}

static int nextop(void)
{
    INT w[KPCODE_PCODE_WORDS];
    unsigned kind, n;
    while (kpcode_read_record(out, &kind, w, KPCODE_PCODE_WORDS, &n) == 0) {
        assert(kind == KPCODE_REC_PCODE && n == KPCODE_PCODE_WORDS);
        if (w[KPCODE_PCODE_POP] != P_NOP)
            return (int)w[KPCODE_PCODE_POP];
    }
    return -1;
}

int main(int argc, char **argv)
{
    PCODE *p, *q;
    int i;
    assert(argc == 2);
    path = argv[1];

    /* A stale predecessor outside the live, wrapping ring is not a
     * hazard. Since v65m, KGEN serializes the untouched triple;
     * KOPT owns its final rewrite. */
    reset(MAXCODE-2);
    triple(0);
    codes[MAXCODE-3].Pop = P_CAM+POF_ISSKIP+POS_SKPE;
    flushcode();
    rewind(out);
#if KPCODE_VERSION >= 24
    assert(nextop() == P_TRN+POF_ISSKIP+POS_SKPA);
    assert(nextop() == P_JRST);
    assert(nextop() == P_MOVE);
#else
    assert(nextop() == P_SKIP+POF_ISSKIP+POS_SKPA);
    assert(nextop() == P_JRST);
#endif
    assert(nextop() == -1);
    fclose(out);

    /* The actual predecessor has already been emitted. Its skip
     * metadata must prevent a conditional TRNA from being folded. */
    reset(0);
    triple(PTF_SKIPPED);
    flushcode();
    rewind(out);
    assert(nextop() == P_TRN+POF_ISSKIP+POS_SKPA);
    assert(nextop() == P_JRST);
    assert(nextop() == P_MOVE);
    assert(nextop() == -1);
    fclose(out);

    /* Overflow must not inspect the stale slot being reserved, even
     * when all remaining initialized successors are NOP holes. */
    reset(0);
    put(P_TRN+POF_ISSKIP+POS_SKPA, PTA_RCONST, 0);
    q = put(P_JRST, PTA_MINDEXED | PTF_SKIPPED, 0);
    q->Poffset = 0200;
    for (i = 2; i < MAXCODE-2; ++i)
        put(P_NOP, PTA_RCONST, 0);
    previous = q;
    p = &codes[maxcode & (MAXCODE-1)];
    p->Pop = P_MOVE;
    p->Ptype = PTA_REGIS;
    p->Preg = 1;
    p->Pr2 = 2;
    p = test_newcode_v65k(PTA_REGIS, P_MOVE, 3);
    p->Pr2 = 4;
    flushcode();
    rewind(out);
    assert(nextop() == P_TRN+POF_ISSKIP+POS_SKPA);
    assert(nextop() == P_JRST);
    assert(nextop() == P_MOVE);
    assert(nextop() == -1);
    fclose(out);

    /* NOP holes are not physical instructions and cannot consume an
     * emitted skip. Check the actual metadata on the next new slot. */
    reset(0);
    put(P_CAI+POF_ISSKIP+POS_SKPE, PTA_RCONST, 1);
    put(P_NOP, PTA_RCONST, 0);
    flushcode();
    p = test_newcode_v65k(PTA_REGIS, P_MOVE, 2);
    assert(prevskips(p));
    fclose(out);
    puts("PASS producer finalizer: wrap, incoming skip, overflow and NOP holes");
    return 0;
}
