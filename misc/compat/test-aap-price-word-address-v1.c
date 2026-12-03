/* Type 166 word transfers and condition/control operations.
 * Check ordinary core/fast-AC data, fixed unit indexing and one
 * core indirect word. AC0 cases cover the optional result store
 * of SKIP/AOS/SOS, not arbitrary AC aliases. */
#define PRICE_OPERANDS_NO_MAIN
#include "test-aap-price-operands-v1.c"
#undef PRICE_OPERANDS_NO_MAIN

static void addressed_control(const char *kind, unsigned int op,
                              unsigned int ac, unsigned int ea,
                              unsigned int form, unsigned int key,
                              unsigned int pc)
{
    unsigned int y = ea, x = 0, ind = 0;
    if (form & 2) {
        cell(OUTPTR, ea, ea, FW);
        y = OUTPTR; ind = 1;
    }
    if (form & 1) {
        x = 5; y = (y - 1) & RT;
        cell(x, 1, 1, FW);
    }
    probe(kind, op, ac, x, ind, y, pc, 4 * key + form);
}

static void transfers(void)
{
    static const word patterns[] = {0, 1, FW, F0+1, 0123456654321ULL,
                                   0765432123456ULL};
    unsigned int group, mode, f, k, af, addr;
    word a, b, v, result;
    for (group = 0; group < 4; ++group)
        for (mode = 0; mode < 4; ++mode)
            for (f = 0; f < (mode == 1 ? 1U : 2U); ++f)
                for (k = 0; k < sizeof patterns / sizeof patterns[0]; ++k)
                    for (af = 0; af < 4; ++af) {
                        a = patterns[k];
                        addr = mode == 1 ? (unsigned int)(patterns[(k+3)%6] & RT)
                             : f ? DATA : 3;
                        b = mode == 1 ? addr : patterns[(k+3)%6];
                        v = mode == 2 ? a : b;
                        result = group == 0 ? v :
                                 group == 1 ? ((v&RT)<<18)|(v>>18) :
                                 group == 2 ? (-v)&FW :
                                 (v&F0) ? (-v)&FW : v;
                        cell(1,a,mode == 2 ? a : result,FW);
                        if (mode != 1)
                            cell(addr,b,mode >= 2 ? result : b,FW);
                        addressed(mode == 1 ? "move-immediate" :
                                  f ? "move-core" : "move-ac",
                                  0200+4*group+mode,1,addr,af,k);
                    }
    for (f = 0; f < 2; ++f)
        for (k = 0; k < sizeof patterns / sizeof patterns[0]; ++k)
            for (af = 0; af < 4; ++af) {
                addr = f ? DATA : 3;
                a = patterns[k]; b = patterns[(k+3)%6];
                cell(1,a,b,FW); cell(addr,b,a,FW);
                addressed(f ? "exch-core" : "exch-ac",0250,1,addr,af,k);
            }
}

static void conditions(void)
{
    static const int values[] = {-2,-1,0,1,2};
    unsigned int c, k, f, af, addr, pc, ac, key;
    int a, r;
    for (c = 0; c < 8; ++c)
        for (k = 0; k < sizeof values / sizeof values[0]; ++k)
            for (af = 0; af < 4; ++af) {
                a = values[k];
                for (f = 0; f < 3; ++f) {
                    addr = f == 0 ? 0 : f == 1 ? 3 : DATA;
                    cell(1,a,a,FW);
                    if (f) cell(addr,0,0,FW);
                    pc = ENTRY+1+condition(c,a);
                    addressed_control(f == 0 ? "cai" : f == 1 ?
                                      "cam-ac" : "cam-core",
                                      (f ? 0310 : 0300)+c,1,addr,af,k,pc);
                }
                cell(1,a,a,FW);
                addressed_control("jump",0320+c,1,TARGET,af,k,
                                  condition(c,a) ? TARGET : ENTRY+1);
                for (f = 0; f < 2; ++f) {
                    r = a + (f ? -1 : 1);
                    cell(1,a,r,FW);
                    addressed_control(f ? "soj" : "aoj",
                                      (f ? 0360 : 0340)+c,1,TARGET,af,k,
                                      condition(c,r) ? TARGET : ENTRY+1);
                }
                for (f = 0; f < 2; ++f)
                    for (ac = 0; ac < 2; ++ac) {
                        addr = f ? DATA : 3;
                        key = 2*k+ac;
                        cell(ac,7,ac ? a : 7,FW); cell(addr,a,a,FW);
                        addressed_control(f ? "skip-core" : "skip-ac",
                                          0330+c,ac,addr,af,key,
                                          ENTRY+1+condition(c,a));
                        r = a+1;
                        cell(ac,7,ac ? r : 7,FW); cell(addr,a,r,FW);
                        addressed_control(f ? "aos-core" : "aos-ac",
                                          0350+c,ac,addr,af,key,
                                          ENTRY+1+condition(c,r));
                        r = a-1;
                        cell(ac,7,ac ? r : 7,FW); cell(addr,a,r,FW);
                        addressed_control(f ? "sos-core" : "sos-ac",
                                          0370+c,ac,addr,af,key,
                                          ENTRY+1+condition(c,r));
                    }
            }
}

int threadmain(int argc, char **argv)
{
    (void)argc; (void)argv; debugfp = stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    transfers();
    conditions();
    return 0;
}
