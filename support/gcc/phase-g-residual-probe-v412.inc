/* Private host-side test of the actual generated peephole matcher.
   This fragment is inserted in recog.c only in a test compiler.
   Explicit liveness fixtures are not claims of natural C reachability. */
static rtx
v399_set (rtx dest, rtx src)
{
  return gen_rtx_SET (VOIDmode, dest, src);
}

static rtx
v399_ea (rtx addr)
{
  return gen_rtx_UNSPEC (SImode, gen_rtvec (1, addr), UNSPEC_ADDRESS);
}

static rtx
v399_branch (rtx value, rtx label)
{
  return v399_set (pc_rtx, gen_rtx_IF_THEN_ELSE (VOIDmode,
                    gen_rtx_NE (VOIDmode, value, const0_rtx),
                    gen_rtx_LABEL_REF (VOIDmode, label), pc_rtx));
}

/* Test one matcher window with an explicit live-out set.  The observer
   reports the exact generator called by the unmodified matcher.
   Keep the test sequence outside the guest function. */
/* Export the real backend templates after normal branch shortening
   on an isolated instruction chain. Each fragment has its own labels. */
static rtx v410_label;
static void
v410_print (int code, int side, rtx *patterns, int n)
{
  FILE *saved = asm_out_file;
  rtx chain[4], item;
  int i, rc, old_optimize=optimize;
  int branch=code==617 || code==619 || code==620 || code==623;
  start_sequence ();
  /* Normal function chains have an entry note before every branch. */
  emit_note (NULL, NOTE_INSN_DELETED);
  for (i=0;i<n;++i)
    chain[i]=emit_insn(copy_rtx(patterns[i]));
  if(branch)
    {
      emit_insn(v399_set(gen_rtx_REG(SImode,5),const1_rtx));
      INSN_UID(v410_label)=0;
      LABEL_NUSES(v410_label)=2;
      LABEL_PRESERVE_P(v410_label)=1;
      emit_label(v410_label);
    }
  emit_insn(gen_nop());
  init_insn_lengths();
  /* No CFG alignment heuristics apply to this isolated window. */
  optimize=0;
  compute_alignments();
  optimize=old_optimize;
  shorten_branches(get_insns());
  asm_out_file=stderr;
  fprintf(stderr,"V410 ASM BEGIN %d %d\n",code,side);
  for(i=0;i<n;++i)
    {
      const char *templ;
      item=chain[i];
      rc=recog_memoized(item);
      if(rc<0) abort();
      extract_insn(item);
      if(!constrain_operands(1)) abort();
      templ=get_insn_template(rc,item);
      if(templ && *templ)
        output_asm_insn(templ,recog_data.operand);
    }
  if(branch)
    {
      fprintf(stderr,"\tmovei 5,1\n");
      ASM_OUTPUT_INTERNAL_LABEL(stderr,"",CODE_LABEL_NUMBER(v410_label));
    }
  fprintf(stderr,"V410 ASM END %d %d\n",code,side);
  asm_out_file=saved;
  init_insn_lengths();
  PREV_INSN(v410_label)=NEXT_INSN(v410_label)=NULL_RTX;
  INSN_UID(v410_label)=0;
  end_sequence ();
}

static void
v399_window (int code, int negative, int n, rtx a, rtx b, rtx c,
             int live_reg)
{
  regset_head heads[MAX_INSNS_PER_PEEP2 + 1];
  rtx insns[3], match;
  int i, len = -1;
  insns[0] = a; insns[1] = b; insns[2] = c;
  peep2_current = 0;
  start_sequence ();
  for (i = 0; i <= MAX_INSNS_PER_PEEP2; ++i)
    {
      peep2_insn_data[i].live_before = INITIALIZE_REG_SET (heads[i]);
      peep2_insn_data[i].insn = NULL_RTX;
    }
  for (i = 0; i < n; ++i)
    {
      rtx insn = emit_insn (insns[i]);
      int rc = recog_memoized (insn);
      int valid = 0;
      if (rc >= 0)
        {
          extract_insn (insn);
          valid = constrain_operands (1);
        }
      fprintf (stderr, "PROBE399 INPUT %d %d %d %d %d\n",
               code, negative, i, rc, valid);
      peep2_insn_data[i].insn = insn;
    }
  peep2_insn_data[n].insn = PEEP2_EOB;
  if (live_reg >= 0)
    SET_REGNO_REG_SET (peep2_insn_data[n].live_before, live_reg);
  fprintf (stderr, "PROBE399 BEGIN %d %d\n", code, negative);
  match = peephole2_insns (a, peep2_insn_data[0].insn, &len);
  fprintf (stderr, "PROBE399 END %d %d %d %d\n",
           code, negative, match != NULL_RTX, len);
  if (match)
    {
      rtx out[4];
      if (!negative) v410_print(code,0,insns,n);
      int j, count = GET_CODE (match) == SEQUENCE ? XVECLEN (match,0) : 1;
      for (j = 0; j < count; ++j)
        {
          rtx item = GET_CODE (match) == SEQUENCE ? XVECEXP (match,0,j) : match;
          rtx pattern = INSN_P (item) ? PATTERN (item) : item;
          rtx insn = INSN_P (item) ? item : emit_insn (pattern);
          out[j]=pattern;
          int rc = recog_memoized (insn);
          int valid = 0;
          if (rc >= 0)
            {
              extract_insn (insn);
              valid = constrain_operands (1);
            }
          fprintf (stderr, "PROBE399 OUTPUT %d %d %d %d\n",
                   code, negative, rc, valid);
          print_rtl_single (stderr, pattern);
        }
      if (!negative) v410_print(code,1,out,count);
    }
  end_sequence ();
  for (i = 0; i <= MAX_INSNS_PER_PEEP2; ++i)
    FREE_REG_SET (peep2_insn_data[i].live_before);
}

