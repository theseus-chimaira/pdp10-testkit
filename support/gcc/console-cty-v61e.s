; Standalone executive-mode CTY sink, PDP-6, KA10, KI10.
; AC1 = unused context, AC2 = character.  Return AC1 = 0 or -1.
; The console accepts seven bits, not an arbitrary nine-bit C byte.
; Wait for actual completion, including the final character, without PI.
        .text
        .globl p10_test_console_emit_v61e
p10_test_console_emit_v61e:
        caile 2,0177
        jrst cty_error
        jumpl 2,cty_error
        cono 0120,0
        movei 3,0200000
cty_idle:
        conso 0120,0020
        jrst cty_send
        sojg 3,cty_idle
        jrst cty_error
cty_send:
        datao 0120,2
        movei 3,0200000
cty_done:
        conso 0120,0020
        jrst cty_ok
        sojg 3,cty_done
cty_error:
        seto 1,
        popj 17,
cty_ok:
        setz 1,
        popj 17,
