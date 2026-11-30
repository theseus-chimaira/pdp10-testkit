; Standalone executive-mode KS10 front-end console sink.
; AC1 = unused context, AC2 = character.  Return AC1 = 0 or -1.
; Output mailbox 033: bit 0400 means character pending.  WRAPR wakes
; the front end.  Wait until the device consumes the mailbox.
        .text
        .globl p10_test_console_emit_v61e
p10_test_console_emit_v61e:
        caile 2,0177
        jrst cty_error
        jumpl 2,cty_error
        movei 3,0200000
cty_idle:
        move 4,033
        trnn 4,0400
        jrst cty_send
        sojg 3,cty_idle
        jrst cty_error
cty_send:
        tro 2,0400
        movem 2,033
        .word 0700200012000 ; WRAPR set request, wake front end
        movei 3,0200000
cty_done:
        move 4,033
        trnn 4,0400
        jrst cty_ok
        sojg 3,cty_done
cty_error:
        seto 1,
        popj 17,
cty_ok:
        setz 1,
        popj 17,
