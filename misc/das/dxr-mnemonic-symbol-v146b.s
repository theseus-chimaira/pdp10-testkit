; Read instruction literals as data: no privileged alias is executed.
.text
.entry start
.global results_v146
start:
        .set JEN,3
        .set MOVE,7
        .set WORD,5
        .set POINTVALUE,4
        MOVE 1,[JEN 0123]
        MOVEM 1,results_v146+0
        MOVE 1,[MOVE 2,[JEN 0123]]
        HRRZ 1,1
        MOVE 1,(1)
        MOVEM 1,results_v146+1
        MOVE 1,[MOVE]
        MOVEM 1,results_v146+2
        .set MOVE,010
        MOVE 1,[MOVE]
        MOVEM 1,results_v146+3
        MOVE 1,[WORD JEN 0123]
        MOVEM 1,results_v146+4
        MOVE 1,[POINTVALUE]
        MOVEM 1,results_v146+5
        MOVE 1,[SIXBIT /JEN/]
        MOVEM 1,results_v146+6
        MOVE 1,[JCRY0 0123]
        MOVEM 1,results_v146+7
        MOVE 1,[JCRY1 0123]
        MOVEM 1,results_v146+010
        HALT
.data
results_v146: .block 011
