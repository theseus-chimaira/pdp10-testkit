"""Explicit non-optimizing lowering contracts for historical KCC fixtures.

The original optimized assembly assertions remain in their source files.
These checks require the operation, call, memory access or representation
that is needed when the corresponding optimization is disabled. They are
not a compiler-output snapshot, and do not disable ISA or generic checks.
"""
import re


def rules(names, *patterns):
    return [(name, pattern) for name in names.split() for pattern in patterns]


LOAD = r"MOVE\s+[0-7]+,0\([0-7]+\)"
STORE = r"MOVEM\s+[0-7]+,0\([0-7]+\)"
CMP = r"(?:CAI|CAM)[A-Z]*\s"
CALL = r"PUSHJ\s+17,"
DIV = r"IDIV\s"
WIDE_DIV = r"SOJG\s+[0-7]+,%DIDIV"
ABS = (CMP, r"MOVN\s")
PAIR_LOAD = r"(?:DMOVE|MOVE)\s"
PAIR_STORE = r"(?:DMOVEM|MOVEM)\s"
ADJ = CALL + r"%ADJBPH"
RULES = {
    "abi-first-call-lifetime": rules("dies later predies lives", CALL+"sink", r"ADD\s")
        + rules("later predies", r"XOR\s") + rules("lives", r"MOVE\s+0?1[01],1$"),
    "abs-query-movm": rules("f g vf uf", *ABS),
    "abs-query-movm-extended": rules("lt le gt ge zgt zge zlt zle arr member arrms no_side no_volatile", *ABS)
        + rules("arrms", STORE) + rules("no_side", r"ADDI\s")
        + rules("no_volatile", r"MOVEI\s+[0-7]+,vv$"),
    "abs-store-movm": rules("mm ms_used ms_discard no_mm_used no_volatile ptr_load ptr_mm ptr_ms", *ABS)
        + rules("mm ms_used ms_discard no_mm_used no_volatile ptr_mm ptr_ms", STORE),
    "adjbp-helper": rules("addvar subone addone castaddone", ADJ),
    "adjbp-small-constant-pdp6": rules("f", ADJ, r"MOVEI\s+[0-7]+,2$"),
    "aoja-fold": rules("f", r"LDB\s", r"ADD\s", r"JRST\s", CMP),
    "bitwise-literal": rules("ior_low", r"IOR\s", r"MOVEI\s+[0-7]+,0?123456$")
        + rules("ior_high", r"IOR\s") + rules("and_low", r"AND\s", r"MOVEI\s+[0-7]+,0?777$")
        + rules("xor_low", r"XOR\s", r"MOVEI\s+[0-7]+,0?123$"),
    "cheap-optimizer-1-6": rules("addarg addone twice", r"ADD\s", LOAD)
        + rules("andarg", r"AND\s", LOAD) + rules("bitzero", r"TRNE\s")
        + rules("bithigh", r"AND\s", CMP) + rules("storezero storeones", STORE)
        + rules("complement", LOAD, r"SETCM\s"),
    "cheap-optimizer-final": rules("eqc nec ltc", CMP, r"MOVEI\s+[0-7]+,7$")
        + rules("csub", r"SUB\s") + rules("idx1 idx3", r"ADD\s", LOAD)
        + rules("asgn asadd casadd casand casor casxor", STORE)
        + rules("asadd casadd dupidx", r"ADD\s") + rules("casand dupand", r"AND\s")
        + rules("casor dupor", r"IOR\s") + rules("casxor", r"XOR\s")
        + rules("cmp_sc", CALL+"ret_sc", r"DPB\s", r"LDB\s", CMP),
    "cheap-optimizer-pass": rules("incp", r"AOS\s") + rules("decp", r"SOS\s")
        + rules("same_load", r"IMUL\s", r"MOVEI\s+[0-7]+,glob$")
        + rules("copy_store", r"ADD\s", STORE) + rules("pair_store", PAIR_LOAD, PAIR_STORE),
    "constant-branch-chain": rules("signed_chain unsigned_chain write_barrier pointer_barrier call_barrier escape_barrier", CMP, r"JRST\s")
        + rules("signed_chain unsigned_chain", r"MOVEM\s")
        + rules("call_barrier", CALL+"side"),
    "constant-negation-fold": rules("bump", r"LSH\s", r"SETCM\s", r"AND\s", r"IOR\s", STORE),
    "dead-local-store": rules("dead_scalar dead_wide live_wide volatile_wide addressed_wide used_result", PAIR_STORE)
        + rules("dead_scalar used_result", r"MOVEI\s+[0-7]+,0?12345$")
        + rules("live_wide", r"(?:MOVE|DMOVE)\s+[0-7]+,-1\(17\)"),
    "dead-store-fold": rules("f", STORE, r"ADD\s"),
    "dimode-div-minus-one": rules("divm1 modm1 modside", DIV, WIDE_DIV) + rules("modside", CALL+"source"),
    "dimode-div-one": rules("sq sr uq ur sideq usideq", DIV, WIDE_DIV)
        + rules("sideq", CALL+"source") + rules("usideq", CALL+"usource"),
    "dimode-low-mask-direct": rules("m2 m8", DIV, WIDE_DIV)
        + rules("mask rmask", r"AND\s"),
    "dimode-signed-div-power2": rules("d2 d8 d34", DIV, WIDE_DIV),
    "dimode-signed-mod-power2": rules("m2 m8 m34", DIV, WIDE_DIV),
    "dimode-sub-zero-fold": rules("ss us", r"SUB\s", r"TLNE\s", r"TLO\s"),
    "dimode-wide-fold": rules("l34 l35 l36 l70 r35 r36 r70", r"LSHC\s")
        + rules("ar35 ar70", r"ASHC\s") + rules("carry", r"ADD\s")
        + rules("borrow", r"SUB\s") + rules("comp", r"SETCA\s")
        + rules("negmin", r"MOVN\s") + rules("ceq clt", CMP),
    "dimode-zero-compare": rules("se sn re rn ue un", r"CAMN\s", r"CAME\s"),
    "direct-assignment-store": rules("put", r"MOVEI\s+[0-7]+,g$", STORE)
        + rules("global_store", r"AND\s", r"(?:MOVEM|DMOVEM)\s+[0-7]+,gd$")
        + rules("static_store", r"(?:MOVEM|DMOVEM)\s+[0-7]+,\$sd$")
        + rules("auto_store arg_store", PAIR_STORE, PAIR_LOAD),
    "direct-deref-tail": rules("direct", CALL+"foo$")
        + rules("indirect", CALL+r"0\([0-7]+\)$"),
    "double-store-forward": rules("forwarded", r"(?:DFSB\s|PUSHJ\s+17,__kcc_dfsub_rt_v62a)", PAIR_STORE, PAIR_LOAD)
        + rules("volatile_reload", r"MOVEI\s+[0-7]+,vd$", PAIR_LOAD, PAIR_STORE),
    "duplicate-andi-fold": rules("copy_cred", r"LSH\s", r"AND\s", r"IOR\s", STORE)
        + rules("narrower_mask", r"AND\s"),
    "gnu-packed-copy-stream-codegen": rules("f", r"LDB\s", r"DPB\s", r"ILDB\s", r"IDPB\s"),
    "halfword-memory-fold": rules("low lowreg", r"HRRZ\s") + rules("high highreg", r"HLRZ\s")
        + rules("shift18", r"LSH\s") + rules("lowreg highreg", STORE),
    "halfword-store-fold": rules("setr setl setrmem setlmem setlraw", r"IOR\s", STORE)
        + rules("setr setrmem", r"AND\s", r"HRRZ\s") + rules("setl setlmem setlraw", r"LSH\s"),
    "hllz-late-fold": rules("highmask", r"AND\s", LOAD),
    "hrlz-late-fold": rules("f g", r"HRRZ\s", r"LSH\s"),
    "identical-pure-fold": rules("add_self", r"ADD\s") + rules("sub_self", r"SUB\s")
        + rules("and_self", r"AND\s") + rules("or_self", r"IOR\s") + rules("xor_self xor_calls xor_volatile", r"XOR\s"),
    "indexed-store-forward": rules("forward", CALL+"source", STORE, LOAD, CALL+"sink"),
    "kcc-absolute-pointer-store-20261005": rules("test", r"MOVEI\s+[0-7]+,056$", r"MOVEI\s+[0-7]+,057$",
        r"MOVEI\s+[0-7]+,source_word$", LOAD, STORE),
    "late-skip-jump": rules("f", CMP, r"JRST\s", LOAD, r"ADD\s"),
    "left-half-constant-fold": rules("above_zero", r"TLC\s", CMP),
    "local-idempotent-cleanup-qimem": rules("$test_qi_arrays $test_qi_volatile", r"LDB\s", r"DPB\s", r"TRNE\s", r"TDOA\s", r"ANDI\s")
        + rules("main", CALL+"runtime_qimem_corners_all"),
    "loop-induction-address": rules("simple with_continue branch_calls body_write address_taken volatile_array stride_two labelled", CMP, r"ADD\s", PAIR_STORE)
        + rules("branch_calls", CALL+"use_word") + rules("byte_array", r"LDB\s", r"DPB\s"),
    "memory-result-fold": rules("f_add f_complex", r"ADD\s", STORE)
        + rules("f_and f_cand", r"AND\s", STORE) + rules("f_or f_cor", r"IOR\s", STORE)
        + rules("f_xor f_cxor", r"XOR\s", STORE) + rules("f_reg_call", CALL+"ext", r"ADD\s"),
    "redundant-shift-mask": rules("redundant needed", r"LSH\s", r"AND\s"),
    "register-overwrite-fold": rules("reverse_move", CALL+"zero_words")
        + rules("resolved_reverse", CALL+"put_sixbit", DIV) + rules("test", CALL+"sink", CMP),
    "return-fallthrough": rules("f", CALL+"h", r"JUMPE\s", r"POPJ\s"),
    "return-register-chain": rules("shift1 shift_add_self shift_add_other shift_xor", r"LSH\s")
        + rules("shift_add_self shift_add_other ash_add", r"ADD\s")
        + rules("shift_xor", r"XOR\s") + rules("ash_add", r"ASH\s"),
    "rotate-idiom": rules("rotv rot5 rotrv rotr5 rotvol rotsigned", r"LSH\s", r"IOR\s")
        + rules("rotsigned", r"ASH\s") + rules("rotvol", r"MOVEI\s+[0-7]+,vx$"),
    "sidiv-shared-edge-codegen": rules("f1 f2 f3 f4 f5", DIV),
    "signed-power2-div": rules("div1 mod1 div2 div8 mod8 div3", DIV),
    "signed-zero-compare": [(name, r"CAI"+op+r"\s+[0-7]+,0$") for name,op in
        (("ne0","N"),("lt0","L"),("le0","LE"),("gt0","G"),("ge0","GE"))],
    "store-forward-gap": rules("safe_gap memory_barrier call_barrier volatile_barrier", STORE, LOAD)
        + rules("call_barrier", CALL+"side") + rules("memory_barrier", r"MOVEI\s+[0-7]+,gh$"),
    "straight-const-prop": rules("chain reassignment call_barrier pointer_barrier volatile_barrier", CMP, r"MOVEM\s")
        + rules("call_barrier", CALL+"side") + rules("volatile_barrier", r"JUMPE\s"),
    "tail-memory-arg": rules("wrap", r"MOVEI\s+[0-7]+,rootvp$", LOAD, CALL+"target"),
    "terminal-commutative-ac1-codegen": rules("add_ab add_ba", r"ADD\s")
        + rules("and_ba", r"AND\s") + rules("or_ba", r"IOR\s") + rules("xor_ba", r"XOR\s")
        + rules("mul_ab mul_ba", r"IMUL\s") + rules("sub_ba usub_ba", r"SUB\s"),
    "terminal-return-fold": rules("half", r"LSH\s", LOAD) + rules("neg", r"MOVN\s")
        + rules("zero", r"MOVEI\s+1,0$"),
    "unsigned-constant-compare": rules("in_range less_than", r"TLC\s", CMP),
}
for cpu in ("pdp6", "ka10", "ki10"):
    RULES["adjbp-small-negative-"+cpu] = rules("m1 m2 m3 m4 m5", ADJ, r"MOVN\s")

