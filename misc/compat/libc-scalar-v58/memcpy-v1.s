 .text
 .globl memcpy
memcpy:
 move 6,1
 jumpe 3,done
loop:
 ldb 4,2
 dpb 4,6
 ibp 2
 ibp 6
 sojn 3,loop
done: popj 17,
