.text
.entry start
.global results_v154
.extern constant
start: MOVE 1,[%WORD36(constant,1)]
MOVEM 1,results_v154
MOVE 1,[%WORD36(constant,-1)]
MOVEM 1,results_v154+1
MOVE 1,[%WORD36(constant,0)]
MOVEM 1,results_v154+2
MOVE 1,wide
MOVEM 1,results_v154+3
HALT
.data
wide: .word %WORD36(constant,01000000)
results_v154: .block 4
