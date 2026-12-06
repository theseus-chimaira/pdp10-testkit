.text
.entry start
.global results_v153
.equ X,later+1
.equ Y,Z+2
.set S,tail+1
start: MOVEI 1,X
MOVEM 1,results_v153
MOVE 1,[S]
MOVEM 1,results_v153+1
MOVEI 1,Y
MOVEM 1,results_v153+2
HALT
.equ Z,7
later: .word 0
tail: .word 0
.data
results_v153: .block 3
