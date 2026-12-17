"""Shared KA10 scalar, address-chain and memory-cycle guest fixtures."""


def indexed_fixture(reg):
    indexed = reg.fixture("p10perf-ka10-indexed", """
.text
.globl __start
.globl got
__start:
    movei 2,0
    move 1,value(2)
    movem 1,got
    jrst 4,0
.data
value: .word 7
got: .word 0
""")
    return indexed, ("got=7",)


def indirect_fixture(reg):
    unknown = reg.fixture("p10perf-ka10-indirect", """
.text
.globl __start
.globl got
__start:
    move 1,@ptr
    movem 1,got
    jrst 4,0
.data
ptr: .word value
value: .word 7
got: .word 0
""")
    return unknown, ("got=7",)


def chain_fixture(reg):
    chain = reg.fixture("p10perf-ka10-chain", """
.text
.globl __start
.globl got
__start:
    movei 2,0
    movei 3,value
    move 1,@ptr(2)
    movem 1,got
    jrst 4,0
.data
ptr: .word 000020000003
value: .word 7
got: .word 0
""")
    return chain, ("got=7",)


def scalar_fixture(reg):
    scalar = reg.fixture("p10perf-ka10-ma10-scalar", """
.text
.globl __start
.globl got
.globl out0
.globl out1
.globl out2
.globl out3
__start:
    movei 2,5
    move 1,value
    move 1,2
    movei 1,5
    movs 1,value
    movs 1,2
    movsi 1,5
    movn 1,value
    movn 1,2
    movni 1,5
    movm 1,negative
    movm 1,2
    movmi 1,5
    movem 1,out0
    movem 1,3
    movsm 1,out1
    movsm 1,3
    movnm 1,out2
    movnm 1,3
    movmm 1,out3
    movmm 1,3
    add 1,value
    add 1,2
    addi 1,5
    sub 1,value
    sub 1,2
    subi 1,5
    movem 1,got
    jrst 4,0
.data
value: .word 5
negative: .word 0777777777773
out0: .word 0
out1: .word 0
out2: .word 0
out3: .word 0
got: .word 0
""")
    return scalar, ("got=5", "out0=5", "out1=5000000", "out2=777777777773", "out3=5")


def pause_fixture(reg):
    paused = [
        (0o203, "moves", 5, 5, 2760),
        (0o207, "movss", 5 << 18, 5 << 18, 2760),
        (0o213, "movns", -5, -5, 2940),
        (0o217, "movms", 5, 5, 2940),
        (0o272, "addm", 3, 8, 3080),
        (0o273, "addb", 8, 8, 3080),
        (0o276, "subm", 3, -2, 3080),
        (0o277, "subb", -2, -2, 3080),
        (0o250, "exch", 5, 3, 2900),
    ]
    for base, name, result in ((0o350, "aos", 6), (0o370, "sos", 4)):
        for i, suffix in enumerate(("", "l", "e", "le", "a", "ge", "n", "g")):
            paused.append((base + i, name + suffix, result, result, 2940))
    code = [".text", ".globl __start", "__start:"]
    data = [".data", "cell: .word 0"]
    checks = []
    for op, name, ac_result, e_result, core_ns in paused:
        for fast in (False, True):
            tag = "p%03o%d" % (op, fast)
            e = "2" if fast else "cell"
            code.extend(("movei 1,3", "movei 2,5", "movem 2,cell",
                         "movei 4,0", "%s 1,%s" % (name, e),
                         "movei 4,1", "move 3," + e))
            skip = 0o350 <= op <= 0o377 and (op & 7) >= 4
            for suffix, regnum, value in (("a", 1, ac_result),
                                          ("e", 3, e_result),
                                          ("s", 4, int(not skip))):
                symbol = tag + suffix
                code.append("movem %d,%s" % (regnum, symbol))
                data.extend((".globl " + symbol, symbol + ": .word 0"))
                checks.append("%s=%o" % (symbol, value & ((1 << 36) - 1)))
    code.append("jrst 4,0")
    rmw = reg.fixture("p10perf-ka10-ma10-pause", "\n".join(code + data) + "\n")
    return rmw, tuple(checks), paused


def ibp_fixture(reg):
    source = reg.fixture("p10perf-ka10-ibp", """
.text
.globl __start
.globl pointer
.globl out
__start:
    ibp pointer
    move 1,pointer
    movem 1,out
    jrst 4,0
.data
pointer: .word 0440700001234
out: .word 0
""")
    return source, ('pointer=350700001234', 'out=350700001234')


def divzero_fixture(reg):
    source = reg.fixture("p10perf-ka10-divzero", """
.text
.globl __start
.globl got
.globl remainder
__start:
    movei 1,6
    movei 2,7
    idivi 1,0
    movem 1,got
    movem 2,remainder
    jrst 4,0
.data
got: .word 0
remainder: .word 0
""")
    return source, ('got=6', 'remainder=7')


def blt_fixture(reg):
    source = reg.fixture("p10perf-ka10-blt", """
.text
.globl __start
.globl out0
.globl out1
.globl guard
__start:
    movei 1,source
    movs 1,1
    addi 1,out0
    blt 1,out1
    jrst 4,0
.data
source: .word 0123456
    .word 0765432
out0: .word 0
out1: .word 0
guard: .word 0654321
""")
    return source, ('out0=123456', 'out1=765432', 'guard=654321')


def ibp_boundary_fixture(reg):
    source = reg.fixture("p10perf-ka10-ibp-boundary", """
.text
.globl __start
.globl pointer
.globl got
__start:
    ibp pointer
    move 4,p
    ibp 4
    movem 4,got
    jrst 4,0
.data
pointer: .word 0010700001234
p: .word 0440700000003
got: .word 0
""")
    return source, ('pointer=350700001235', 'got=350700000003')


def division_fixture(reg):
    source = reg.fixture("p10perf-ka10-division", """
.text
.globl __start
.globl quotient
.globl rem
.globl negative
.globl negrem
__start:
    movei 1,17
    idivi 1,4
    movem 1,quotient
    movem 2,rem
    movni 1,17
    idivi 1,4
    movem 1,negative
    movem 2,negrem
    jrst 4,0
.data
quotient: .word 0
rem: .word 0
negative: .word 0
negrem: .word 0
""")
    return source, ('quotient=3', 'rem=3', 'negative=777777777775', 'negrem=777777777775')


def blt_mixed_fixture(reg):
    source = reg.fixture("p10perf-ka10-blt-mixed", """
.text
.globl __start
.globl dst
.globl got
__start:
    movei 2,7
    movei 3,10
    movei 1,2
    movs 1,1
    addi 1,dst
    blt 1,dst+1
    movei 1,dst
    movs 1,1
    addi 1,4
    blt 1,5
    movem 5,got
    jrst 4,0
.data
dst: .word 0
     .word 0
got: .word 0
""")
    return source, ('dst=7', 'got=10')


BYTE_SOURCE = """
.text
.globl __start
.globl got
.globl got2
.globl packed
.globl nextword
__start:
    movei 1,101
    idpb 1,ptr
    ldb 2,ptr
    movem 2,got
    movei 1,102
    dpb 1,ptr
    ildb 3,ptr
    movem 3,got2
    ibp ptr2
    movei 1,103
    dpb 1,ptr2
    jrst 4,0
.data
ptr: .word 0440700000000+packed
ptr2: .word 0010700000000+packed
packed: .word 0
nextword: .word 0
got: .word 0
got2: .word 0
"""
BYTE_CHECKS = ('got=101', 'got2=0', 'packed=410000000000', 'nextword=414000000000')


def byte_fixture(reg):
    return reg.fixture("ka10-perf-bytes", BYTE_SOURCE), BYTE_CHECKS


BYTE_FAST_SOURCE = """
.text
.globl __start
.globl got
__start:
    move 4,p
    movei 1,101
    idpb 1,4
    ldb 2,4
    movem 2,got
    jrst 4,0
.data
p: .word 0440700000003
got: .word 0
"""
BYTE_FAST_CHECKS = ('got=101',)


def byte_fast_fixture(reg):
    return reg.fixture("ka10-perf-byte-fast", BYTE_FAST_SOURCE), BYTE_FAST_CHECKS


def shifts_fixture(reg):
    source = reg.fixture("p10perf-ka10-shifts", """
.text
.globl __start
.globl got
.globl negative
.globl rotated
__start:
    movei 1,123
    ash 1,0
    rot 1,0
    lsh 1,0
    movei 3,1
    lsh 1,-1(3)
    lsh 1,2
    lsh 1,-2
    movem 1,got
    movni 2,10
    ash 2,2
    ash 2,-2
    movem 2,negative
    movei 4,1
    rot 4,-1
    movem 4,rotated
    jrst 4,0
.data
got: .word 0
negative: .word 0
rotated: .word 0
""")
    return source, ("got=123", "negative=777777777770", "rotated=400000000000")


def shift_loop_fixture(reg):
    source = reg.fixture("p10perf-ka10-shift-loop", """
.text
.globl __start
.globl rotword
.globl product
.globl low
.globl negative
.globl zero
__start:
    movei 1,1
    rot 1,10
    movem 1,rotword
    move 1,[0252525252525]
    muli 1,3
    movem 1,product
    movem 2,low
    movni 3,7
    imuli 3,6
    movem 3,negative
    movei 4,0
    imul 4,[0252525252525]
    movem 4,zero
    jrst 4,0
.data
rotword: .word 0
product: .word 0
low: .word 0
negative: .word 0
zero: .word 0
""")
    return source, ("rotword=400", "product=1", "low=377777777777",
                    "negative=777777777726", "zero=0")


def stack_fixture(reg):
    source = reg.fixture("p10perf-ka10-stack", """
.text
.globl __start
.globl got
.globl got2
__start:
    movei 17,stack-1
    hrli 17,-020
    movei 1,7
    pushj 17,subr
    movem 2,got
    movem 1,got2
    jrst 4,0
subr:
    push 17,1
    andi 1,3
    pop 17,2
    popj 17,0
.bss
stack: .block 020
got: .block 1
got2: .block 1
""")
    return source, ("got=7", "got2=3")


def control_fixture(reg):
    source = reg.fixture("p10perf-ka10-control", """
.text
.globl __start
.globl got
.globl restored
__start:
    movei 1,1
    jffo 1,found
    jrst 4,0
found:
    movem 2,got
    movei 3,0
    jffo 3,fail
    movei 5,123
    jsa 5,subr
    movem 5,restored
    jrst 4,0
fail:
    jrst 4,0
subr: .word 0
    jra 5,(5)
.data
got: .word 0
restored: .word 0
""")
    return source, ('got=43', 'restored=123')


DIVIDE_MODES_SOURCE = """
.text
.globl __start
.globl got
.globl rem
.globl got2
.globl got3
__start:
    movei 1,17
    idivi 1,4
    movem 1,got
    movem 2,rem
    movei 3,20
    movei 4,2
    idiv 3,4
    movem 3,got2
    movei 5,0
    movei 6,22
    divi 5,3
    movem 5,got3
    jrst 4,0
.data
got: .word 0
rem: .word 0
got2: .word 0
got3: .word 0
"""
DIVIDE_MODES_CHECKS = ("got=3", "rem=3", "got2=10", "got3=6")

def divide_modes_fixture(reg):
    return reg.fixture("p10perf-ka10-divide", DIVIDE_MODES_SOURCE), DIVIDE_MODES_CHECKS


def halfword_result(op, ac, e, immediate):
    """Independent 18-bit halfword transfer oracle (DEC 2-3--2-9)."""
    mask = (1 << 18) - 1
    mode = op & 3
    src = ac if mode == 2 else immediate if mode == 1 else e
    dst = ac if mode < 2 else e
    left = not (op & 0o40)
    source_left = left != bool(op & 4)
    value = (src >> 18 if source_left else src) & mask
    fill = (op >> 3) & 3
    other = ((dst if left else dst >> 18) & mask) if fill == 0 else (
        0 if fill == 1 else mask if fill == 2 or value & (1 << 17) else 0)
    result = (value << 18 | other) if left else (other << 18 | value)
    return (result if mode != 2 else ac, result if mode >= 2 else e)


def boolean_result(op, ac, e, immediate):
    """Independent Boolean truth functions (DEC 2-18--2-23)."""
    mode = op & 3
    a, b = ac, immediate if mode == 1 else e
    values = (0, a & b, ~a & b, b, a & ~b, a, a ^ b, a | b,
              ~(a | b), ~(a ^ b), ~a, ~a | b, ~b, a | ~b, ~(a & b), -1)
    result = values[(op - 0o400) >> 2] & ((1 << 36) - 1)
    return (result if mode != 2 else ac, result if mode >= 2 else e)


def transfer_boolean_fixtures(reg):
    """Yield existing DEC halfword/Boolean matrix guests and nominal references."""
    half_names = []
    for pair in (("hll", "hrl"), ("hrr", "hlr")):
        for fill in ("", "z", "o", "e"):
            half_names.extend(name + fill for name in pair)
    bool_names = ("setz", "and", "andca", "setm", "andcm", "seta", "xor", "ior",
                  "andcb", "eqv", "setca", "orca", "setcm", "orcm", "orcb", "seto")
    for family, base, names, suffixes, oracle in (
            ("halfword", 0o500, half_names, ("", "i", "m", "s"), halfword_result),
            ("boolean", 0o400, bool_names, ("", "i", "m", "b"), boolean_result)):
        for fast in (False, True):
            # Opposite halfword signs exercise both sign-extension outcomes.
            a, b = (0o654321123456, 0o123456654321) if fast else (
                0o234567765432, 0o765432234567)
            immediate = 0o654321 if fast else 5
            code = [".text", ".globl __start", "__start:"]
            data = [".data", "aval: .word 0%o" % a,
                    "bval: .word 0%o" % b, "cell: .word 0"]
            checks, times = [], {}
            for group, name in enumerate(names):
                for mode, suffix in enumerate(suffixes):
                    op = base + 4 * group + mode
                    target = "2" if fast else "cell"
                    operand = "0%o" % immediate if mode == 1 else target
                    code.extend(("move 1,aval", "move 2,bval", "movem 2,cell",
                                 "%s%s 1,%s" % (name, suffix, operand),
                                 "move 3," + target))
                    ac_result, e_result = oracle(op, a, b, immediate)
                    for field, regnum, value in (("a", 1, ac_result), ("e", 3, e_result)):
                        symbol = "p%03o%s" % (op, field)
                        code.append("movem %d,%s" % (regnum, symbol))
                        data.extend((".globl " + symbol, symbol + ": .word 0"))
                        checks.append("%s=%o" % (symbol, value))
                    # Chapter 2 reference intervals, not a second stage model.
                    if family == "halfword":
                        preserve = group % 8 < 2
                        if preserve:
                            core = (2700, 1850, 2900, 2760) if group & 1 else (2350, 1500, 2900, 2760)
                            savings = (340, 0, 540, 540)
                        else:
                            core, savings = (2210, 1360, 2470, 2760), (340, 0, 460, 540)
                    elif group in (0, 15):
                        core, savings = (1360, 1360, 2330, 2330), (0, 0, 460, 460)
                    elif group in (5, 10):
                        core, savings = (1500, 1500, 2470, 2470), (0, 0, 460, 460)
                    elif group in (3, 12):
                        core, savings = (2210, 1360, 2760, 2760), (340, 0, 540, 540)
                    elif group in (2, 8, 11, 14):
                        core, savings = (2700, 1850, 3520, 3520), (340, 0, 540, 540)
                    else:
                        core, savings = (2350, 1500, 2900, 2900), (340, 0, 540, 540)
                    times["%03o" % op] = core[mode] - (savings[mode] if fast else 0)
            code.append("jrst 4,0")
            tag = "ka10-perf-ma10-%s-%s" % (family, "fast" if fast else "core")
            fixture = reg.fixture(tag, "\n".join(code + data) + "\n")
            yield tag, fixture, tuple(checks), times


