; KI10/KL10/KS10 executive, paging disabled: ASH/ASHC saved Trap 1.
; Use existing p10run --mode deposit --exec-mode step --expect fail_id=0.
.text
.globl __start
.globl fail_id
__start:
        movei 7,1
        movem 7,fail_id
        movei 1,1
        jfcl 17,.+1
        ash 1,0d64
        jsp 6,.+1
        tlne 6,0200
         jrst overflow1
        jrst fail
overflow1:
        jumpe 1,case2
        jrst fail
case2:
        movei 7,2
        movem 7,fail_id
        seto 1,
        seto 2,
        jfcl 17,.+1
        ashc 1,0d64
        jsp 6,.+1
        tlne 6,0200
         jrst fail
        movei 7,3
        movem 7,fail_id
        seto 1,
        seto 2,
        jfcl 17,.+1
        ashc 1,0d71
        jsp 6,.+1
        tlne 6,0200
         jrst pass
        jrst fail
pass:   setzm fail_id
fail:   jrst 4,0
.data
fail_id: .word 0
