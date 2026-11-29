; Call a captured GNU closure through its ordinary C function pointer.
; AC14 is preserved in the canonical C ABI, including indirect calls.
        .text
        .globl invoke_preserved_v60r
        .extern abort,fail_id
invoke_preserved_v60r:
        push 17,014
        move 5,1
        move 014,[0123456701234]
        push 17,[7]
        push 17,[6]
        push 17,[5]
        movei 1,1
        movei 2,2
        movei 3,3
        movei 4,4
        pushj 17,(5)
        sub 17,[3,,3]
        came 014,[0123456701234]
        jrst bad_v60r
        pop 17,014
        popj 17,
bad_v60r:
        movei 1,0100
        movem 1,fail_id
        jrst abort
