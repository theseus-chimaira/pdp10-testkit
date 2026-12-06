; G3a: actual instruction results, not just optimized word counts.
; Each labeled SETZ is an entry barrier. All immediate values are
; octal; the negative syntax denotes the encoded unsigned Y field.
.text
.entry start
.global results_v143
start:
case00: setz 0,
        movei 1,5
        addi 1,-1
        movem 1,results_v143+0
case01: setz 0,
        movei 1,7
        andi 1,-2
        movem 1,results_v143+1
case02: setz 0,
        movei 1,0
        iori 1,-1
        movem 1,results_v143+2
case03: setz 0,
        movei 1,-1
        hrlz 1,1
        movem 1,results_v143+3
case04: setz 0,
        movei 1,-1
        movn 1,1
        movem 1,results_v143+4
case05: setz 0,
        movei 1,1
        imuli 1,-1
        movem 1,results_v143+5
case06: setz 0,
        movei 1,4
        trnn 1,-2
        movei 1,7
        movem 1,results_v143+6
case07: setz 0,
        movei 1,2
        trne 1,-3
        movei 1,7
        movem 1,results_v143+7
case10: setz 0,
        move 1,[0777777777777]
        lsh 1,-42
        andi 1,-3
        movem 1,results_v143+10
case11: setz 0,
        movei 1,-1
        movei 2,1
        move 1,2
        movem 1,results_v143+11
case12: setz 0,
        movei 1,01000001
        hrlz 1,1
        movem 1,results_v143+12
case13: setz 0,
        movei 1,-01000000
        iori 1,5
        movem 1,results_v143+13
; The following words execute as SKIPA. The first MOVEI must remain
; distinct from ADDI even when the skip is encoded as data.
case14: setz 0,
        movei 1,7
        .word 0334000000000
        movei 1,1
        addi 1,2
        movem 1,results_v143+14
case15: setz 0,
        movei 1,7
        .word SKIPA 0,0
        movei 1,1
        addi 1,2
        movem 1,results_v143+15
case16: setz 0,
        movei 1,7
        0334000000000
        movei 1,1
        addi 1,2
        movem 1,results_v143+16
case17: setz 0,
        movei 1,7
        .long 0334000000000
        movei 1,1
        addi 1,2
        movem 1,results_v143+17
case20: setz 0,
        movei 1,7
        .exp 0334000000000
        movei 1,1
        addi 1,2
        movem 1,results_v143+20
case21: setz 0,
        movei 1,7
        .byte (9)0334,0,0,0
        movei 1,1
        addi 1,2
        movem 1,results_v143+21
case22: setz 0,
        movei 1,7
        .word XCT 0,skip_target
        movei 1,1
        addi 1,2
        movem 1,results_v143+22
case23: setz 0,
        movei 1,7
        SKIPA 0,0
        movei 1,1
        addi 1,2
        movem 1,results_v143+23
; Positive fold control and a signed shift count (not a Y-field
; interpretation in the optimizer's arithmetic helper).
case24: setz 0,
        movei 1,3
        addi 1,4
        movem 1,results_v143+24
case25: setz 0,
        movei 1,010
        lsh 1,-2
        movem 1,results_v143+25
case26: setz 0,
        movei 1,7
        .equ raw_skip_v143,0334000000000
        raw_skip_v143+0
        movei 1,1
        addi 1,2
        movem 1,results_v143+26
        halt
skip_target: SKIPA 0,0
.data
results_v143: .block 27
