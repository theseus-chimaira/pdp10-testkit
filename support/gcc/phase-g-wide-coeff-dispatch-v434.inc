  /* Test-only construction of an expression that ordinary tree folding
     may combine before RTL simplification sees the separate terms. */
  if (getenv ("PDP10_PHASE_G_COEFF_V434")
      && mode == DImode && current_function_decl
      && DECL_NAME (current_function_decl))
    {
      static int active;
      const char *name = IDENTIFIER_POINTER (DECL_NAME (current_function_decl));
      if (!active && !strncmp (name, "coeff_v434_", 11))
        {
          int count = atoi (name + 11);
          rtx base, shifted, multiplied, combined, result;

          active = 1;
          base = force_reg (mode, op0);
          shifted = gen_rtx_ASHIFT (mode, base, GEN_INT (count));
          multiplied = gen_rtx_MULT (mode, base, op1);
          combined = simplify_binary_operation (PLUS, mode, shifted, multiplied);
          if (!combined)
            combined = gen_rtx_PLUS (mode, shifted, multiplied);
          fprintf (stderr, "COEFF434 %d %d\n", count, GET_CODE (combined));
          print_rtl_single (stderr, combined);
          result = force_operand (combined, target);
          active = 0;
          return result;
        }
    }
