; POINT's address includes a literal with an instruction comma.
; LDB reads the nine-bit opcode from that independently stored word.
.text
.entry start
.global results_v145
start: ldb 1,ptr
        movem 1,results_v145
        halt
.data
ptr: POINT 9,[MOVE 2,3],8
results_v145: .block 1
