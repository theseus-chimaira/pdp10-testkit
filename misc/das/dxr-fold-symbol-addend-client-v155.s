.text
.entry start
.global results_v155
.extern anchor
start: MOVE 1,anchor+5
MOVEM 1,results_v155
MOVEI 1,anchor+3
MOVEM 1,results_v155+1
MOVE 1,anchor+3
MOVEM 1,results_v155+2
HALT
.data
results_v155: .block 3
