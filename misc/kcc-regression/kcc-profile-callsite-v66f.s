.text
.globl caller
.globl caller_return
.globl __cpfn
.globl __cpfx
caller:
        MOVEI 1,021
        MOVNI 2,027
        MOVEI 3,045
        MOVNI 4,057
        PUSHJ 17,target
caller_return:
        POPJ 17,
__cpfn:
        MOVEM 1,fn_entered
        MOVEM 2,site_entered
        AOS entered
        JRST clobber
__cpfx:
        MOVEM 1,fn_exited
        MOVEM 2,site_exited
        AOS exited
clobber:
        SETZ 0,
        SETO 1,
        SETO 2,
        SETO 3,
        SETO 4,
        SETO 5,
        SETO 6,
        SETO 7,
        POPJ 17,
