; semantic-expect: fail_id=0
; semantic-step-limit: 150000
; PDP-6 and KA10 ASH/ASHC result and sticky arithmetic overflow.
; DEC KA10 maintenance manual, section 4.4.1.2 and ARF signal glossary.
; Independent bit-by-bit qualification covers all 512 count encodings.
; Run with p10run --mode deposit --exec-mode step --expect fail_id=0.
.text
.globl __start
.globl fail_id
__start:
        movei 7,0d1
        movem 7,fail_id
        move 1,[0o123456765432]
        move 2,[0o000000000000]
        jfcl 10,.+1
        ash 1,0d69
        setz 3,
        jfcl 10,flag1
        jrst check1
flag1: movei 3,1
check1: came 1,[0o000000000000]
        jrst fail
        came 2,[0o000000000000]
        jrst fail
        caie 3,1
        jrst fail

        movei 7,0d2
        movem 7,fail_id
        move 1,[0o777777777777]
        move 2,[0o000000000000]
        jfcl 10,.+1
        ash 1,0d35
        setz 3,
        jfcl 10,flag2
        jrst check2
flag2: movei 3,1
check2: came 1,[0o400000000000]
        jrst fail
        came 2,[0o000000000000]
        jrst fail
        caie 3,0
        jrst fail

        movei 7,0d3
        movem 7,fail_id
        move 1,[0o777777777777]
        move 2,[0o000000000000]
        jfcl 10,.+1
        ash 1,0d36
        setz 3,
        jfcl 10,flag3
        jrst check3
flag3: movei 3,1
check3: came 1,[0o400000000000]
        jrst fail
        came 2,[0o000000000000]
        jrst fail
        caie 3,1
        jrst fail

        movei 7,0d4
        movem 7,fail_id
        move 1,[0o400000000000]
        move 2,[0o000000000000]
        jfcl 10,.+1
        ash 1,-0d256
        setz 3,
        jfcl 10,flag4
        jrst check4
flag4: movei 3,1
check4: came 1,[0o777777777777]
        jrst fail
        came 2,[0o000000000000]
        jrst fail
        caie 3,0
        jrst fail

        movei 7,0d5
        movem 7,fail_id
        move 1,[0o000000000000]
        move 2,[0o000000000000]
        jfcl 10,.+1
        ash 1,0d255
        setz 3,
        jfcl 10,flag5
        jrst check5
flag5: movei 3,1
check5: came 1,[0o000000000000]
        jrst fail
        came 2,[0o000000000000]
        jrst fail
        caie 3,0
        jrst fail

        movei 7,0d6
        movem 7,fail_id
        move 1,[0o777777777777]
        move 2,[0o777777777777]
        jfcl 10,.+1
        ashc 1,0d64
        setz 3,
        jfcl 10,flag6
        jrst check6
flag6: movei 3,1
check6: came 1,[0o774000000000]
        jrst fail
        came 2,[0o400000000000]
        jrst fail
        caie 3,0
        jrst fail

        movei 7,0d7
        movem 7,fail_id
        move 1,[0o777777777777]
        move 2,[0o777777777777]
        jfcl 10,.+1
        ashc 1,0d70
        setz 3,
        jfcl 10,flag7
        jrst check7
flag7: movei 3,1
check7: came 1,[0o400000000000]
        jrst fail
        came 2,[0o400000000000]
        jrst fail
        caie 3,0
        jrst fail

        movei 7,0d8
        movem 7,fail_id
        move 1,[0o777777777777]
        move 2,[0o777777777777]
        jfcl 10,.+1
        ashc 1,0d71
        setz 3,
        jfcl 10,flag8
        jrst check8
flag8: movei 3,1
check8: came 1,[0o400000000000]
        jrst fail
        came 2,[0o400000000000]
        jrst fail
        caie 3,1
        jrst fail

        movei 7,0d9
        movem 7,fail_id
        move 1,[0o000000000000]
        move 2,[0o000000000001]
        jfcl 10,.+1
        ashc 1,0d69
        setz 3,
        jfcl 10,flag9
        jrst check9
flag9: movei 3,1
check9: came 1,[0o200000000000]
        jrst fail
        came 2,[0o000000000000]
        jrst fail
        caie 3,0
        jrst fail

        movei 7,0d10
        movem 7,fail_id
        move 1,[0o000000000000]
        move 2,[0o000000000001]
        jfcl 10,.+1
        ashc 1,0d70
        setz 3,
        jfcl 10,flag10
        jrst check10
flag10: movei 3,1
check10: came 1,[0o000000000000]
        jrst fail
        came 2,[0o000000000000]
        jrst fail
        caie 3,1
        jrst fail

        movei 7,0d11
        movem 7,fail_id
        move 1,[0o000000000000]
        move 2,[0o400000000000]
        jfcl 10,.+1
        ashc 1,0d0
        setz 3,
        jfcl 10,flag11
        jrst check11
flag11: movei 3,1
check11: came 1,[0o000000000000]
        jrst fail
        came 2,[0o400000000000]
        jrst fail
        caie 3,0
        jrst fail

        movei 7,0d12
        movem 7,fail_id
        move 1,[0o400000000000]
        move 2,[0o400000000000]
        jfcl 10,.+1
        ashc 1,-0d256
        setz 3,
        jfcl 10,flag12
        jrst check12
flag12: movei 3,1
check12: came 1,[0o777777777777]
        jrst fail
        came 2,[0o777777777777]
        jrst fail
        caie 3,0
        jrst fail

; Preset overflow must survive a zero-count shift.
        movei 7,0d13
        movem 7,fail_id
        move 1,[0o377777777777]
        ash 1,1
        ashc 1,0
        jfcl 10,pass
        jrst fail
pass:   setzm fail_id
fail:   jrst 4,0
.data
fail_id: .word 0
