; Deep recursion fixture startup. 4096 words, rather than the
; default 512. The 1000-call test retains its original depth.
.text
.global __start
__start:
	movei 17,__p10rt_upstream_stack-1
	hrli 17,-10000
	movei 1,1
	movem 1,__test_exit
	pushj 17,main
	movem 1,__test_exit
	jrst 4,0

.bss
.global __test_exit
__test_exit:
	.block 1
__p10rt_upstream_stack:
	.block 10000