static void
v399_probe_peepholes (void)
{
  rtx r1 = gen_rtx_REG (SImode, 1);
  rtx r2 = gen_rtx_REG (SImode, 2);
  rtx r3 = gen_rtx_REG (SImode, 3);
  rtx r4 = gen_rtx_REG (SImode, 4);
  rtx mem = gen_rtx_MEM (SImode, r4);
  rtx label = gen_label_rtx ();
  rtx q, m, x, y, z, delta, br;
  int neg, i;
  v410_label=label;
  for (neg = 0; neg < 2; ++neg)
    {
      for (i = 0; i < 2; ++i)
        {
          enum machine_mode mode = i ? HImode : QImode;
          q = gen_rtx_REG (mode, 1);
          m = gen_rtx_MEM (mode, r4);
          MEM_SCALAR_P (m) = 1;
          v399_window (496+i, neg, 2,
                       v399_set (r1, gen_rtx_ZERO_EXTEND (SImode, q)),
                       v399_set (m, q), NULL_RTX, neg ? 1 : -1);
        }
      x = GEN_INT (3); y = GEN_INT (neg ? 4 : 3);
      v399_window (597, neg, 1, v399_set (r1,
        gen_rtx_UNSPEC (SImode, gen_rtvec (2,
          gen_rtx_ASHIFT (SImode,r1,x), y),
          UNSPEC_SHIFTRT)), NULL_RTX, NULL_RTX, -1);
      v399_window (598, neg, 1, v399_set (r1,
        gen_rtx_ASHIFTRT (SImode, gen_rtx_UNSPEC (SImode,
          gen_rtvec (2,r1,x), UNSPEC_SHIFT), y)), NULL_RTX, NULL_RTX,-1);
      v399_window (599, neg, 3, v399_set (r1,mem),
        v399_set (mem,r2),v399_set (r2,r1),neg ? 1 : -1);
      v399_window (601, neg, 2, v399_set (r1,v399_ea(GEN_INT(123))),
        v399_set (gen_rtx_ZERO_EXTRACT (SImode,r1,GEN_INT(18),const0_rtx),
          v399_ea (GEN_INT (neg ? 01000000 : 456))),NULL_RTX,-1);
      v399_window (602, neg, 3, v399_set (r1,GEN_INT(123)),
        v399_set (r2,gen_rtx_ASHIFT(SImode,v399_ea(r1),GEN_INT(18))),
        v399_set (gen_rtx_ZERO_EXTRACT(SImode,r2,GEN_INT(18),GEN_INT(18)),
          v399_ea(plus_constant(r1,1))),neg ? 1 : -1);
      v399_window (604, neg, 2, v399_set (r1,
        v399_ea(plus_constant(stack_pointer_rtx,2))),
        v399_set (r2,r1),NULL_RTX,neg ? 1 : -1);
      delta = gen_rtx_PLUS (SImode,mem,const1_rtx);
      x = gen_rtx_PARALLEL (VOIDmode,gen_rtvec(2,v399_set(mem,delta),
                                           v399_set(r1,delta)));
      v399_window (612, neg, 2, x,v399_set(r2,r1),NULL_RTX,neg ? 1 : -1);
      for (i = 0; i < 3; ++i)
        {
          m = gen_rtx_MEM(SImode,r4);
          MEM_VOLATILE_P(m) = neg;
          delta = gen_rtx_PLUS(SImode,m,i==2 ? constm1_rtx : const1_rtx);
          br = v399_branch(m,label);
          if (i)
            br = gen_rtx_PARALLEL(VOIDmode,gen_rtvec(3,br,v399_set(r3,m),
                                                   gen_rtx_CLOBBER(VOIDmode, gen_rtx_SCRATCH(SImode))));
          v399_window(i==0 ? 617 : i==1 ? 619 : 620,neg,2,
                       v399_set(m,delta),br,NULL_RTX,-1);
        }
      z = gen_rtx_PLUS(SImode,r1,neg ? const1_rtx : constm1_rtx);
      v399_window(623,neg,2,v399_set(r1,z),
                   v399_set(pc_rtx,gen_rtx_LABEL_REF(VOIDmode,label)),
                   NULL_RTX,-1);
    }
}