def condition(mode, delta):
    """DEC arithmetic condition field, independent of CPU implementation."""
    return (False, delta < 0, delta == 0, delta <= 0, True,
            delta >= 0, delta != 0, delta > 0)[mode]


def compare_test_fixtures(reg):
    """Yield existing DEC compare/test matrix guests and nominal references."""
    wordmask = (1 << 36) - 1
    halfmask = (1 << 18) - 1
    suffixes = ("", "l", "e", "le", "a", "ge", "n", "g")
    for family, scenarios in (("compare", (-1, 0, 1)), ("test", (0, 1))):
        for fast in (False, True):
            target = "2" if fast else "cell"
            for scenario in scenarios:
                cases = []
                if family == "compare":
                    for base, name, a, b, delta, result, jump, operand in (
                            (0o300, "cai", 2 + scenario, 2, scenario,
                             2 + scenario, False, "2"),
                            (0o310, "cam", 2 + scenario, 2, scenario,
                             2 + scenario, False, target),
                            (0o320, "jump", scenario, 2, scenario,
                             scenario, True, None),
                            (0o330, "skip", 7, scenario, scenario,
                             scenario, False, target),
                            (0o340, "aoj", scenario - 1, 2, scenario,
                             scenario, True, None),
                            (0o360, "soj", scenario + 1, 2, scenario,
                             scenario, True, None)):
                        ns = (2530 if base == 0o310 else 2390 if base == 0o330
                              else 1680)
                        if fast and base in (0o310, 0o330):
                            ns -= 340
                        for mode, suffix in enumerate(suffixes):
                            cases.append((base + mode, name + suffix, a, b,
                                          result, condition(mode, delta), jump,
                                          operand, ns))
                    # The 36-bit addition includes carry from the right half.
                    a = {-1: (0o777776 << 18) | 5,
                         0: (0o777776 << 18) | halfmask, 1: 5}[scenario]
                    result = (a + 0o1000001) & wordmask
                    for op, name, taken in ((0o252, "aobjp", result < (1 << 35)),
                                            (0o253, "aobjn", result >= (1 << 35))):
                        cases.append((op, name, a, 2, result, taken, True, None, 1680))
                else:
                    a = 0o000006000006 if scenario else 0
                    b = 0o000004000002
                    for group, change in enumerate(("n", "z", "c", "o")):
                        for masktype, stem in enumerate(("tr", "tl", "td", "ts")):
                            mask = (2, 2 << 18, b,
                                    ((b & halfmask) << 18) | (b >> 18))[masktype]
                            result = (a, a & ~mask, a ^ mask, a | mask)[group]
                            zero = (a & mask) == 0
                            ns = 1850 if masktype < 2 else 2700 - (340 if fast else 0)
                            for mode, suffix in enumerate(("", "e", "a", "n")):
                                op = (0o600 + group * 0o20 +
                                      (masktype // 2) * 0o10 + masktype % 2 + mode * 2)
                                taken = (False, zero, True, not zero)[mode]
                                cases.append((op, stem + change + suffix, a, b,
                                              result, taken, False,
                                              "2" if masktype < 2 else target, ns))
                code = [".text", ".globl __start", "__start:"]
                data = [".data", "cell: .word 0"]
                checks, times = [], {}
                for op, name, a, b, result, taken, jump, operand, ns in cases:
                    tag = "p%03o" % op
                    code.extend(("move 1," + tag + "in", "move 2," + tag + "mask",
                                 "movem 2,cell", "movei 4,0",
                                 "%s 1,%s" % (name, tag + "done" if jump else operand),
                                 "movei 4,1", tag + "done:"))
                    data.extend((tag + "in: .word 0%o" % (a & wordmask),
                                 tag + "mask: .word 0%o" % (b & wordmask)))
                    for field, regnum, value in (("a", 1, result), ("s", 4, int(not taken))):
                        symbol = tag + field
                        code.append("movem %d,%s" % (regnum, symbol))
                        data.extend((".globl " + symbol, symbol + ": .word 0"))
                        checks.append("%s=%o" % (symbol, value & wordmask))
                    times["%03o" % op] = ns
                code.append("jrst 4,0")
                tag = "ka10-perf-ma10-%s-%s-%d" % (family, "fast" if fast else "core", scenario)
                fixture = reg.fixture(tag, "\n".join(code + data) + "\n")
                yield tag, fixture, tuple(checks), times


FLOAT_SOURCE = """
.text
.globl __start
.globl sum
.globl diff
.globl round
.globl product
.globl quotient
.globl scaled
.globl immediate
__start:
    move 1,one
    fad 1,quarter
    movem 1,sum
    fsb 1,one
    movem 1,diff
    move 1,one
    fadr 1,tiny
    movem 1,round
    move 1,onehalf
    fmp 1,onehalf
    movem 1,product
    move 1,onehalf
    fdv 1,one
    movem 1,quotient
    movei 1,1
    fsc 1,233
    movem 1,scaled
    move 1,one
    fadri 1,200400
    movem 1,immediate
    jrst 4,0
.data
one: .word 0201400000000
quarter: .word 0177400000000
tiny: .word 0146400000000
onehalf: .word 0201600000000
sum: .word 0
diff: .word 0
round: .word 0
product: .word 0
quotient: .word 0
scaled: .word 0
immediate: .word 0
"""
FLOAT_CHECKS = ('sum=201500000000', 'diff=177400000000', 'round=201400000001', 'product=202440000000', 'quotient=201600000000', 'scaled=201400000000', 'immediate=201600000000')

def float_fixture(reg):
    return reg.fixture("ka10-perf-float", FLOAT_SOURCE), FLOAT_CHECKS


FLOAT_EXCEPTION_SOURCE = """
.text
.globl __start
.globl got
.globl got2
.globl got3
__start:
    move 1,one
    fmpr 1,one
    movem 1,got
    move 1,onehalf
    fsbr 1,one
    movem 1,got2
    move 1,one
    fdv 1,zero
    movem 1,got3
    jrst 4,0
.data
one: .word 0201400000000
onehalf: .word 0201600000000
zero: .word 0
got: .word 0
got2: .word 0
got3: .word 0
"""
FLOAT_EXCEPTION_CHECKS = ('got=201400000000', 'got2=200400000000', 'got3=201400000000')

def float_exception_fixture(reg):
    return reg.fixture("ka10-perf-float-unpriced", FLOAT_EXCEPTION_SOURCE), FLOAT_EXCEPTION_CHECKS


def float_round_fixture(reg):
    """FADR on both signs at quarter, half and three-quarter ULP."""
    src = reg.fixture("p10perf-ka10-float-round", """
.text
.globl __start
__start:
    move 1,pos0a
    fadr 1,pos0b
    movem 1,pos0
    move 1,pos1a
    fadr 1,pos1b
    movem 1,pos1
    move 1,pos2a
    fadr 1,pos2b
    movem 1,pos2
    move 1,neg0a
    fadr 1,neg0b
    movem 1,neg0
    move 1,neg1a
    fadr 1,neg1b
    movem 1,neg1
    move 1,neg2a
    fadr 1,neg2b
    movem 1,neg2
    jrst 4,0
.data
pos0a: .word 0201400000000
pos0b: .word 0145400000000
.globl pos0
pos0: .word 0
pos1a: .word 0201400000000
pos1b: .word 0146400000000
.globl pos1
pos1: .word 0
pos2a: .word 0201400000000
pos2b: .word 0146600000000
.globl pos2
pos2: .word 0
neg0a: .word 0576400000000
neg0b: .word 0632400000000
.globl neg0
neg0: .word 0
neg1a: .word 0576400000000
neg1b: .word 0631400000000
.globl neg1
neg1: .word 0
neg2a: .word 0576400000000
neg2b: .word 0631200000000
.globl neg2
neg2: .word 0
""")
    return src, ('pos0=201400000000', 'pos1=201400000001', 'pos2=201400000001', 'neg0=576400000000', 'neg1=576377777777', 'neg2=576377777777')


def float_mode_fixtures(reg):
    """Check all ordinary floating result destinations with exact operands.

    1.5 and 0.5 have exactly representable results in each operation;
    rounding must not alter any of these values. The long forms are
    intentionally excluded because their AC+1 result is distinct.
    """
    a, b = 0o201600000000, 0o200400000000
    for fast in (False, True):
        code = [".text", ".globl __start", "__start:"]
        data = [".data", "aval: .word 0%o" % a,
                "bval: .word 0%o" % b, "cell: .word 0"]
        checks, opcodes = [], []
        for base, mnemonic, result in (
                (0o140, "fad", 0o202400000000),
                (0o150, "fsb", 0o201400000000),
                (0o160, "fmp", 0o200600000000),
                (0o170, "fdv", 0o202600000000)):
            for mode, suffix in ((0, ""), (2, "m"), (3, "b"),
                                 (4, "r"), (5, "ri"), (6, "rm"), (7, "rb")):
                op = base + mode
                target = "2" if fast else "cell"
                operand = "200400" if mode == 5 else target
                code.extend(("move 1,aval", "move 2,bval", "movem 2,cell",
                             "%s%s 1,%s" % (mnemonic, suffix, operand),
                             "move 3," + target))
                ac_result = a if mode in (2, 6) else result
                e_result = result if mode in (2, 3, 6, 7) else b
                for field, ac, value in (("a", 1, ac_result), ("e", 3, e_result)):
                    symbol = "p%03o%s" % (op, field)
                    code.append("movem %d,%s" % (ac, symbol))
                    data.extend((".globl " + symbol, symbol + ": .word 0"))
                    checks.append("%s=%o" % (symbol, value))
                opcodes.append("%03o" % op)
        code.append("jrst 4,0")
        name = "ka10-float-modes-" + ("fast" if fast else "core")
        yield name, reg.fixture(name, "\n".join(code + data) + "\n"), tuple(checks), opcodes


def long_float_fixtures(reg):
    """KA10 SRM (May 1968), section 2.6, exact long/legacy witnesses.

    The low word has a positive exponent field, unlike a PDP-6
    fraction continuation. FDVL is a quotient/remainder operation.
    """
    one = 0o201400000000
    half = 0o200400000000
    small = 0o146400000000
    mask = (1 << 36) - 1
    seed = 0o123456701234
    cases = (
        # mnemonic, AC, AC+1, E, expected AC, AC+1, E
        ("fadl", one, seed, small, one, small, small),
        ("fsbl", one, seed, half, half, 0, half),
        ("fmpl", one, seed, half, half, 0, half),
        ("fdvl", one, 0, half, 0o202400000000, 0, half),
        ("ufa", one, seed, one, one, 0o202400000000, one),
        ("dfn", one, seed, 0, (-one) & mask, seed, 0),
    )
    yield from long_float_case_fixtures(reg, "ka10-long-float", cases)


def long_float_case_fixtures(reg, prefix, cases):
    for fast in (False, True):
        code = [".text", ".globl __start", "__start:"]
        data = [".data", "cell: .word 0"]
        checks = []
        for i, (op, a, lo, e, high, low, result_e) in enumerate(cases):
            tag = "p%d" % i
            target = "3" if fast else "cell"
            for field, value in (("x", a), ("y", lo), ("z", e)):
                data.append("%s%s: .word 0%o" % (tag, field, value))
            code.extend(("move 1," + tag + "x", "move 2," + tag + "y",
                         "move 3," + tag + "z", "movem 3,cell",
                         "%s 1,%s" % (op, target), "move 3," + target))
            for field, ac, value in (("a", 1, high), ("b", 2, low),
                                     ("e", 3, result_e)):
                symbol = tag + field
                code.append("movem %d,%s" % (ac, symbol))
                data.extend((".globl " + symbol, symbol + ": .word 0"))
                checks.append("%s=%o" % (symbol, value))
        code.append("jrst 4,0")
        name = prefix + "-" + ("fast" if fast else "core")
        yield name, reg.fixture(name, "\n".join(code + data) + "\n"), tuple(checks), [{"fadl": "141", "fsbl": "151", "fmpl": "161",
            "fdvl": "171", "ufa": "130", "dfn": "131"}[case[0]] for case in cases]



def long_float_fraction_fixtures(reg):
    """DEC-10-HGAA-D section 2.6: nonzero low fraction and remainder."""
    one = 0o201400000000
    three = 0o202600000000
    unit = 1 << 27
    lowmask = unit - 1
    mask = (1 << 36) - 1
    seed = 0o123456701234
    # DFN complements the 63-bit sign/exponent/fraction string;
    # the nine high bits of E are preserved.
    e = 0o546400000003
    neg = -((one << 27) | (e & lowmask))
    neg_high = (neg >> 27) & mask
    neg_e = (e & ~lowmask) | (neg & lowmask)
    # 1/3: quotient exponent -1 (biased 127), truncated fraction.
    # Remainder exponent 129-27=102, fraction 1/4.
    q = (127 << 27) | ((2 * unit) // 3)
    r = (102 << 27) | (unit // 4)
    # (1+2**-26)**2 has high part 1+2**-25 and low 2**-52.
    cases = (
        ("fdvl", one, 0, three, q, r, three),
        ("dfn", one, seed, e, neg_high, seed, neg_e),
        ("fmpl", one + 1, seed, one + 1, one + 2,
         (102 << 27) | 2, one + 1),
    )
    yield from long_float_case_fixtures(reg, "ka10-long-fraction", cases)


def long_float_signed_fixtures(reg):
    """Signed long results, negative half normalization, FDVL remainder.

    NR NORMAL (DEC-10-HMBB-D, NRNL) tests AR9-35 only. A negative
    half in AR is normalized even if the low fraction is nonzero.
    """
    base = 1 << 27
    mask = (1 << 36) - 1
    one = 0o201400000000
    small = 0o146400000000
    three = 0o202600000000
    seed = 0o123456701234

    def neg(word):
        return (-word) & mask

    cases = (
        ("fadl", neg(one), seed, neg(small), neg(one+1), small, neg(small)),
        ("fadl", neg(one), seed, small, neg(one), small, small),
        ("fsbl", one, seed, small, 0o200777777777, 0, small),
        ("fsbl", neg(one), seed, small, neg(one+1), small, small),
        ("fmpl", neg(one+1), seed, one+1, neg(one+3),
         (102 << 27) | (base-2), one+1),
        ("fmpl", neg(one+1), seed, neg(one+1), one+2,
         (102 << 27) | 2, neg(one+1)),
        ("fadl", one, seed, neg(one), 0, 0, neg(one)),
        ("fmpl", one, seed, 0, 0, 0, 0),
        ("fdvl", one, 0, neg(three), neg(0o177525252525),
         0o146200000000, neg(three)),
        ("fdvl", neg(one), 0, three, neg(0o177525252525),
         neg(0o146200000000), three),
        ("fdvl", one, base//2, one, one, 0o147200000000, one),
        ("fdvl", one, seed, 0, one, seed, 0),
    )
    yield from long_float_case_fixtures(reg, "ka10-long-signed", cases)


def floating_flag_fixtures(reg):
    """Observe architectural flags through JSP and JFCL, not internal RTL state."""
    # Test each exception in a fresh guest so sticky FXU/DCK cannot
    # contaminate another case. Mask only the four floating exception flags.
    cases = (
        ("exact", "fmp", 0o201400000000, 0o200400000000, 0),
        ("overflow", "fmp", 0o377400000000, 0o202400000000, 0o440000),
        ("underflow", "fmp", 0o000400000000, 0o200400000000, 0o440100),
        ("divide-zero", "fdv", 0o201400000000, 0, 0o440040),
    )
    for name, op, a, b, flags in cases:
        tag = "ka10-float-flags-" + name
        code = [
            ".text", ".globl __start", "__start:",
            "move 1,aval", "%s 1,bval" % op,
            "jsp 10,snapshot", "snapshot:", "hlrz 2,10",
            "andi 2,440140", "movem 2,before",
            "movei 3,0", "jfcl 1,taken", "jrst checked",
            "taken:", "movei 3,1", "checked:", "movem 3,branch",
            "jsp 10,after_snap", "after_snap:", "hlrz 2,10",
            "andi 2,440140", "movem 2,after",
            "movei 3,0", "jfcl 1,again_taken", "jrst done",
            "again_taken:", "movei 3,1", "done:", "movem 3,again",
            "jrst 4,0", ".data", "aval: .word 0%o" % a,
            "bval: .word 0%o" % b,
        ]
        for symbol in ("before", "after", "branch", "again"):
            code.extend((".globl "+symbol, symbol+": .word 0"))
        checks = ("before=%o" % flags, "after=%o" % (flags & ~0o040000),
                  "branch=%o" % bool(flags & 0o040000), "again=0")
        yield tag, reg.fixture(tag, "\n".join(code)+"\n"), checks


def jrstf_jfcl_fixtures(reg):
    """All arithmetic flag patterns and all JFCL masks.

    JRSTF takes its saved flags from the final effective-address
    calculation. Use an index word containing only arithmetic
    flags and a PC, never privilege or interrupt state.
    """
    for initial in range(16):
        name = "ka10-jrstf-jfcl-%02o" % initial
        code = [".text", ".globl __start", "__start:"]
        data = [".data"]
        checks = []
        # Include FXU/DCK, which must not be changed by JFCL.
        sticky = 0o140 if initial & 1 else 0
        flags = (initial << 14) | sticky
        for mask in range(16):
            tag = "p%02o" % mask
            dest = tag + "_restored"
            code.extend(("hrli 10,%o" % flags, "hrri 10," + dest,
                         "jrst 2,0(10)", dest + ":",
                         "jsp 11," + tag + "_before",
                         tag + "_before:", "hlrz 2,11",
                         "andi 2,740140", "movem 2," + tag + "a",
                         "movei 3,0", "jfcl %o,%s_taken" % (mask, tag),
                         "jrst " + tag + "_checked",
                         tag + "_taken:", "movei 3,1",
                         tag + "_checked:", "movem 3," + tag + "b",
                         "jsp 11," + tag + "_after",
                         tag + "_after:", "hlrz 2,11",
                         "andi 2,740140", "movem 2," + tag + "c",
                         "movei 3,0", "jfcl %o,%s_again" % (mask, tag),
                         "jrst " + tag + "_done",
                         tag + "_again:", "movei 3,1",
                         tag + "_done:", "movem 3," + tag + "d"))
            for suffix, value in (("a", flags), ("b", bool(initial & mask)),
                                  ("c", flags & ~(mask << 14)), ("d", 0)):
                symbol = tag + suffix
                data.extend((".globl " + symbol, symbol + ": .word 0"))
                checks.append("%s=%o" % (symbol, value))
        code.append("jrst 4,0")
        yield name, reg.fixture(name, "\n".join(code + data) + "\n"), tuple(checks)


def stack_alarm_fixtures(reg):
    """Check PDL count wrap, storage, and the sticky APR alarm."""
    for overflow in (False, True):
        for op in ("push", "pushj", "pop", "popj"):
            push = op in ("push", "pushj")
            name = "ka10-stack-alarm-%s-%s" % (op, "wrap" if overflow else "normal")
            initial = (0o777777 if overflow else 0o777776) if push else (0 if overflow else 0o777777)
            final = (initial + (1 if push else -1)) & 0o777777
            code = [".text", ".globl __start", "__start:",
                    "cono 0,400000", "coni 0,status", "move 4,status",
                    "andi 4,200000", "movem 4,initial_flag",
                    "hrli 17,%o" % initial,
                    "hrri 17," + ("cell-1" if push else "cell"),
                    "movei 1,123", "movei 2,0"]
            if op == "push":
                code.extend(("push 17,1", "move 2,cell"))
            elif op == "pushj":
                code.extend(("pushj 17,subr", "return:",
                             "jrst failed", "subr:", "hrrz 2,cell",
                             "subi 2,return", "addi 2,123"))
            elif op == "pop":
                code.append("pop 17,2")
            else:
                code.extend(("movei 1,landed", "movem 1,cell",
                             "popj 17,0", "jrst failed", "landed:",
                             "movei 2,123"))
            code.extend(("movem 2,value", "hlrz 4,17", "movem 4,count",
                         "hrrz 4,17", "subi 4,cell", "movem 4,address_delta",
                         "coni 0,status", "move 4,status", "andi 4,200000",
                         "movem 4,alarm",
                         # A benign instruction must leave the alarm set.
                         "movei 4,0", "coni 0,status", "move 4,status",
                         "andi 4,200000", "movem 4,sticky",
                         "cono 0,400000", "coni 0,status", "move 4,status",
                         "andi 4,200000", "movem 4,cleared",
                         "jrst 4,0", "failed: jrst 4,0",
                         ".data", "cell: .word 0123", "status: .word 0"))
            expected = (("initial_flag", 0), ("value", 0o123),
                        ("count", final),
                        ("address_delta", 0 if push else (1 << 36)-1),
                        ("alarm", 0o200000 if overflow else 0),
                        ("sticky", 0o200000 if overflow else 0), ("cleared", 0))
            for symbol, value in expected:
                code.extend((".globl "+symbol, symbol+": .word 0"))
            yield name, reg.fixture(name, "\n".join(code)+"\n"), tuple("%s=%o" % item for item in expected)


def stack_carry_fixtures(reg):
    """KA10 adds/subtracts 1,,1 as a full word (AD carry out).

    Cross the right-half address boundary at fast AC0. The alarm
    follows the full carry/borrow, not just the resulting left half.
    """
    limit = 1 << 36
    half = 1 << 18
    for op in ("push", "pushj", "pop", "popj"):
        push = op in ("push", "pushj")
        tag = "ka10-stack-carry-" + op
        code = [".text", ".globl __start", "__start:"]
        data = [".data", "status: .word 0"]
        checks = []
        counts = (0o777775, 0o777776, 0o777777) if push else (2, 1, 0)
        for i, count in enumerate(counts):
            name = "p%d" % i
            old = count * half + (half - 1 if push else 0)
            raw = old + (half+1 if push else -(half+1))
            code.extend(("cono 0,400000", "move 17,"+name+"x",
                         "movei 1,123"))
            data.append(name+"x: .word 0%o" % old)
            if op == "push":
                code.extend(("push 17,1", "move 2,0"))
            elif op == "pushj":
                code.extend(("pushj 17,"+name+"sub", name+"ret:",
                             "jrst 4,0", name+"sub:", "hrrz 2,0",
                             "subi 2,"+name+"ret", "addi 2,123"))
            elif op == "pop":
                code.extend(("movei 0,123", "pop 17,2"))
            else:
                code.extend(("movei 0,"+name+"ret", "popj 17,0",
                             "jrst 4,0", name+"ret:", "movei 2,123"))
            code.extend(("movem 17,"+name+"p", "movem 2,"+name+"v",
                         "coni 0,status", "move 4,status", "andi 4,200000",
                         "movem 4,"+name+"f"))
            for field, value in (("p", raw % limit), ("v", 0o123),
                                 ("f", 0o200000 if not 0 <= raw < limit else 0)):
                symbol = name+field
                data.extend((".globl "+symbol, symbol+": .word 0"))
                checks.append("%s=%o" % (symbol, value))
        code.append("jrst 4,0")
        yield tag, reg.fixture(tag, "\n".join(code+data)+"\n"), tuple(checks)


def pi_control_fixture(reg):
    """PI control/status, without a pending interrupt request."""
    # CONO PI: clear system, enable/disable channel mask, PI on/off.
    # CONI PI: low seven bits are enabled channels, bit 7 is PI active.
    cases = (
        (0o10000, 0),
        (0o02125, 0o125),
        (0o00200, 0o325),
        (0o01101, 0o224),
        (0o02042, 0o266),
        (0o00400, 0o066),
        (0o00200, 0o266),
        (0o10000, 0),
    )
    code = [".text", ".globl __start", "__start:"]
    data = [".data", "status: .word 0"]
    checks = []
    for i, (control, expected) in enumerate(cases):
        symbol = "status%d" % i
        code.extend(("cono 4,%o" % control, "coni 4,status",
                     "move 1,status", "andi 1,377", "movem 1," + symbol))
        data.extend((".globl " + symbol, symbol + ": .word 0"))
        checks.append("%s=%o" % (symbol, expected))
    code.append("jrst 4,0")
    return reg.fixture("ka10-pi-control", "\n".join(code + data)+"\n"), tuple(checks)


def pi_dispatch_fixture(reg):
    """Request PI channel 1; its vector JSR saves the interrupted PC."""
    src = reg.fixture("ka10-pi-dispatch", """
.text
.globl __start
.globl got
.globl resumed
__start:
    cono 4,10000
    move 1,vector
    movem 1,42
    cono 4,2100
    cono 4,200
    cono 4,4100
    movei 2,456
    movem 2,resumed
    jrst 4,0
vector: jsr handler
handler: .word 0
    movei 1,123
    movem 1,got
    jrst 10,@handler
.data
got: .word 0
resumed: .word 0
""")
    return src, ("got=123", "resumed=456")


def pi_channel_fixtures(reg):
    """Check all seven JSR vector addresses, held level and exact resume."""
    for channel in range(1, 8):
        mask = 1 << (7 - channel)
        name = "ka10-pi-channel-%d" % channel
        source = reg.fixture(name, """
.text
.globl __start
.globl got
.globl resumed
.globl saved_delta
.globl held
.globl after
__start:
    cono 4,10000
    move 1,vector
    movem 1,%o
    cono 4,%o
    cono 4,200
    cono 4,%o
interrupted:
    aos 0,resumed
    coni 4,after
    move 1,after
    andi 1,77777
    movem 1,after
    jrst 4,0
vector: jsr handler
handler: .word 0
    hrrz 1,handler
    subi 1,interrupted
    movem 1,saved_delta
    coni 4,held
    move 1,held
    andi 1,77777
    movem 1,held
    aos 0,got
    jrst 10,@handler
.data
got: .word 0
resumed: .word 0
saved_delta: .word -1
held: .word 0
after: .word 0
""" % (0o40 + 2 * channel, 0o2000 | mask, 0o4000 | mask))
        checks = ("got=1", "resumed=1", "saved_delta=0",
                  "held=%o" % ((mask << 8) | 0o200 | mask),
                  "after=%o" % (0o200 | mask))
        yield name, source, checks, channel


def pi_priority_fixtures(reg):
    """Simultaneous requests and nested higher/lower priority requests.

    Record the order of entry/continuation, saved PC and held mask
    using guest instructions. No internal-state oracle is required.
    """
    for nested in (False, True):
        channels = (1, 4, 7) if nested else tuple(range(1, 8))
        masks = {ch: 1 << (7 - ch) for ch in channels}
        enabled = sum(masks.values())
        name = "ka10-pi-" + ("nested" if nested else "simultaneous")
        code = [".text", ".globl __start", "__start:", "cono 4,10000"]
        data = [".data", "serial: .word 0", "status: .word 0"]
        checks = []

        def result(symbol, value):
            data.extend((".globl " + symbol, symbol + ": .word 0"))
            checks.append("%s=%o" % (symbol, value))

        def sequence(symbol, value):
            code.extend(("aos 1,serial", "movem 1," + symbol))
            result(symbol, value)

        def held(symbol, mask):
            code.extend(("coni 4,status", "move 1,status",
                         "andi 1,77777", "movem 1," + symbol))
            result(symbol, (mask << 8) | 0o200 | enabled)

        for ch in channels:
            code.extend(("move 1,vector%d" % ch, "movem 1,%o" % (0o40 + 2 * ch)))
        code.extend(("cono 4,%o" % (0o2000 | enabled), "cono 4,200",
                     "cono 4,%o" % (0o4000 | (masks[4] if nested else enabled)),
                     "interrupted:"))
        sequence("main_resume", 5 if nested else 8)
        held("main_held", 0)
        code.append("jrst 4,0")
        for ch in channels:
            code.extend(("vector%d: jsr handler%d" % (ch, ch),
                         "handler%d: .word 0" % ch))
            order = {4: 1, 1: 2, 7: 4}[ch] if nested else ch
            sequence("order%d" % ch, order)
            holdmask = masks[ch] | (masks[4] if nested and ch == 1 else 0)
            held("held%d" % ch, holdmask)
            resume = "outer_resume" if nested and ch == 1 else "interrupted"
            code.extend(("hrrz 1,handler%d" % ch, "subi 1," + resume,
                         "movem 1,saved%d" % ch))
            result("saved%d" % ch, 0)
            if nested and ch == 4:
                # A higher and a lower request arrive while channel 4
                # is held. Only channel 1 may preempt it.
                code.extend(("cono 4,%o" % (0o4000 | masks[1] | masks[7]),
                             "outer_resume:"))
                sequence("outer_order", 3)
                held("outer_held", masks[4])
            code.append("jrst 10,@handler%d" % ch)
        yield name, reg.fixture(name, "\n".join(code + data) + "\n"), tuple(checks), ((4, 1, 7) if nested else channels)


def cpa_interrupt_fixtures(reg):
    """PDL, arithmetic and floating overflow routed through APR to PI."""
    for name, channel, control, cause, flag, clear in (
            ("pdl", 3, 0, ("hrli 17,777777", "hrri 17,cell-1",
                           "push 17,1"), 0o200000, 0o400000),
            ("arithmetic", 2, 0o20, ("move 1,maxint", "addi 1,1"),
             0o10, 0o50),
            ("floating", 6, 0o200, ("move 1,maxfloat", "fmp 1,two"),
             0o100, 0o500),
            ("nxm-read", 5, 0, ("move 1,40000",), 0o10000, 0o10000),
            ("nxm-write", 5, 0, ("movei 1,123", "movem 1,40000"),
             0o10000, 0o10000)):
        mask = 1 << (7-channel)
        tag = "ka10-cpa-pi-" + name
        code = [".text", ".globl __start", "__start:", "cono 4,10000",
                "move 1,vector", "movem 1,%o" % (0o40+2*channel),
                "cono 4,%o" % (0o2000|mask), "cono 4,200",
                "cono 0,%o" % (control|channel)]
        code.extend(cause)
        code.extend(("interrupted:", "aos 0,resumed", "coni 0,status",
                     "move 1,status", "andi 1,%o" % flag,
                     "movem 1,after", "coni 4,status", "move 1,status",
                     "andi 1,77777", "movem 1,after_pi", "jrst 4,0",
                     "vector: jsr handler", "handler: .word 0",
                     "coni 0,status", "move 1,status", "andi 1,%o" % flag,
                     "movem 1,alarm", "coni 4,status", "move 1,status",
                     "andi 1,77777", "movem 1,held",
                     "hrrz 1,handler", "subi 1,interrupted",
                     "movem 1,saved_delta", "aos 0,got",
                     "cono 0,%o" % (clear|channel), "jrst 10,@handler",
                     ".data", "status: .word 0", "cell: .word 0",
                     "maxint: .word 0377777777777",
                     "maxfloat: .word 0377400000000",
                     "two: .word 0202400000000"))
        expected = (("got", 1), ("resumed", 1), ("alarm", flag),
                    ("after", 0), ("held", (mask<<8)|0o200|mask),
                    ("after_pi", 0o200|mask), ("saved_delta", 0))
        for symbol, value in expected:
            code.extend((".globl "+symbol, symbol+": .word 0"))
        yield tag, reg.fixture(tag, "\n".join(code)+"\n"), tuple(
            "%s=%o" % item for item in expected), channel


def cpa_nxm_operand_fixture(reg):
    """Real 16K core: read restart, absent write and sticky APR flag."""
    source = reg.fixture("ka10-cpa-nxm-operand", """
.text
.globl __start
__start:
    cono 0,10000
    movei 1,123
    movem 1,37777
    move 2,37777
    movem 2,valid
    coni 0,status
    move 3,status
    andi 3,10000
    movem 3,before
    movei 2,456
    move 2,40000
    movem 2,read_value
    coni 0,status
    move 3,status
    andi 3,10000
    movem 3,read_alarm
    move 2,37777
    movem 2,guard
    coni 0,status
    move 3,status
    andi 3,10000
    movem 3,sticky
    cono 0,10000
    coni 0,status
    move 3,status
    andi 3,10000
    movem 3,cleared
    movei 1,777
    movem 1,40000
    coni 0,status
    move 3,status
    andi 3,10000
    movem 3,write_alarm
    move 2,37777
    movem 2,write_guard
    cono 0,10000
    coni 0,status
    move 3,status
    andi 3,10000
    movem 3,final_flag
    jrst 4,0
.data
status: .word 0
.globl valid,before,read_value,read_alarm,guard,sticky,cleared
.globl write_alarm,write_guard,final_flag
valid: .word 0
before: .word 0
read_value: .word -1
read_alarm: .word 0
guard: .word 0
sticky: .word 0
cleared: .word -1
write_alarm: .word 0
write_guard: .word 0
final_flag: .word -1
""")
    return source, ("valid=123", "before=0", "read_value=0", "read_alarm=10000",
                    "guard=123", "sticky=10000", "cleared=0", "write_alarm=10000",
                    "write_guard=123", "final_flag=0")


def cpa_clock_fixture(reg):
    """Wait for a real clock flag with IRQ disabled; then enable and dismiss."""
    source = reg.fixture("ka10-cpa-clock", """
.text
.globl __start
.globl got
.globl resumed
.globl before
.globl alarm
.globl after
.globl after_flag
.globl saved_delta
.globl held
.globl after_pi
__start:
    cono 4,10000
    move 1,vector
    movem 1,50
    cono 4,2010
    cono 4,200
    cono 0,5004
wait_tick:
    coni 0,status
    move 1,status
    andi 1,3000
    jumpe 1,wait_tick
    movem 1,before
    cono 0,2004
interrupted:
    aos 0,resumed
    coni 0,status
    move 1,status
    andi 1,3000
    movem 1,after_flag
    andi 1,2000
    movem 1,after
    coni 4,status
    move 1,status
    andi 1,77777
    movem 1,after_pi
    jrst 4,0
vector: jsr handler
handler: .word 0
    coni 0,status
    move 1,status
    andi 1,3000
    movem 1,alarm
    coni 4,status
    move 1,status
    andi 1,77777
    movem 1,held
    hrrz 1,handler
    subi 1,interrupted
    movem 1,saved_delta
    aos 0,got
    cono 0,5004
    jrst 10,@handler
.data
status: .word 0
got: .word 0
resumed: .word 0
before: .word 0
alarm: .word 0
after: .word 0
after_flag: .word 0
saved_delta: .word -1
held: .word 0
after_pi: .word 0
""")
    return source, ("got=1", "resumed=1", "before=1000", "alarm=3000",
                    "after=0", "saved_delta=0", "held=4210", "after_pi=210")


def protection_fixtures(reg):
    """Lower segment protection, actual user-mode access, APR interrupt."""
    for write in (False, True):
        name = "ka10-protection-" + ("write" if write else "read")
        source = reg.fixture(name, """
.text
.globl __start
.globl alarm
.globl userflag
.globl handlerflag
.globl saved_delta
.globl after
.globl got
__start:
    cono 4,10000
    move 1,vector
    movem 1,46
    cono 4,2020
    cono 4,200
    cono 0,3
    datao 0,protection
    jrst 1,user
user:
    jsp 10,user_pc
user_pc:
    hlrz 2,10
    andi 2,10000
    movem 2,userflag
    movei 1,123
    %s
interrupted:
    jrst interrupted
vector: jsr handler
handler: .word 0
    coni 0,status
    move 1,status
    andi 1,20000
    movem 1,alarm
    jsp 10,executive
executive:
    hlrz 2,10
    andi 2,10000
    movem 2,handlerflag
    hrrz 1,handler
    subi 1,interrupted
    movem 1,saved_delta
    cono 0,20003
    coni 0,status
    move 1,status
    andi 1,20000
    movem 1,after
    jrst 10,done
done:
    movei 1,456
    movem 1,got
    jrst 4,0
.data
protection: .word 0
status: .word 0
alarm: .word 0
userflag: .word 0
handlerflag: .word 0
saved_delta: .word -1
after: .word 0
got: .word 0
""" % ("movem 1,2000" if write else "move 1,2000"))
        checks = ("alarm=20000", "userflag=10000", "handlerflag=0",
                  "saved_delta=0", "after=0", "got=456")
        yield name,source,checks


def relocation_fixtures(reg):
    """Lower code relocation, upper data relocation and protection."""
    for kind in ("lower", "upper-write", "upper-readonly"):
        lower = kind == "lower"
        readonly = kind == "upper-readonly"
        # PR=0 (0..1777), RL=1 (2000) for lower.  Upper virtual
        # 400000..401777 maps to physical 4000..5777.
        prot = (1 << 10) if lower else (
            (128 << 19) | (int(readonly) << 18) | (130 << 1))
        tag = "ka10-relocation-" + kind
        code = [".text", ".globl __start", "__start:", "cono 4,10000",
                "move 1,vector", "movem 1,46", "cono 4,2020",
                "cono 4,200", "cono 0,3"]
        if lower:
            code.extend(("hrli 3,user", "hrri 3,user+2000",
                         "blt 3,user_last+2000", "movei 1,765",
                         "movem 1,datum"))
        else:
            code.extend(("movei 1,123", "movem 1,4000"))
        code.extend(("datao 0,protection", "jrst 1,user", "user:"))
        if lower:
            code.extend(("move 1,datum", "movem 1,local_result",
                         "move 1,2000", "interrupted: jrst interrupted",
                         "datum: .word 0123", "local_result: .word 0",
                         "user_last: .word 0"))
        else:
            code.extend(("move 1,400000", "movem 1,local_result",
                         "movei 1,456", "movem 1,400000"))
            if not readonly:
                code.append("move 1,2000")
            code.extend(("interrupted: jrst interrupted",
                         "local_result: .word 0"))
        code.extend(("vector: jsr handler", "handler: .word 0",
                     "coni 0,status", "move 1,status", "andi 1,20000",
                     "movem 1,alarm", "hrrz 1,handler",
                     "subi 1,interrupted", "movem 1,saved_delta",
                     "move 1,local_result" + ("+2000" if lower else ""),
                     "movem 1,got"))
        if not lower:
            code.extend(("move 1,4000", "movem 1,physical"))
        else:
            code.extend(("move 1,datum", "movem 1,physical"))
        code.extend(("cono 0,20003", "jrst 10,done",
                     "done: jrst 4,0", ".data",
                     "protection: .word 0%o" % prot, "status: .word 0"))
        expected = (("got", 0o123), ("alarm", 0o20000),
                    ("physical", 0o765 if lower else (0o123 if readonly else 0o456)),
                    ("saved_delta", 0))
        for symbol, value in expected:
            code.extend((".globl "+symbol, symbol+": .word 0"))
        yield tag, reg.fixture(tag, "\n".join(code)+"\n"), tuple(
            "%s=%o" % item for item in expected), readonly


def protection_boundary_fixtures(reg):
    """Last lower-segment word, fast ACs, rejected neighboring access."""
    for write in (False, True):
        tag = "ka10-protection-boundary-" + ("write" if write else "read")
        source = reg.fixture(tag, """
.text
.globl __start,got,fast,physical,unrelocated,guard,alarm,saved_delta,saved_ac
__start:
    cono 4,10000
    move 1,vector
    movem 1,46
    cono 4,2020
    cono 4,200
    cono 0,3
    movei 1,123
    movem 1,3777
    movei 1,321
    movem 1,1777
    movei 1,765
    movem 1,4000
    hrli 3,user
    hrri 3,user+2000
    blt 3,user_last+2000
    datao 0,protection
    jrst 1,user
user:
    movei 1,777
    movem 1,2
    move 3,2
    movem 3,local_fast
    movei 4,1776
    move 5,1(4)
    movem 5,local_got
    movei 5,456
    movem 5,1777
    movei 6,654
    %s
interrupted: jrst interrupted
local_fast: .word 0
local_got: .word 0
user_last: .word 0
vector: jsr handler
handler: .word 0
    movem 6,saved_ac
    move 1,local_got+2000
    movem 1,got
    move 1,local_fast+2000
    movem 1,fast
    move 1,3777
    movem 1,physical
    move 1,1777
    movem 1,unrelocated
    move 1,4000
    movem 1,guard
    coni 0,status
    move 1,status
    andi 1,20000
    movem 1,alarm
    hrrz 1,handler
    subi 1,interrupted
    movem 1,saved_delta
    cono 0,20003
    jrst 10,done
done: jrst 4,0
.data
protection: .word 02000
status: .word 0
got: .word 0
fast: .word 0
physical: .word 0
unrelocated: .word 0
guard: .word 0
alarm: .word 0
saved_delta: .word -1
saved_ac: .word 0
""" % ("movem 6,2000" if write else "move 6,2000"))
        yield tag, source, ("got=123", "fast=777", "physical=456",
                            "unrelocated=321", "guard=765", "alarm=20000",
                            "saved_ac=654", "saved_delta=0"), write


def jen_fixtures(reg):
    """JEN restores the saved PC, arithmetic flags and user relocation."""
    for offset in (0, 0o2000):
        name = "ka10-jen-" + ("relocated" if offset else "identity")
        code = [".text", ".globl __start", "__start:", "cono 4,10000",
                "move 1,vector", "movem 1,46", "cono 4,2020",
                "cono 4,200", "cono 0,3"]
        if offset:
            code.extend(("hrli 3,user", "hrri 3,user+2000",
                         "blt 3,user_last+2000"))
        code.extend(("datao 0,protection", "hrli 10,550140",
                     "hrri 10,user", "jrst 2,0(10)", "user:",
                     "hrli 17,777777", "hrri 17,cell-1",
                     "movei 1,123", "push 17,1",
                     "resumed: jsp 10,snapshot", "snapshot:",
                     "hlrz 2,10", "andi 2,750140", "movem 2,restored",
                     "aos 0,once", "movem 1,2000",
                     "stuck: jrst stuck", "cell: .word 0",
                     "restored: .word 0", "once: .word 0",
                     "user_last: .word 0",
                     "vector: jsr handler", "handler: .word 0",
                     "coni 0,status", "move 2,status", "trne 2,20000",
                     "jrst final_handler",
                     "hlrz 2,handler", "andi 2,750140", "movem 2,saved_flags",
                     "hrrz 2,handler", "subi 2,resumed", "movem 2,saved_delta",
                     "aos 0,entries", "cono 0,400003",
                     # Clear the current flags, not the saved return word.
                     "hrli 10,0", "hrri 10,return_user", "jrst 2,0(10)",
                     "return_user: jrst 12,@handler",
                     "final_handler: coni 4,status", "move 2,status",
                     "andi 2,77777", "movem 2,held",
                     "jsp 10,executive", "executive:",
                     "hlrz 2,10", "andi 2,10000", "movem 2,executive_flag"))
        for src, dst in (("restored","got_flags"), ("once","got_once"), ("cell","got_cell")):
            code.extend(("move 2,%s%s" % (src, "+2000" if offset else ""),
                         "movem 2," + dst))
        code.extend(("cono 0,20003", "jrst 10,done", "done: jrst 4,0",
                     ".data", "protection: .word 0%o" % offset, "status: .word 0"))
        expected = (("saved_flags",0o550140), ("saved_delta",0),
                    ("entries",1), ("held",0o10220), ("executive_flag",0),
                    ("got_flags",0o550140), ("got_once",1), ("got_cell",0o123))
        for symbol,value in expected:
            code.extend((".globl "+symbol, symbol+": .word 0"))
        yield name, reg.fixture(name,"\n".join(code)+"\n"), tuple("%s=%o"%x for x in expected)


def user_io_fixtures(reg):
    """Executive grants UIO, user clears it and cannot set it again."""
    for offset in (0, 0o2000):
        name = "ka10-user-io-" + ("relocated" if offset else "identity")
        code = [".text", ".globl __start", "__start:", "cono 4,10000",
                "move 1,vector", "movem 1,46", "cono 4,2020",
                "cono 4,200", "cono 0,3"]
        if offset:
            code.extend(("hrli 3,user", "hrri 3,user+2000",
                         "blt 3,user_last+2000"))
        code.extend(("datao 0,protection", "hrli 10,14000",
                     "hrri 10,user", "jrst 2,0(10)", "user:",
                     "jsp 10,first", "first:", "hlrz 2,10", "andi 2,14000",
                     "movem 2,initial_flags",
                     # Read status into user memory; CONO changes PIA.
                     "cono 0,5", "coni 0,status", "move 2,status",
                     "andi 2,7", "movem 2,pia", "cono 0,3",
                     # User may clear UIO but may not grant it.
                     "hrli 10,10000", "hrri 10,cleared", "jrst 2,0(10)",
                     "cleared: jsp 10,clear_snapshot", "clear_snapshot:",
                     "hlrz 2,10", "andi 2,14000", "movem 2,cleared_flags",
                     "hrli 10,14000", "hrri 10,regrant", "jrst 2,0(10)",
                     "regrant: jsp 10,grant_snapshot", "grant_snapshot:",
                     "hlrz 2,10", "andi 2,14000", "movem 2,regrant_flags",
                     # Use an independently qualified PDL interrupt
                     # to collect user results in executive mode.
                     "hrli 17,777777", "hrri 17,cell-1", "movei 1,123",
                     "push 17,1", "resume: jrst resume",
                     "status: .word 0", "initial_flags: .word 0",
                     "pia: .word 0", "cleared_flags: .word 0",
                     "regrant_flags: .word 0", "cell: .word 0",
                     "user_last: .word 0", "vector: jsr handler",
                     "handler: .word 0", "hlrz 2,handler",
                     "andi 2,14000", "movem 2,saved_flags",
                     "hrrz 2,handler", "subi 2,resume", "movem 2,saved_delta"))
        expected = [("saved_flags", 0o10000), ("saved_delta", 0)]
        for src, value in (("initial_flags", 0o14000), ("pia", 5),
                           ("cleared_flags", 0o10000), ("regrant_flags", 0o10000),
                           ("cell", 0o123)):
            dst = "got_" + src
            code.extend(("move 2,%s%s" % (src, "+2000" if offset else ""),
                         "movem 2," + dst))
            expected.append((dst, value))
        code.extend(("cono 0,400003", "jrst 10,done", "done: jrst 4,0",
                     ".data", "protection: .word 0%o" % offset))
        for symbol, value in expected:
            code.extend((".globl "+symbol, symbol+": .word 0"))
        yield name, reg.fixture(name, "\n".join(code)+"\n"), tuple(
            "%s=%o" % x for x in expected)


def user_privilege_trap_fixtures(reg):
    """SIMH witness for unprivileged CONI/CONO/HALT monitor UUO."""
    for op, instruction in (("coni", "coni 0,cell"),
                            ("cono", "cono 0,5"),
                            ("halt", "jrst 4,0")):
        name = "ka10-user-trap-" + op
        source = reg.fixture(name, """
.text
.globl __start
.globl trapword
.globl saved_flags
.globl executive
.globl untouched
.globl pia
__start:
    move 1,vector
    movem 1,41
    cono 0,3
    datao 0,protection
    jrst 1,user
user:
fault: %s
    jrst 0,0
vector: jsr handler
handler: .word 0
    move 1,40
    camn 1,fault
    movei 2,1
    movem 2,trapword
    hlrz 1,handler
    andi 1,14000
    movem 1,saved_flags
    jsp 10,exec
exec:
    hlrz 1,10
    andi 1,10000
    movem 1,executive
    move 1,cell
    movem 1,untouched
    coni 0,status
    move 1,status
    andi 1,7
    movem 1,pia
    jrst 4,0
.data
protection: .word 0
cell: .word 0123456
status: .word 0
trapword: .word 0
saved_flags: .word 0
executive: .word -1
untouched: .word 0
pia: .word 0
""" % instruction)
        yield name, source, ("trapword=1", "saved_flags=10000",
                             "executive=0", "untouched=123456", "pia=3")


def uuo_return_fixture(reg):
    """Return from a monitor UUO by JRSTF, then trap once more."""
    src = reg.fixture("ka10-uuo-return", """
.text
.globl __start
.globl first_pc
.globl first_flags
.globl restored
.globl resumed
.globl entries
.globl last_pc
.globl unchanged
__start:
    move 1,vector
    movem 1,41
    datao 0,protection
    hrli 10,550140
    hrri 10,user
    jrst 2,0(10)
user:
    coni 0,cell
resume:
    jsp 10,snapshot
snapshot:
    hlrz 1,10
    andi 1,750140
    movem 1,restored
    aos 0,resumed
    jrst 4,0
last:
    jrst last
vector: jsr handler
handler: .word 0
    aos 1,entries
    cain 1,2
    jrst finish
    hrrz 1,handler
    subi 1,resume
    movem 1,first_pc
    hlrz 1,handler
    andi 1,750140
    movem 1,first_flags
    hrli 10,0
    hrri 10,return_user
    jrst 2,0(10)
return_user:
    jrst 2,@handler
finish:
    hrrz 1,handler
    subi 1,last
    movem 1,last_pc
    move 1,cell
    movem 1,unchanged
    jrst 4,0
.data
protection: .word 0
cell: .word 0123456
first_pc: .word -1
first_flags: .word 0
restored: .word 0
resumed: .word 0
entries: .word 0
last_pc: .word -1
unchanged: .word 0
""")
    return src, ("first_pc=0", "first_flags=550140", "restored=550140",
                 "resumed=1", "entries=2", "last_pc=0", "unchanged=123456")


def local_uuo_fixtures(reg):
    """All 31 local UUOs, direct E, executive or relocated user."""
    for user in (False, True):
        name = "ka10-local-uuo-" + ("user" if user else "executive")
        code = [".text", ".globl __start", "__start:", "move 1,vector",
                "movem 1,41"]
        if user:
            code.extend(("move 1,local_vector", "movem 1,2041",
                         "hrli 3,local_start", "hrri 3,local_start+2000",
                         "blt 3,local_end+2000", "datao 0,protection",
                         "jrst 1,local_start"))
        code.extend(("local_start:", "movei 3,0"))
        for op in range(1,32):
            # Nonzero AC and effective address; each stored word is checked.
            code.append(".word 0%012o" % ((op<<27)|(5<<23)|0o1234))
        code.append("jrst 4,0")
        code.extend(("local_vector: jsr local_handler", "local_handler: .word 0",
                     "move 1,40", "movem 1,results(3)",
                     "hlrz 1,local_handler", "andi 1,10000",
                     "movem 1,mode_flags(3)", "addi 3,1",
                     "jrst 2,@local_handler", "results:"))
        for i in range(31):
            code.extend((".globl word%d" % i, "word%d: .word 0" % i))
        code.append("mode_flags:")
        for i in range(31):
            code.extend((".globl flag%d" % i, "flag%d: .word 0" % i))
        code.extend(("local_end: .word 0", "vector: jsr monitor",
                     "monitor: .word 0"))
        if user:
            # Copy the relocated result ranges back into the linked image
            # before reading them through the ordinary batch protocol.
            for label in ("results", "mode_flags"):
                code.extend(("hrli 3,%s+2000" % label, "hrri 3,"+label,
                             "blt 3,%s+36" % label))
        code.extend(("jrst 4,0", ".data", "protection: .word 02000"))
        checks = []
        for i in range(31):
            checks.extend(("word%d=%o" % (i, ((i+1)<<27)|(5<<23)|0o1234),
                           "flag%d=%o" % (i, 0o10000 if user else 0)))
        if not user:
            code = [line.replace("move 1,vector", "move 1,local_vector") for line in code]
        yield name, reg.fixture(name,"\n".join(code)+"\n"), tuple(checks)


def monitor_uuo_fixtures(reg):
    """Explicit monitor and unassigned KA10 UUOs, including E resolution."""
    for reserved in (False, True):
        ops = list(range(0o100, 0o130)) if reserved else [0, *range(0o40, 0o100)]
        for user in (False, True):
            tag = "ka10-" + ("reserved" if reserved else "monitor") + "-uuo-" + ("user" if user else "executive")
            address = 0o60 if reserved else 0o40
            code = [".text", ".globl __start", "__start:", "move 1,vector",
                    "movem 1,%o" % (address+1)]
            if reserved:
                code.extend(("move 1,final_vector", "movem 1,41"))
            if user:
                code.extend(("hrli 3,start", "hrri 3,start+2000",
                             "blt 3,user_last+2000", "datao 0,protection", "jrst 1,start"))
            code.extend(("start:", "movei 3,0", "movei 4,12"))
            checks = []
            for i, op in enumerate(ops):
                # Indexed and indirect encodings must store E, not I/X/Y.
                if i == 0:
                    code.append(".word 0%012o" % ((op<<27)|(5<<23)|(4<<18)|0o1222))
                elif i == 1:
                    code.append(".word 0%012o+pointer" % ((op<<27)|(5<<23)|(1<<22)))
                else:
                    code.append(".word 0%012o" % ((op<<27)|(5<<23)|0o1234))
                checks.extend(("word%d=%o" % (i, (op<<27)|(5<<23)|0o1234),
                               "flag%d=%o" % (i, 0o10000 if user else 0)))
            code.extend(("jrst 4,0", "pointer: .word 01234", "user_last: .word 0",
                         "vector: jsr handler", "handler: .word 0"))
            if not reserved:
                code.extend(("cain 3,%o" % len(ops), "jrst done"))
            code.extend(("move 1,%o" % address, "movem 1,results(3)",
                         "hlrz 1,handler", "andi 1,10000", "movem 1,mode_flags(3)",
                         "addi 3,1", "jrst 2,@handler", "final_vector: jsr final_handler",
                         "final_handler: .word 0", "done: movem 3,entries", "jrst 4,0",
                         "results:"))
            for i in range(len(ops)):
                code.extend((".globl word%d" % i, "word%d: .word 0" % i))
            code.append("mode_flags:")
            for i in range(len(ops)):
                code.extend((".globl flag%d" % i, "flag%d: .word 0" % i))
            code.extend((".data", "protection: .word 02000", ".globl entries", "entries: .word 0"))
            # Executive exits directly, so record the count before HALT.
            if not user:
                k=code.index("jrst 4,0")
                code.insert(k,"movem 3,entries")
            checks.append("entries=%o" % len(ops))
            yield tag, reg.fixture(tag, "\n".join(code)+"\n"), tuple(checks)


def legacy_float_fixtures(reg):
    """UFA's unnormalized sum and DFN's full 63-bit negation."""
    base = 1 << 27
    mask = (1 << 36) - 1
    seed = 0o123456701234
    one = 0o201400000000
    half = 0o200400000000
    cases = [
        ("ufa", one, seed, one, one, 0o202400000000, one),
        ("ufa", one, seed, half, one, 0o201600000000, half),
        ("ufa", one, seed, (-half) & mask, one, 0o201200000000, (-half) & mask),
        ("ufa", one, seed, (-one) & mask, one, 0, (-one) & mask),
        # Negative half at the larger exponent: complement the
        # unnormalized 1/4 fraction, without left normalization.
        ("ufa", (-one) & mask, seed, half, (-one) & mask,
         (-0o201200000000) & mask, half),
        ("ufa", 0, seed, one, 0, one, one),
        ("ufa", one, seed, 0, one, one, 0),
    ]
    for high, e in ((one, 0), (one, 0o546400000003),
                    ((-one) & mask, 0o123777777777),
                    (0, 0), (0, 1), (mask, 0o777000000000)):
        neg = -((high << 27) | (e & (base-1)))
        cases.append(("dfn", high, seed, e, (neg >> 27) & mask,
                      seed, (e & ~(base-1)) | (neg & (base-1))))
    yield from long_float_case_fixtures(reg, "ka10-legacy-float", cases)

def ufa_negative_boundary_fixtures(reg):
    """UFA must shift a negative fraction of magnitude one right once."""
    mask = (1 << 36) - 1
    minus_one = (-0o201400000000) & mask
    minus_two = (-0o202400000000) & mask
    seed = 0o123456701234
    yield from long_float_case_fixtures(reg, "ka10-ufa-negative", (
        ("ufa", minus_one, seed, minus_one, minus_one, minus_two, minus_one),
    ))


def integer_mode_fixtures(reg):
    """Signed integer arithmetic with non-overlapping AC pair and E."""
    mask = (1 << 36) - 1
    fraction = (1 << 35) - 1
    for fast in (False, True):
        for family in ("imul", "mul", "idiv", "div"):
            name = "ka10-integer-" + family + ("-fast" if fast else "-core")
            code = [".text", ".globl __start", "__start:"]
            data = [".data", "cell: .word 0"]
            checks = []
            for k, (a, b) in enumerate(((15, 4), (-15, 4), (15, -4), (-15, -4))):
                for mode, suffix in enumerate(("", "i", "m", "b")):
                    if mode == 1 and b < 0:
                        continue
                    tag = "%d%d" % (k, mode)
                    operand = "3" if fast else "cell"
                    initial_hi, initial_lo = (0, 15) if family == "div" and a > 0 else (
                        (mask, (a & fraction) | (1 << 35)) if family == "div" else (a & mask, 0o123456))
                    if family == "div" and a < 0:
                        assert initial_hi == mask
                    for regnum, val in ((1, initial_hi), (2, initial_lo), (3, b & mask)):
                        code.append("move %d,[0%012o]" % (regnum, val))
                    if not fast:
                        code.append("movem 3,cell")
                    code.append("%s%s 1,%s" % (family, suffix, ("0%o" % b) if mode == 1 else operand))
                    if family in ("imul", "mul"):
                        n = a*b
                        q = n & mask if family == "imul" else (n >> 35) & mask
                        r = (n & fraction) | (q & (1 << 35))
                    else:
                        q = abs(a)//abs(b)
                        if (a < 0) != (b < 0):
                            q = -q
                        r = (a-q*b) & mask
                        q &= mask
                    ah = initial_hi if mode == 2 else q
                    al = initial_lo if mode == 2 or family == "imul" else r
                    ev = q if mode >= 2 else b & mask
                    code.append("move 4," + operand)
                    for key, regnum, value in (("a",1,ah),("b",2,al),("e",4,ev)):
                        symbol = key+tag
                        code.append("movem %d,%s" % (regnum,symbol))
                        data.extend((".globl "+symbol,symbol+": .word 0"))
                        checks.append("%s=%o"%(symbol,value))
            code.append("jrst 4,0")
            yield name, reg.fixture(name,"\n".join(code+data)+"\n"), tuple(checks)


def double_shift_fixtures(reg):
    """72-bit logical/rotate and replicated-sign 71-bit arithmetic shifts."""
    mask = (1 << 36) - 1
    fraction = (1 << 35) - 1
    for family in ("ashc", "rotc", "lshc"):
        name = "ka10-double-" + family
        code = [".text", ".globl __start", "__start:"]
        data = [".data"]
        checks = []
        for i, count in enumerate((0, 1, -1, 5, -5, 35, -35, 36, -36, 71, -71, 72, -72)):
            # Use positive input for ASHC to avoid an overflow-flag oracle
            # in this first matrix. Exercise transfer across the limb boundary.
            hi, lo = (1, 0o123456701234) if family == "ashc" else (0o654321123456, 0o123456701234)
            code.extend(("move 1,[0%012o]" % hi, "move 2,[0%012o]" % lo,
                         "%s 1,%s0%o" % (family, "-" if count < 0 else "", abs(count))))
            if family == "ashc":
                value = (hi << 35) | lo
                value = value << count if count >= 0 else value >> -count
                h, l = (value >> 35) & fraction, value & fraction
            else:
                value = (hi << 36) | lo
                if family == "rotc":
                    n = count % 72
                    value = (value << n) | (value >> (72-n))
                else:
                    value = value << count if count >= 0 else value >> -count
                h, l = (value >> 36) & mask, value & mask
            for key, regnum, val in (("h",1,h),("l",2,l)):
                sym = key+str(i)
                code.append("movem %d,%s" % (regnum,sym))
                data.extend((".globl "+sym,sym+": .word 0"))
                checks.append("%s=%o"%(sym,val))
        code.append("jrst 4,0")
        yield name,reg.fixture(name,"\n".join(code+data)+"\n"),tuple(checks)


def reserved_control_fixture(reg):
    """Standard KA10 without optional CIRC/MAP hardware."""
    code = [".text", ".globl __start,got,second,guard,flags,traps", "__start:",
            "move 1,[0123456701234]", "move 2,[0765432107654]",
            "move 3,vector", "movem 3,61", "movem 3,41",
            "hrli 3,540140", "hrri 3,start", "jrst 2,0(3)", "start:",
            ".word 0247040000000+cell", ".word 0257040000000+cell",
            "movem 1,got", "movem 2,second", "move 4,cell", "movem 4,guard",
            "jsp 5,snapshot", "snapshot: hlrz 5,5", "andi 5,750140", "movem 5,flags",
            "jrst 4,0", "vector: jsr handler", "handler: .word 0",
            "aos 0,traps", "jrst 2,@handler", ".data", "cell: .word 07654",
            "got: .word 0", "second: .word 0", "guard: .word 0",
            "flags: .word 0", "traps: .word 0"]
    return reg.fixture("ka10-reserved-control", "\n".join(code)+"\n"), (
        "got=123456701234", "second=765432107654", "guard=7654", "flags=540140", "traps=0")


def xct_fixture(reg):
    """Execute in place, including nested XCT, skip and transfer."""
    source = reg.fixture("ka10-xct", """
.text
.globl __start,got,skipped,continued,jumped,targetword
__start:
    xct setval
    xct nested
    xct @pointer
    movei 4,1
    xct indexed(4)
    movem 1,got
    xct skip
    movem 1,skipped
    movei 2,1
    movem 2,continued
    xct transfer
    movem 1,skipped
next:
    movem 1,jumped
    move 3,setval
    movem 3,targetword
    jrst 4,0
setval: movei 1,10
nested: xct addval
addval: addi 1,3
pointer: .word addval
indexed: jrst 4,0
    addi 1,5
skip: caia 0,0
transfer: jrst next
.data
got: .word 0
skipped: .word 0
continued: .word 0
jumped: .word 0
targetword: .word 0
""")
    return source, ("got=23", "skipped=0", "continued=1", "jumped=23", "targetword=201040000010")


def pi_vector_fixtures(reg):
    """Alternate non-I/O PI vectors, preserving the interrupted PC."""
    for kind in ("pushj", "jsp", "jsa", "jrst", "aos"):
        name = "ka10-pi-vector-" + kind
        code = [".text", ".globl __start,got,held,after,saved_delta,old_ac,entries", "__start:",
                "cono 4,10000", "move 1,vector", "movem 1,42", "cono 4,2100", "cono 4,200",
                "hrli 17,777770", "hrri 17,stack-1", "movei 10,123", "cono 4,4100",
                "interrupted:"]
        if kind == "aos":
            code.extend(("coni 4,held", "jrst 10,resumed"))
        code.extend(("resumed: aos 0,got", "coni 4,after", "jrst 4,0"))
        insn = {"pushj":"pushj 17,handler", "jsp":"jsp 10,handler", "jsa":"jsa 10,save", "jrst":"jrst handler", "aos":"aos 0,entries"}[kind]
        code.extend(("vector: "+insn, "save: .word 0", "handler:", "coni 4,held", "aos 0,entries"))
        if kind == "pushj":
            code.extend(("hrrz 1,0(17)", "subi 1,interrupted", "movem 1,saved_delta", "jrst 10,@0(17)"))
        elif kind in ("jsp", "jsa"):
            if kind == "jsa":code.extend(("move 1,save", "movem 1,old_ac"))
            code.extend(("hrrz 1,10", "subi 1,interrupted", "movem 1,saved_delta", "jrst 10,0(10)"))
        else:code.append("jrst 10,interrupted")
        code.extend((".data", "stack: .block 10", "got: .word 0", "held: .word 0", "after: .word 0", "saved_delta: .word 0", "old_ac: .word 0", "entries: .word 0"))
        checks = ("got=1", "held=40300", "after=300", "saved_delta=0",
                  "old_ac="+("123" if kind=="jsa" else "0"), "entries=1")
        if kind == "pushj":
            code.insert(code.index("stack: .block 10"), ".globl stack")
            checks += ("stack=1011",)
        yield name, reg.fixture(name, "\n".join(code)+"\n"), checks


def pi_blt_fixture(reg):
    """A real NXM during BLT requests PI before the transfer ends."""
    source = reg.fixture("ka10-pi-blt", """
.text
.globl __start,first,second,third,fourth,tail,seen_ptr,seen_dest,seen_pc,entries,done_ptr
__start:
    cono 4,10000
    move 1,vector
    movem 1,52
    cono 4,2004
    cono 4,200
    cono 0,5
    movei 1,123
    movem 1,37776
    movei 1,456
    movem 1,37777
    hrli 3,37776
    hrri 3,first
transfer: blt 3,tail
    movem 3,done_ptr
    jrst 4,0
vector: jsr handler
handler: .word 0
    movem 3,seen_ptr
    move 1,fourth
    movem 1,seen_dest
    hrrz 1,handler
    subi 1,transfer
    movem 1,seen_pc
    aos 0,entries
    cono 0,10000
    jrst 10,@handler
.data
first: .word -1
second: .word -1
third: .word -1
fourth: .word -1
tail: .word -1
seen_ptr: .word 0
seen_dest: .word 0
seen_pc: .word -1
entries: .word 0
done_ptr: .word 0
""")
    return source, ("first=123", "second=456", "third=0", "fourth=0", "tail=0", "seen_dest=777777777777", "seen_pc=0", "entries=1", "seen_ptr=40001001035", "done_ptr=40001001035")


def pi_user_vector_fixtures(reg):
    """User PI must distinguish transfer vectors from ordinary operations."""
    for kind in ("pushj", "jsp", "aos"):
        name = "ka10-pi-user-vector-" + kind
        code = [".text", ".globl __start,got,flags,held,after,saved_flags,saved_delta,physical,relocated", "__start:",
                "cono 4,10000", "move 1,vector", "movem 1,42", "move 1,final_vector", "movem 1,41",
                "cono 4,2100", "cono 4,200", "hrli 17,777770", "hrri 17,stack-1",
                "hrli 3,user", "hrri 3,user+2000", "blt 3,user_last+2000", "datao 0,protection",
                "hrli 1,14000", "hrri 1,user", "jrst 2,0(1)", "user:", "cono 4,4100",
                "resumed: aos 0,local", "jsp 11,snapshot", "snapshot: hlrz 11,11", "andi 11,14000", "movem 11,local_flags",
                ".word 0040000000000", "jrst 4,0", "local: .word 0", "local_flags: .word 0", "mark: .word 0", "user_last: .word 0",
                "vector: " + {"pushj":"pushj 17,handler", "jsp":"jsp 10,handler", "aos":"aos 0,mark"}[kind],
                "handler:"]
        if kind != "aos":
            if kind == "pushj": code.append("move 10,0(17)")
            code.extend(("hlrz 1,10", "andi 1,14000", "movem 1,saved_flags", "hrrz 1,10", "subi 1,resumed", "movem 1,saved_delta", "coni 4,held", "jrst 12,0(10)"))
        code.extend(("final_vector: jsr final_handler", "final_handler: .word 0",
                     "coni 4,after", "move 1,local+2000", "movem 1,got", "move 1,local_flags+2000", "movem 1,flags", "move 1,mark", "movem 1,physical", "move 1,mark+2000", "movem 1,relocated"))
        if kind == "aos":
            code.extend(("hlrz 1,final_handler", "andi 1,14000", "movem 1,saved_flags", "coni 4,held", "jrst 10,done"))
        code.extend(("done: jrst 4,0", ".data", "protection: .word 02000", "stack: .block 10", "got: .word 0", "flags: .word 0", "held: .word 0", "after: .word 0", "saved_flags: .word 0", "saved_delta: .word 0", "physical: .word 0", "relocated: .word 0"))
        checks = ("got=1", "flags=14000", "held=40300", "saved_flags=14000", "saved_delta=0", "relocated=0", "physical="+("1" if kind=="aos" else "0"), "after="+("40300" if kind=="aos" else "300"))
        if kind == "pushj":
            code.insert(code.index("stack: .block 10"), ".globl stack")
            checks += ("stack=14000001021",)
        yield name, reg.fixture(name, "\n".join(code)+"\n"), checks


def byte_restart_fixtures(reg):
    """Protection failure after pointer increment, followed by JEN retry."""
    for op in ("ildb", "idpb"):
        name = "ka10-byte-restart-" + op
        source = reg.fixture(name, """
.text
.globl __start,seen_ptr,seen_flags,seen_delta,seen_ac,seen_word,alarm,entries,done_ptr,done_ac,done_word,done_flags
__start:
    cono 4,10000
    move 1,vector
    movem 1,46
    move 1,final_vector
    movem 1,41
    cono 4,2020
    cono 4,200
    cono 0,3
    move 1,initial
    movem 1,4000
    hrli 3,user
    hrri 3,user+2000
    blt 3,user_last+2000
    datao 0,protection
    jrst 1,user
user:
    movei 6,77
transfer: %s 6,pointer
    .word 0040000000000
    jrst 4,0
pointer: .word 0440600002000
user_last: .word 0
vector: jsr handler
handler: .word 0
    movem 6,seen_ac
    move 1,pointer+2000
    movem 1,seen_ptr
    hlrz 1,handler
    andi 1,30000
    movem 1,seen_flags
    hrrz 1,handler
    subi 1,transfer
    movem 1,seen_delta
    move 1,4000
    movem 1,seen_word
    coni 0,status
    move 1,status
    andi 1,20000
    movem 1,alarm
    aos 0,entries
    datao 0,extended
    cono 0,20003
    movei 1,transfer
    hrrm 1,handler
    jrst 12,@handler
final_vector: jsr final_handler
final_handler: .word 0
    movem 6,done_ac
    move 1,pointer+2000
    movem 1,done_ptr
    move 1,4000
    movem 1,done_word
    hlrz 1,final_handler
    andi 1,30000
    movem 1,done_flags
    jrst 4,0
.data
initial: .word 0123456701234
protection: .word 02000
extended: .word 02000002000
status: .word 0
seen_ptr: .word 0
seen_flags: .word 0
seen_delta: .word -1
seen_ac: .word 0
seen_word: .word 0
alarm: .word 0
entries: .word 0
done_ptr: .word 0
done_ac: .word 0
done_word: .word 0
done_flags: .word 0
""" % op)
        checks = ("seen_ptr=360600002000", "seen_flags=30000", "seen_ac=77",
                  "seen_word=123456701234", "alarm=20000", "entries=1",
                  "done_ptr=360600002000", "done_ac=" + ("12" if op == "ildb" else "77"),
                  "done_word=" + ("123456701234" if op == "ildb" else "773456701234"),
                  "done_flags=10000")
        yield name, source, checks


def byte_pi_fixtures(reg):
    """Indirect NXM followed by a valid fast-memory pointer request."""
    for op in ("ildb", "idpb"):
        name = "ka10-byte-pi-" + op
        source = reg.fixture(name, """
.text
.globl __start,seen_flags,seen_delta,seen_ac,alarm,entries,done_ptr,seen_ptr,done_ac,datum
__start:
    cono 4,10000
    move 1,vector
    movem 1,52
    cono 4,2004
    cono 4,200
    cono 0,5
    movei 7,40000
    movei 6,77
    move 0,initial
transfer: %s 6,@0(7)
    movem 6,done_ac
    movem 0,done_ptr
    jrst 4,0
vector: jsr handler
handler: .word 0
    movem 0,seen_ptr
    movem 6,seen_ac
    hlrz 1,handler
    andi 1,20000
    movem 1,seen_flags
    hrrz 1,handler
    subi 1,transfer
    movem 1,seen_delta
    coni 0,status
    move 1,status
    andi 1,10000
    movem 1,alarm
    aos 0,entries
    cono 0,10005
    movei 7,pointerref
    jrst 12,@handler
.data
initial: .word 0440600000000+datum
pointerref: .word 0
datum: .word 0123456701234
status: .word 0
seen_flags: .word 0
seen_delta: .word -1
seen_ac: .word 0
alarm: .word 0
entries: .word 0
seen_ptr: .word 0
done_ptr: .word 0
done_ac: .word 0
""" % op)
        checks = ("seen_flags=20000", "seen_delta=0", "seen_ac=77",
                  "alarm=10000", "entries=1", "seen_ptr=360600001041",
                  "done_ptr=360600001041",
                  "done_ac=" + ("12" if op == "ildb" else "77"),
                  "datum=" + ("123456701234" if op == "ildb" else "773456701234"))
        yield name, source, checks


def byte_nxm_fixtures(reg):
    """Absent pointer itself: no latched PI at the byte phase boundary."""
    for op in ("ildb", "idpb", "ldb", "dpb"):
        name = "ka10-byte-nxm-" + op
        source = reg.fixture(name, """
.text
.globl __start,seen_flags,seen_delta,seen_ac,alarm,entries,done_ptr,done_ac,datum
__start:
    cono 4,10000
    move 1,vector
    movem 1,52
    cono 4,2004
    cono 4,200
    cono 0,5
    movei 7,40000
    movei 6,77
transfer: %s 6,0(7)
    movem 6,done_ac
    move 1,pointer
    movem 1,done_ptr
    jrst 4,0
vector: jsr handler
handler: .word 0
    movem 6,seen_ac
    hlrz 1,handler
    andi 1,20000
    movem 1,seen_flags
    hrrz 1,handler
    subi 1,transfer
    movem 1,seen_delta
    coni 0,status
    move 1,status
    andi 1,10000
    movem 1,alarm
    aos 0,entries
    cono 0,10005
    movei 7,pointer
    jrst 12,@handler
.data
pointer: .word 0360600000000+datum
datum: .word 0123456701234
status: .word 0
seen_flags: .word 0
seen_delta: .word -1
seen_ac: .word 0
alarm: .word 0
entries: .word 0
done_ptr: .word 0
done_ac: .word 0
""" % op)
        ac = "0" if op in ("ildb", "ldb") else "77"
        checks = ("seen_flags=0", "seen_delta=1", "seen_ac=" + ac,
                  "alarm=10000", "entries=1", "done_ac=" + ac,
                  "datum=123456701234", "done_ptr=360600001037")
        yield name, source, checks


def rmw_protection_fixtures(reg):
    """Combined requests must fail before ALU/AC; split stores need not."""
    combined = ("addb", "aosa", "sosg", "exch", "movns", "hllm", "hrlzs",
                "andb", "moves", "setmm", "setmb", "dfn")
    split = {"setzb": 0, "imulb": 0o377777777777, "fadb": 0o377777777777,
             "idpb": 1, "hllzm": 1, "setcab": 0o777777777776,
             "setob": 0o777777777777}
    for op in (*combined, *split):
        name = "ka10-rmw-protect-" + op
        source = reg.fixture(name, """
.text
.globl __start,seen_ac,seen_flags,seen_delta,seen_word,alarm,seen_guard
__start:
    cono 4,10000
    move 1,vector
    movem 1,46
    cono 4,2020
    cono 4,200
    cono 0,3
    move 1,initial
    movem 1,4000
    movei 1,765
    movem 1,4001
    datao 0,protection
    jrst 1,user
user:
    movei 6,1
transfer: %s 6,%s
    jrst 4,0
    jrst 4,0
pointer: .word 0440600400000
vector: jsr handler
handler: .word 0
    movem 6,seen_ac
    hlrz 1,handler
    andi 1,760000
    movem 1,seen_flags
    hrrz 1,handler
    subi 1,transfer
    movem 1,seen_delta
    move 1,4000
    movem 1,seen_word
    move 1,4001
    movem 1,seen_guard
    coni 0,status
    move 1,status
    andi 1,20000
    movem 1,alarm
    cono 0,20003
    jrst 10,done
done: jrst 4,0
.data
initial: .word 0377777777777
protection: .word 0401000404
status: .word 0
seen_ac: .word 0
seen_flags: .word 0
seen_delta: .word -1
seen_word: .word 0
alarm: .word 0
seen_guard: .word 0
""" % (op, "pointer" if op == "idpb" else "400000"))
        checks = ("seen_word=377777777777", "seen_guard=765", "alarm=20000",
                  "seen_flags=0", "seen_ac=%o" % split.get(op, 1))
        yield name, source, checks, op in combined


def rmw_nxm_fixtures(reg):
    """Absent core returns zero; PI observes the completed instruction."""
    for op in ("addb", "aosa", "exch", "moves", "setmb", "imulb"):
        name = "ka10-rmw-nxm-" + op
        source = reg.fixture(name, """
.text
.globl __start,seen_ac,seen_flags,seen_delta,alarm,entries,done_ac,guard,skipped
__start:
    cono 4,10000
    move 1,vector
    movem 1,52
    cono 4,2004
    cono 4,200
    cono 0,5
    movei 1,765
    movem 1,37777
    movei 6,123
transfer: %s 6,40000
    aos 0,skipped
    movem 6,done_ac
    move 1,37777
    movem 1,guard
    jrst 4,0
vector: jsr handler
handler: .word 0
    movem 6,seen_ac
    hlrz 1,handler
    andi 1,760000
    movem 1,seen_flags
    hrrz 1,handler
    subi 1,transfer
    movem 1,seen_delta
    coni 0,status
    move 1,status
    andi 1,10000
    movem 1,alarm
    aos 0,entries
    cono 0,10005
    jrst 12,@handler
.data
status: .word 0
seen_ac: .word 0
seen_flags: .word 0
seen_delta: .word -1
alarm: .word 0
entries: .word 0
done_ac: .word 0
guard: .word 0
skipped: .word 0
""" % op)
        ac = 0o123 if op == "addb" else 1 if op == "aosa" else 0
        checks = ("alarm=10000", "entries=1", "guard=765", "seen_flags=0",
                  "seen_ac=%o" % ac, "done_ac=%o" % ac,
                  "seen_delta=" + ("2" if op == "aosa" else "1"),
                  "skipped=" + ("0" if op == "aosa" else "1"))
        yield name, source, checks


def rmw_restart_fixtures(reg):
    """Repair the protected upper segment and retry exactly once via JEN."""
    for op in ("addb", "aosa", "exch"):
        name = "ka10-rmw-restart-" + op
        source = reg.fixture(name, """
.text
.globl __start,seen_ac,seen_word,seen_flags,seen_delta,entries,done_ac,done_word,done_flags,skipped
__start:
    cono 4,10000
    move 1,vector
    movem 1,46
    move 1,final_vector
    movem 1,41
    cono 4,2020
    cono 4,200
    cono 0,3
    move 1,initial
    movem 1,4000
    datao 0,protection
    jrst 1,user
user:
    movei 6,1
transfer: %s 6,400000
    aos 0,skipped
    .word 0040000000000
    jrst 4,0
vector: jsr handler
handler: .word 0
    movem 6,seen_ac
    move 1,4000
    movem 1,seen_word
    hlrz 1,handler
    andi 1,760000
    movem 1,seen_flags
    hrrz 1,handler
    subi 1,transfer
    movem 1,seen_delta
    aos 0,entries
    datao 0,writable
    cono 0,20003
    movei 1,transfer
    hrrm 1,handler
    jrst 12,@handler
final_vector: jsr final_handler
final_handler: .word 0
    movem 6,done_ac
    move 1,4000
    movem 1,done_word
    hlrz 1,final_handler
    andi 1,760000
    movem 1,done_flags
    jrst 4,0
.data
initial: .word 0377777777777
protection: .word 0401000404
writable: .word 0400000404
seen_ac: .word 0
seen_word: .word 0
seen_flags: .word 0
seen_delta: .word -1
entries: .word 0
done_ac: .word 0
done_word: .word 0
done_flags: .word 0
skipped: .word 0
""" % op)
        checks = ("seen_ac=1", "seen_word=377777777777", "seen_flags=0", "entries=1",
                  "done_ac=" + ("377777777777" if op == "exch" else "400000000000"),
                  "done_word=" + ("1" if op == "exch" else "400000000000"),
                  "done_flags=" + ("0" if op == "exch" else "500000"),
                  "skipped=" + ("0" if op == "aosa" else "1"))
        yield name, source, checks


def rmw_double_protection_fixtures(reg):
    """AC+1 is stored after the external write, unlike the first AC."""
    for op in ("mulb", "idivb", "divb"):
        name = "ka10-rmw-protect-" + op
        source = reg.fixture(name, """
.text
.globl seen_ac2,__start,seen_ac,seen_flags,seen_delta,seen_word,alarm,seen_guard
__start:
    cono 4,10000
    move 1,vector
    movem 1,46
    cono 4,2020
    cono 4,200
    cono 0,3
    move 1,initial
    movem 1,4000
    movei 1,765
    movem 1,4001
    datao 0,protection
    jrst 1,user
user:
    movei 6,1
    movei 7,123
transfer: %s 6,400000
    jrst 4,0
    jrst 4,0
pointer: .word 0440600400000
vector: jsr handler
handler: .word 0
    movem 6,seen_ac
    movem 7,seen_ac2
    hlrz 1,handler
    andi 1,760000
    movem 1,seen_flags
    hrrz 1,handler
    subi 1,transfer
    movem 1,seen_delta
    move 1,4000
    movem 1,seen_word
    move 1,4001
    movem 1,seen_guard
    coni 0,status
    move 1,status
    andi 1,20000
    movem 1,alarm
    cono 0,20003
    jrst 10,done
done: jrst 4,0
.data
initial: .word 0377777777777
protection: .word 0401000404
status: .word 0
seen_ac: .word 0
seen_flags: .word 0
seen_delta: .word -1
seen_word: .word 0
alarm: .word 0
seen_guard: .word 0
seen_ac2: .word 0
""" % op)
        checks = ("seen_word=377777777777", "seen_guard=765", "alarm=20000",
                  "seen_ac2=123", "seen_flags=0", "seen_delta=1",
                  "seen_ac=" + ("1" if op == "divb" else "0"))
        yield name, source, checks


def indirect_alarm_fixtures(reg):
    """AT4 absent/protected address word is zero; PI follows execution."""
    for kind in ("nxm", "protect"):
        nxm = kind == "nxm"
        for op in ("move", "aosa"):
            name = "ka10-indirect-" + kind + "-" + op
            source = reg.fixture(name, """
.text
.globl __start,seen_ac,seen_pc,seen_flags,alarm,entries,done_ac,done_word,skipped
__start:
    cono 4,10000
    move 1,vector
    movem 1,46
    movem 1,52
    move 1,final_vector
    movem 1,41
    cono 4,2024
    cono 4,200
    cono 0,%s
    move 0,terminal
    movei 7,%s
    move 1,linkword
    movem 1,2000
    %s
    jrst %s,user
user:
    movei 6,77
transfer: %s 6,@first
    aos 0,skipped
    %s
    jrst 4,0
first: .word 020000000+second
second: .word 027000000+0
terminal: .word 0
linkword: .word datum
vector: jsr handler
handler: .word 0
    movem 6,seen_ac
    hrrz 1,handler
    subi 1,transfer
    movem 1,seen_pc
    hlrz 1,handler
    andi 1,30000
    movem 1,seen_flags
    coni 0,status
    move 1,status
    andi 1,%s
    movem 1,alarm
    aos 0,entries
    cono 0,%s
    %s
    jrst 12,@handler
final_vector: jsr final_handler
final_handler: .word 0
    movem 6,done_ac
    move 1,datum
    movem 1,done_word
    jrst 4,0
.data
protection: .word 0
extended: .word 02000000000
status: .word 0
datum: .word 123
seen_ac: .word 0
seen_pc: .word -1
seen_flags: .word 0
alarm: .word 0
entries: .word 0
done_ac: .word 0
done_word: .word 0
skipped: .word 0
""" % ("5" if nxm else "3", "40000" if nxm else "2000",
                "jfcl 0,0" if nxm else "datao 0,protection", "0" if nxm else "1", op,
                "jrst final_handler+1" if nxm else ".word 0040000000000",
                "10000" if nxm else "20000", "10005" if nxm else "20003",
                "jfcl 0,0" if nxm else "datao 0,extended"))
            ac = "0" if op == "move" else "1"
            checks = ("entries=1", "seen_ac=" + ac,
                      "seen_pc=" + ("1" if op == "move" else "2"),
                      "seen_flags=" + ("0" if nxm else "10000"),
                      "alarm=" + ("10000" if nxm else "20000"),
                      "done_ac=" + ac, "done_word=173",
                      "skipped=" + ("1" if op == "move" else "0"))
            yield name, source, checks


def indirect_clock_fixtures(reg):
    """Natural 60 Hz PI breaks an open address chain; JEN retries it."""
    name = "ka10-indirect-clock"
    source = reg.fixture(name, """
.text
.globl __start,seen_ac,seen_pc,alarm,entries,done_ac
__start:
    cono 4,10000
    move 1,vector
    movem 1,50
    cono 4,2010
    cono 4,200
    movei 6,77
    cono 0,3004
transfer: move 6,@first
    movem 6,done_ac
    jrst 4,0
first: .word 020000000+second
second: .word 020000000+first
vector: jsr handler
handler: .word 0
    movem 6,seen_ac
    hrrz 1,handler
    subi 1,transfer
    movem 1,seen_pc
    coni 0,status
    move 1,status
    andi 1,3000
    movem 1,alarm
    aos 0,entries
    cono 0,5004
    movei 1,datum
    movem 1,second
    jrst 10,@handler
.data
datum: .word 123
status: .word 0
seen_ac: .word 0
seen_pc: .word -1
alarm: .word 0
entries: .word 0
done_ac: .word 0
""")
    yield name, source, ("seen_ac=77", "seen_pc=0", "alarm=3000",
                         "entries=1", "done_ac=173")
    name = "ka10-indirect-user-clock"
    source = reg.fixture(name, """
.text
.globl __start,seen_ac,seen_pc,seen_flags,alarm,entries,done_ac,done_flags,original
__start:
    cono 4,10000
    move 1,vector
    movem 1,50
    move 1,final_vector
    movem 1,41
    cono 4,2010
    cono 4,200
    hrli 3,user
    hrri 3,user+2000
    blt 3,user_last+2000
    datao 0,protection
    movei 6,77
    cono 0,3004
    jrst 1,user
user:
transfer: move 6,@first
    .word 0040000000000
    jrst 4,0
first: .word 020000000+second
second: .word 020000000+first
datum: .word 0123
user_last: .word 0
vector: jsr handler
handler: .word 0
    movem 6,seen_ac
    hrrz 1,handler
    subi 1,transfer
    movem 1,seen_pc
    hlrz 1,handler
    andi 1,30000
    movem 1,seen_flags
    coni 0,status
    move 1,status
    andi 1,3000
    movem 1,alarm
    aos 0,entries
    cono 0,5004
    movei 1,datum
    movem 1,second+2000
    jrst 12,@handler
final_vector: jsr final_handler
final_handler: .word 0
    movem 6,done_ac
    hlrz 1,final_handler
    andi 1,30000
    movem 1,done_flags
    move 1,second
    sub 1,[020000000+first]
    movem 1,original
    jrst 4,0
.data
protection: .word 02000
status: .word 0
seen_ac: .word 0
seen_pc: .word -1
seen_flags: .word 0
alarm: .word 0
entries: .word 0
done_ac: .word 0
done_flags: .word 0
original: .word -1
""")
    yield name, source, ("seen_ac=77", "seen_pc=0", "seen_flags=10000",
                         "alarm=3000", "entries=1", "done_ac=123",
                         "done_flags=10000", "original=0")


def instruction_fetch_fault_fixtures(reg):
    """Ordinary failed fetch: zero opcode or a discarded fetch with PI."""
    for kind in ("nxm", "protect"):
        name = "ka10-fetch-" + kind
        source = reg.fixture(name, """
.text
.globl __start,seen_pc,seen_flags,seen_trap,seen_ac,alarm,entries,done_ac
__start:
    cono 4,10000
    move 1,vector
    movem 1,41
    movei 1,777
    movem 1,40
    cono 0,0
    movei 6,77
    %s
    %s
vector: jsr handler
handler: .word 0
    movem 6,seen_ac
    hrrz 1,handler
    movem 1,seen_pc
    hlrz 1,handler
    andi 1,30000
    movem 1,seen_flags
    move 1,40
    movem 1,seen_trap
    coni 0,status
    move 1,status
    andi 1,30000
    movem 1,alarm
    aos 0,entries
    cono 0,30000
    movem 6,done_ac
    jrst 4,0
.data
protection: .word 0
status: .word 0
seen_pc: .word 0
seen_flags: .word 0
seen_trap: .word -1
seen_ac: .word 0
alarm: .word 0
entries: .word 0
done_ac: .word 0
""" % ("datao 0,protection" if kind == "protect" else "jfcl 0,0",
                "jrst 1,user\nuser: jrst 2000" if kind == "protect" else "jrst 0,40000"))
        yield name, source, ("seen_pc=" + ("2001" if kind == "protect" else "40001"),
            "seen_flags=" + ("10000" if kind == "protect" else "0"),
            "seen_trap=0", "seen_ac=77", "alarm=" + ("20000" if kind == "protect" else "10000"),
            "entries=1", "done_ac=77")
    name = "ka10-fetch-pending"
    source = reg.fixture(name, """
.text
.globl __start,seen_pc,seen_flags,seen_trap,seen_ac,alarm,entries,done_ac
__start:
    cono 4,10000
    move 1,vector
    movem 1,52
    move 1,uuovector
    movem 1,41
    movei 1,777
    movem 1,40
    cono 4,2004
    cono 4,200
    cono 0,5
    move 1,lastword
    movem 1,1776
    datao 0,protection
    movei 6,77
    jrst 1,user
user: jrst 1776
lastword: aosa 6,400000
vector: jsr handler
handler: .word 0
    movem 6,seen_ac
    hrrz 1,handler
    movem 1,seen_pc
    hlrz 1,handler
    andi 1,30000
    movem 1,seen_flags
    move 1,40
    movem 1,seen_trap
    coni 0,status
    move 1,status
    andi 1,30000
    movem 1,alarm
    aos 0,entries
    cono 0,30005
    movem 6,done_ac
    jrst 10,done
done: jrst 4,0
uuovector: jsr uuoerror
uuoerror: .word 0
    jrst 4,0
.block 1000
.word 0
.data
protection: .word 0400000000
status: .word 0
seen_pc: .word 0
seen_flags: .word 0
seen_trap: .word -1
seen_ac: .word 0
alarm: .word 0
entries: .word 0
done_ac: .word 0
""")
    yield name, source, ("seen_pc=2000", "seen_flags=10000", "seen_trap=777",
                         "seen_ac=1", "alarm=30000", "entries=1", "done_ac=1")


def blt_protection_fixtures(reg):
    """BLT aborts with the original AC/PC; JEN repeats prior writes."""
    cases = (("source", 0o1776, 0o1400, 2),
             ("destination", 0o1400, 0o1776, 2),
             ("source-first", 0o2000, 0o1400, 0),
             ("destination-first", 0o1400, 0o2000, 0),
             ("upper-readonly", 0o1400, 0o400000, 0))
    for kind, src, dst, completed in cases:
        name = "ka10-blt-protect-" + kind
        upper = kind == "upper-readonly"
        sp = src + 0o2000
        dp = 0o4000 if upper else dst + 0o2000
        # Lower segment covers 0..1777, relocated by 2000.
        # Upper segment block 128 maps to physical 4000 (offset 130).
        protection = (128 << 19) | (1 << 18) | (1 << 10) | (130 << 1) if upper else 0o2000
        extended = protection & ~(1 << 18) if upper else 0o2000002000
        values = dict(src=src, dst=dst, end=dst+2, s0=sp, s1=sp+1, s2=sp+2,
                      d0=dp, d1=dp+1, d2=dp+2, protection=protection, extended=extended)
        source = reg.fixture(name, """
.text
.globl __start,seen_ptr,seen_pc,seen_flags,alarm,entries,seen_first,seen_second,seen_third,done_ptr,done_first,done_second,done_third
__start:
    cono 4,10000
    move 1,vector
    movem 1,46
    move 1,final_vector
    movem 1,41
    cono 4,2020
    cono 4,200
    cono 0,3
    movei 1,123
    movem 1,{s0}
    movei 1,456
    movem 1,{s1}
    movei 1,765
    movem 1,{s2}
    movei 1,777
    movem 1,{d0}
    movem 1,{d1}
    movem 1,{d2}
    hrli 3,user
    hrri 3,user+2000
    blt 3,user_last+2000
    datao 0,protection
    hrli 3,{src}
    hrri 3,{dst}
    jrst 1,user
user:
transfer: blt 3,{end}
    .word 0040000000000
    jrst 4,0
user_last: .word 0
vector: jsr handler
handler: .word 0
    movem 3,seen_ptr
    hrrz 1,handler
    subi 1,transfer
    movem 1,seen_pc
    hlrz 1,handler
    andi 1,30000
    movem 1,seen_flags
    coni 0,status
    move 1,status
    andi 1,20000
    movem 1,alarm
    aos 0,entries
    move 1,{d0}
    movem 1,seen_first
    move 1,{d1}
    movem 1,seen_second
    move 1,{d2}
    movem 1,seen_third
    movei 1,321
    movem 1,{s0}
    datao 0,extended
    cono 0,20003
    jrst 12,@handler
final_vector: jsr final_handler
final_handler: .word 0
    movem 3,done_ptr
    move 1,{d0}
    movem 1,done_first
    move 1,{d1}
    movem 1,done_second
    move 1,{d2}
    movem 1,done_third
    jrst 4,0
.data
protection: .word 0{protection}
extended: .word 0{extended}
status: .word 0
seen_ptr: .word 0
seen_pc: .word -1
seen_flags: .word 0
alarm: .word 0
entries: .word 0
seen_first: .word 0
seen_second: .word 0
seen_third: .word 0
done_ptr: .word 0
done_first: .word 0
done_second: .word 0
done_third: .word 0
""".format(**{key: format(value, "o") for key, value in values.items()}))
        pair = "%o" % ((src << 18) | dst)
        checks = ("seen_ptr="+pair, "seen_pc=0", "seen_flags=10000", "alarm=20000", "entries=1",
                  "seen_first="+("123" if completed else "777"),
                  "seen_second="+("456" if completed else "777"), "seen_third=777",
                  "done_ptr="+pair, "done_first=321", "done_second=456", "done_third=765")
        yield name, source, checks


def pi_data_vector_fixtures(reg):
    """APR DATA/BLK vectors acknowledge or continue through the odd slot."""
    for op in ("datai", "datao", "blki", "blko"):
        for overflow in ((False, True) if op.startswith("blk") else (False,)):
            name = "ka10-pi-" + op + ("-overflow" if overflow else "")
            source = reg.fixture(name, """
.text
.globl __start,resumed,held,after,got,saved_delta,buffer,pointer,relocated
__start:
    cono 4,10000
    move 1,vector
    movem 1,50
    move 1,odd
    movem 1,51
    move 1,final_vector
    movem 1,41
    cono 4,2010
    cono 4,200
    movei 1,777
    movem 1,1400
    movei 1,123
    movem 1,3400
    hrli 3,user
    hrri 3,user+2000
    blt 3,user_last+2000
    datao 0,initial_protection
    cono 4,4010
interrupted:
    aos 0,resumed
    coni 4,after
    move 1,after
    andi 1,77777
    movem 1,after
    jrst 1,user
user:
    move 6,1400
    .word 0040000000000
    jrst 4,0
user_last: .word 0
vector: %s 0,%s
odd: jsr handler
handler: .word 0
    hrrz 1,handler
    subi 1,interrupted
    movem 1,saved_delta
    coni 4,held
    move 1,held
    andi 1,77777
    movem 1,held
    aos 0,got
    jrst 10,@handler
final_vector: jsr final_handler
final_handler: .word 0
    movem 6,relocated
    jrst 4,0
.data
initial_protection: .word 0
buffer: .word %s
pointer: .word %s+buffer-1
resumed: .word 0
held: .word 0
after: .word 0
got: .word 0
saved_delta: .word -1
relocated: .word 0
""" % (op, "pointer" if op.startswith("blk") else "buffer",
                "02000" if op.endswith("o") else "0777",
                "0777777000000" if overflow else "0777776000000"))
            checks = ("resumed=1", "after=210", "got="+("1" if overflow else "0"),
                      "held="+("4210" if overflow else "0"),
                      "saved_delta="+("0" if overflow else "777777777777"),
                      "buffer="+("2000" if op.endswith("o") else "0"),
                      "relocated="+("123" if op.endswith("o") else "777"),
                      "pointer="+("1055" if overflow else "777777001055" if op.startswith("blk") else "777776001054"))
            yield name, source, checks


def pi_user_data_vector_fixtures(reg):
    """Relocated USER/UIO transfers must access physical vector operands."""
    for overflow in (False, True):
        name = "ka10-pi-user-" + ("blki-overflow" if overflow else "datai")
        source = reg.fixture(name, """
.text
.globl __start,resumed,held,after,got,saved_delta,saved_flags,physical,relocated,pair,otherpair,done_flags
__start:
    cono 4,10000
    move 1,vector
    movem 1,50
    move 1,odd
    movem 1,51
    move 1,final_vector
    movem 1,41
    cono 4,2010
    cono 4,200
    movei 1,777
    movem 1,1400
    movei 1,123
    movem 1,3400
    move 1,initial_pair
    movem 1,1401
    movei 1,456
    movem 1,3401
    hrli 3,user
    hrri 3,user+2000
    blt 3,user_last+2000
    datao 0,protection
    hrli 1,14000
    hrri 1,user
    jrst 2,0(1)
user:
    cono 4,4010
interrupted:
    aos 0,local
    coni 4,local_after
    .word 0040000000000
    jrst 4,0
local: .word 0
local_after: .word 0
user_last: .word 0
vector: %s 0,%s
odd: jsr handler
handler: .word 0
    hrrz 1,handler
    subi 1,interrupted
    movem 1,saved_delta
    hlrz 1,handler
    andi 1,14000
    movem 1,saved_flags
    coni 4,held
    move 1,held
    andi 1,77777
    movem 1,held
    aos 0,got
    jrst 12,@handler
final_vector: jsr final_handler
final_handler: .word 0
    move 1,local+2000
    movem 1,resumed
    move 1,local_after+2000
    andi 1,77777
    movem 1,after
    move 1,1400
    movem 1,physical
    move 1,3400
    movem 1,relocated
    move 1,1401
    movem 1,pair
    move 1,3401
    movem 1,otherpair
    hlrz 1,final_handler
    andi 1,14000
    movem 1,done_flags
    jrst 4,0
.data
protection: .word 02000
initial_pair: .word 0777777001377
resumed: .word 0
held: .word 0
after: .word 0
got: .word 0
saved_delta: .word -1
saved_flags: .word 0
physical: .word -1
relocated: .word -1
pair: .word 0
otherpair: .word 0
done_flags: .word 0
""" % ("blki" if overflow else "datai", "1401" if overflow else "1400"))
        checks = ("resumed=1", "after=210", "got="+("1" if overflow else "0"),
                  "held="+("4210" if overflow else "0"),
                  "saved_delta="+("0" if overflow else "777777777777"),
                  "saved_flags="+("14000" if overflow else "0"),
                  "physical=0", "relocated=123", "pair="+("1400" if overflow else "777777001377"),
                  "otherpair=456", "done_flags=14000")
        yield name, source, checks


def ordinary_block_io_fixtures(reg):
    """Outside PI, a nonoverflow BLK skips and overflow does not."""
    for op in ("blki", "blko"):
        name = "ka10-ordinary-" + op
        source = reg.fixture(name, """
.text
.globl __start,first,second,third,fourth,nonoverflow,overflow,pair,after,relocated
__start:
    movei 1,777
    movem 1,1400
    movei 1,123
    movem 1,3400
    move 1,final_vector
    movem 1,41
    hrli 3,user
    hrri 3,user+2000
    blt 3,user_last+2000
    %s 0,pair
    aos 0,nonoverflow
    %s 0,pair
    aos 0,overflow
    move 1,pair
    movem 1,after
    jrst 1,user
user: move 6,1400
    .word 0040000000000
    jrst 4,0
user_last: .word 0
final_vector: jsr final_handler
final_handler: .word 0
    movem 6,relocated
    jrst 4,0
.data
first: .word %s
second: .word %s
third: .word 0777
fourth: .word 0777
pair: .word 0777776,,first-1
nonoverflow: .word 0
overflow: .word 0
after: .word 0
relocated: .word 0
""" % (op, op, "0" if op == "blko" else "0777", "02000" if op == "blko" else "0777"))
        checks = ("nonoverflow=0", "overflow=1", "first=0",
                  "second="+("2000" if op == "blko" else "0"), "third=777", "fourth=777",
                  "relocated="+("123" if op == "blko" else "777"), "after=1031", "pair=1031")
        yield name, source, checks
