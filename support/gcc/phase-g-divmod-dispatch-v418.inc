  /* Test-only dispatch plus recognizer boundary checks. */
  if (getenv ("PDP10_PHASE_G_DIVMOD_V418") && unsignedp
      && mode == SImode
      && (code == TRUNC_DIV_EXPR || code == TRUNC_MOD_EXPR))
    {
      static int checked;
      rtx q = gen_reg_rtx (mode), r = gen_reg_rtx (mode);
      if (!checked)
        {
          rtx pair=gen_rtx_REG(DImode,1), num=gen_rtx_REG(SImode,3);
          rtx divisors[10];
          int i;
          checked=1;
          divisors[0]=GEN_INT(2);
          divisors[1]=GEN_INT(0777777);
          divisors[2]=GEN_INT(01000000);
          divisors[3]=GEN_INT(((HOST_WIDE_INT)1<<35)-1);
          divisors[4]=GEN_INT(0);
          divisors[5]=GEN_INT(1);
          divisors[6]=GEN_INT(((HOST_WIDE_INT)1<<35)+1);
          divisors[7]=GEN_INT(-(((HOST_WIDE_INT)1<<35)-1));
          divisors[8]=gen_rtx_REG(SImode,4);
          divisors[9]=gen_rtx_MEM(SImode,gen_rtx_REG(Pmode,4));
          for(i=0;i<10;++i)
            {
              rtx pat=gen_pdp10_udivmodsi4_positive(pair,num,divisors[i]);
              rtx insn=make_insn_raw(pat);
              int rc=recog_memoized(insn), alt=-1;
              int match=rc==CODE_FOR_pdp10_udivmodsi4_positive;
              if(match)
                {
                  extract_insn(insn);
                  if(!constrain_operands(1)) abort();
                  alt=which_alternative;
                }
              fprintf(stderr,"GUARD418 %d %d %d\\n",i,match,alt);
              if(match!=(i<4) || (match && alt!=(i>=2))) abort();
            }
        }
      if (!expand_twoval_binop (udivmod_optab, op0, op1, q, r, 1))
        abort ();
      return rem_flag ? r : q;
    }
