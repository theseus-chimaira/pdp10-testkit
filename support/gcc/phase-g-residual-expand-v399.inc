/* Test the actual registered optab and pre-reload splitter. */
#include "optabs.h"
static void
v399_probe_expanders (void)
{
  rtx q = gen_reg_rtx (SImode);
  rtx r = gen_reg_rtx (SImode);
  rtx a = gen_reg_rtx (SImode);
  rtx b = gen_reg_rtx (SImode);
  rtx mem = gen_rtx_MEM (DImode, gen_rtx_REG (Pmode, 4));
  rtx pattern, insn, seq;
  int ok;
  start_sequence ();
  fprintf(stderr,"PROBE399 BEGIN 534 0\n");
  ok = expand_twoval_binop (udivmod_optab, a,b,q,r,1);
  fprintf(stderr,"PROBE399 END 534 0 %d -1\n",ok);
  print_rtl(stderr,get_insns());
  end_sequence ();
  start_sequence ();
  pattern = gen_rtx_SET (VOIDmode, q, gen_rtx_ZERO_EXTRACT
                         (SImode,mem,GEN_INT(9),GEN_INT(63)));
  insn = emit_insn (pattern);
  fprintf(stderr,"PROBE399 BEGIN 503 0\n");
  seq = split_insns (pattern,insn);
  fprintf(stderr,"PROBE399 END 503 0 %d -1\n",seq!=NULL_RTX);
  if (seq)
    {
      rtx pat = GET_CODE (seq) == SEQUENCE ? PATTERN (XVECEXP(seq,0,0)) : seq;
      rtx addr = XEXP (XEXP (SET_SRC (pat),0),0);
      int correct = rtx_equal_p (addr,plus_constant (XEXP(mem,0),1));
      fprintf(stderr,"PROBE399 SPLIT_OFFSET %d\n",correct);
      print_rtl(stderr,seq);
    }
  end_sequence ();
}
