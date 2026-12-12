        if (getenv ("PDP10_PHASE_G_LENGTH_V455"))
          fprintf (stderr, "END %d %d %ld\n", INSN_UID (insn),
                   insn_code_number, (long) ftell (asm_out_file));
