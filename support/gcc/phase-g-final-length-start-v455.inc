        /* Test-only observer at the same final printer boundary as v363.
           Evaluate in explicit order; the selected alternative is
           captured after the attribute queries. */
        if (getenv ("PDP10_PHASE_G_LENGTH_V455"))
          {
            long pos = ftell (asm_out_file);
            int def = insn_default_length (insn);
            int len = get_attr_length (insn);
            int var = insn_variable_length_p (insn);
            fprintf (stderr, "START %d %d %ld %d %d %d %d\n",
                     INSN_UID (insn), insn_code_number, pos, def, len,
                     var, which_alternative);
          }
