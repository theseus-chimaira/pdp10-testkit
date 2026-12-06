; Execute mixed literal fields, macro arguments and quoted substitution.
.text
.entry start
.global results_v148
.macro LOAD ac,v
        MOVE \ac,\v
.endm
.macro EMIT v
        .long SIXBIT /A;B/,\v
.endm
start:  LOAD 1,[SIXBIT /]/]
        movem 1,results_v148
        movei 2,1
        LOAD 1,[1,SIXBIT /A,B/](2)
        movem 1,results_v148+1
        LOAD 1,[1,SIXBIT /*A*/](2)
        movem 1,results_v148+2
.set SIXBIT,6
        MOVE 1,[MOVE 2,SIXBIT /*A*/]
        movem 1,results_v148+3
.set X,1
        LOAD 1,[X,SIXBIT /X,X/](2)
        movem 1,results_v148+4
.set X,2
        LOAD 1,[X,SIXBIT /X,X/]
        movem 1,results_v148+5
        MOVE 1,long1+1
        movem 1,results_v148+6
        MOVE 1,macro1+1
        movem 1,results_v148+7
        MOVE 1,macro1
        movem 1,results_v148+010
        HALT
.data
long1:  .long 1,SIXBIT /*A/ /* ordinary comment */
macro1:
        EMIT 0123
results_v148: .block 011
