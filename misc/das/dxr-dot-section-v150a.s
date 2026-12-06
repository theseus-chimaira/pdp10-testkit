; Dot stays attached to the section where it is evaluated.
.text
.entry start
.global start,results_v150
start:  MOVE 1,datum
        MOVEM 1,results_v150
        MOVE 1,datum+1
        MOVEM 1,results_v150+1
        MOVE 1,datum+2
        MOVEM 1,results_v150+2
        MOVE 1,datum+3
        MOVEM 1,results_v150+3
        MOVE 1,[.+1]
        MOVEM 1,results_v150+4
        MOVE 1,alias_word
        MOVEM 1,results_v150+5
        HALT
.data
datum:  .word .-1
        .long .-2,.-3
        POINT 9,.-4,35
.set A,.-5
alias_word: .word A
results_v150: .block 6
