; Independently name the exact instruction following each PUSHJ.
        .text
        .globl check0_v60o,check1_v60o
        .extern ret0_v60o,ret1_v60o,abort
check0_v60o:
        pushj 17,ret0_v60o
retpc0_v60o:
        came 1,[POINT 9,retpc0_v60o,35]
        jrst abort
        popj 17,
check1_v60o:
        pushj 17,ret1_v60o
retpc1_v60o:
        came 1,[POINT 9,retpc1_v60o,35]
        jrst abort
        popj 17,
