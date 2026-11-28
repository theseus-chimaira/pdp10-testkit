.text
.global main
main:
    move 1,[01000000]
    adjbp 1,[0331100001000]
    movem 1,positive
    move 1,[-01000000]
    adjbp 1,[0331100001000]
    movem 1,negative
    movei 1,0
    popj 17,
.data
.global positive
positive:
    .word 0
.global negative
negative:
    .word 0
