	.text
	.globl	memmove
memmove:
	camn 1,2
	popj 17,
	jumpe 3,memmove_done

	move 7,1
	move 6,2
	move 4,1
	tlc 4,0770000
	move 5,2
	tlc 5,0770000
	rot 4,6
	rot 5,6
	caml 4,5
	jrst memmove_backward
	jrst memcpy

memmove_backward:
	move 5,3
	andi 5,3
	move 4,3
	ash 4,-2
	add 7,4
	add 6,4
	jumpe 5,memmove_end_ready
memmove_dst_end:
	ibp 7
	sojn 5,memmove_dst_end
	move 5,3
	andi 5,3
memmove_src_end:
	ibp 6
	sojn 5,memmove_src_end

memmove_end_ready:
memmove_reverse_bytes:
	; Reverse a canonical local 9-bit pointer: increase P by 9.
	; P=36 wraps to P=0 in the preceding word. No carry into S.
	add 7,[0110000,,0]
	tlne 7,0400000
	sub 7,[0440000,,1]
	add 6,[0110000,,0]
	tlne 6,0400000
	sub 6,[0440000,,1]
	ldb 4,6
	dpb 4,7
	sojn 3,memmove_reverse_bytes

memmove_done:
	popj 17,
