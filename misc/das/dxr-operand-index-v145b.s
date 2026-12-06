; Literal indices must survive both object and direct DXR encoders.
; Full-word literal values prevent the unrelated small literal fold.
.text
.entry start
.global results_v145
start: setz 0,
        movei 2,1
        move 1,[012345670123](2)
        movem 1,results_v145+0
        move 1,[076543210456]
        movem 1,results_v145+1
        move 1,@[0](2)
        movem 1,results_v145+2
        move 3,[target]
        ldb 1,ptr
        movem 1,results_v145+3
        halt
.data
target: .word 076543210123
ptr:    POINT 9,target,8
results_v145: .block 4
