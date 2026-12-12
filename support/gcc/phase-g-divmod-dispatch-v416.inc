  /* Test-only dispatch: reach the registered unsigned two-result optab
     from ordinary C and let the normal optimization/reload/final passes
     allocate and emit the resulting RTL. No production source changes. */
  if (getenv ("PDP10_PHASE_G_DIVMOD_V416") && unsignedp
      && mode == SImode
      && (code == TRUNC_DIV_EXPR || code == TRUNC_MOD_EXPR))
    {
      rtx q = gen_reg_rtx (mode), r = gen_reg_rtx (mode);
      if (!expand_twoval_binop (udivmod_optab, op0, op1, q, r, 1))
        abort ();
      return rem_flag ? r : q;
    }
