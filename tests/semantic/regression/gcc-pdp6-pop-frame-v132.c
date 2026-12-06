/* Ordinary C functions with one through four values live across a call.
   An independent assembly caller checks every callee-saved AC and SP. */
extern void clobber_v132(void);
volatile unsigned inputs_v132[8] = {1, 2, 4, 8};

unsigned frame1_v132(void)
{
    unsigned a = inputs_v132[0];
    clobber_v132();
    return a;
}

unsigned frame2_v132(void)
{
    unsigned a = inputs_v132[0], b = inputs_v132[1];
    clobber_v132();
    return a ^ b;
}

unsigned frame3_v132(void)
{
    unsigned a = inputs_v132[0], b = inputs_v132[1], c = inputs_v132[2];
    clobber_v132();
    return a ^ b ^ c;
}

unsigned frame4_v132(void)
{
    unsigned a = inputs_v132[0], b = inputs_v132[1];
    unsigned c = inputs_v132[2], d = inputs_v132[3];
    clobber_v132();
    return a ^ b ^ c ^ d;
}