# Canonical low35 representation is checked independently of optimized
# MOVSI selection, and the result-sign duplication must still be emitted.
LITERALS = {
    "b34m1": (0, (1 << 34)-1), "b34": (0, 1 << 34),
    "b35m1": (0, (1 << 35)-1), "b35": (1, 0), "b36": (2, 0),
    "b70": (1 << 35, 0), "b70m1": ((1 << 35)-1, (1 << 35)-1),
    "b70dec": (1 << 35, 0), "n70": (1 << 35, 0), "cast70": (1 << 35, 0),
}
RULES["dimode-wide-literal"] = rules(" ".join(LITERALS), r"TLNE\s+1,0?400000$", r"TLO\s+2,0?400000$")
for name, pair in LITERALS.items():
    for ac, value in enumerate(pair, 1):
        RULES["dimode-wide-literal"] += rules(name,
            r"MOVEI?\s+"+str(ac)+r",\[?0*"+format(value,"o")+r"\]?$")
RULES["dimode-wide-literal"] += rules("n70", r"MOVN\s")


def check(name, lines, machine, functions):
    if name not in RULES:
        return ["no unoptimized contract for "+name]
    bodies = functions(lines)
    errors = []

    def matches(fn, pattern):
        text = "\n".join(bodies.get(fn, []))
        return list(re.finditer(r"(?im)^\s*(?:%[A-Za-z0-9]+:\s*)?"+pattern, text))

    for fn, pattern in RULES[name]:
        if not matches(fn, pattern):
            errors.append(fn+": missing unoptimized "+pattern)

    def at_least(fn, pattern, count):
        if len(matches(fn, pattern)) < count:
            errors.append(fn+": expected at least %d occurrences of %s"%(count,pattern))

    # Side effects and volatile accesses may not disappear in either mode.
    if name == "identical-pure-fold":
        at_least("xor_calls", CALL+"side", 2)
        at_least("xor_volatile", LOAD, 2)
    if name == "abs-query-movm":
        at_least("vf", LOAD, 2)
    if name == "abs-query-movm-extended":
        at_least("no_volatile", LOAD, 2)
    if name == "abs-store-movm":
        at_least("no_volatile", LOAD, 2)
        at_least("no_mm_used", STORE, 2)
    if name == "double-store-forward":
        at_least("volatile_reload", r"MOVEI\s+[0-7]+,vd$", 2)
        body="\n".join(bodies.get("volatile_reload",[]))
        # The store and following independent address materialization/load.
        if not re.search(r"(?is)\bMOVEI\s+[0-7]+,vd\b.*?\b(?:DMOVEM|MOVEM)\s+.*?\bMOVEI\s+[0-7]+,vd\b.*?\b(?:DMOVE|MOVE)\s+[0-7]+,0\([0-7]+\)",body):
            errors.append("volatile_reload: lost ordered store and reload")
    if name == "dead-store-fold":
        at_least("f", STORE, 2)
    if name == "duplicate-andi-fold":
        at_least("narrower_mask", r"AND\s", 2)
    if name == "rotate-idiom":
        at_least("rotvol", LOAD, 2)
    if name == "kcc-absolute-pointer-store-20261005":
        at_least("test", r"MOVEI\s+[0-7]+,056$", 2)
        at_least("test", STORE, 2)
    if name == "sidiv-shared-edge-codegen" and machine == "pdp6":
        text="\n".join(lines)
        if len(re.findall(r"(?im)PUSHJ\s+17,%SIDH[0-7]+",text)) != 10:
            errors.append("PDP-6: missing signed-minimum division edge sites")
        if "%SIDN" in text:
            errors.append("obsolete per-site signed division body")
    return errors
