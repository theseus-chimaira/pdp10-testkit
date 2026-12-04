 .text
 .globl memset
memset:
 move 6,1
 jumpe 3,done
 andi 2,777
loop:
 dpb 2,6
 ibp 6
 sojn 3,loop
done: popj 17,
