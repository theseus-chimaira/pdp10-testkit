; Quoted punctuation must survive the real linked and direct images.
.text
.entry start
.global results_v147
start:  move 1,[SIXBIT /A;:[]/]
        movem 1,results_v147+0
        move 1,[.WORD SIXBIT /]([,/]
        movem 1,results_v147+1
        movei 2,1
        move 1,[1,2](2)
        movem 1,results_v147+2
        ldb 1,[POINT 6,[SIXBIT /*A/],5]
        movem 1,results_v147+3
        move 1,[SIXBIT /*A/]
        movem 1,results_v147+4
        move 1,text1
        movem 1,results_v147+5
        move 1,text2
        movem 1,results_v147+6
        move 1,text3
        movem 1,results_v147+7
        move 1,text4
        movem 1,results_v147+010
        halt
.data
text1: .ascii /[123]/
text2: .ascii |A/*B|
text3: .word SIXBIT /A,B/
text4: .asciz /A:B;C/
results_v147: .block 11
