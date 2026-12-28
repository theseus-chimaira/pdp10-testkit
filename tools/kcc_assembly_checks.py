"""Stateful KCC assembly assertions preserved from legacy AWK regressions.

Each checker returns a list of failed original properties.  These checkers
operate on the complete assembly text, not on a partial instruction listing.
"""
import re
import os
from pathlib import Path

FUNCTION = re.compile(r"^(\$?[A-Za-z_][A-Za-z0-9_]*):$")
LOOP = re.compile(r"^%DIDIV[0-9]+L:")
LOOP_END = re.compile(r"^%DIDIV[0-9]+NS:")


def instruction(line):
    parts = line.strip().split(None, 1)
    return (parts[0].upper(), parts[1] if len(parts) > 1 else "") if parts else ("", "")


def div_one_scratch(lines):
    bodies=_functions(lines)
    return [err for name in ("sq","sr","uq","ur")
            for err in _di_loop_v66a(bodies.get(name,[]),name,name.endswith("r"))]


def div_reuse_bit_temp(lines):
    inside = False
    last = bit = compare = ""
    tlcs = 0
    for line in lines:
        if LOOP.match(line):
            inside = True
            continue
        if inside and LOOP_END.match(line):
            inside = False
        if not inside:
            continue
        op, args = instruction(line)
        if op == "MOVE":
            last = args.split(",", 1)[0]
            continue
        if op == "LSH" and re.search(r",-0?43$", args):
            bit = args.split(",", 1)[0]
            continue
        if op == "TLC" and re.search(r",0*400000$", args):
            tlcs += 1
            if tlcs == 2:
                compare = last
    return [] if bit and compare and bit == compare else ["divider comparison AC not reused"]


def mod_no_quotient(lines):
    fn = ""
    inside = False
    iori = dict.fromkeys(("sr", "ur"), 0)
    for line in lines:
        m = FUNCTION.match(line)
        if m and m.group(1) in iori:
            fn = m.group(1)
        if LOOP.match(line):
            inside = True
            continue
        if inside and LOOP_END.match(line):
            inside = False
            fn = ""
            continue
        if inside and fn in iori and instruction(line)[0] == "IORI":
            iori[fn] += 1
    bad = []
    if any(iori.values()):
        bad.append("quotient-state IORI in remainder loop")
    for name in ("sr", "ur"):
        started = found = spilled = False
        for line in lines:
            if line == name + ":":
                started = True
                continue
            if not started:
                continue
            if LOOP.match(line):
                found = True
                break
            if FUNCTION.match(line):
                break
            if instruction(line)[0] in ("PUSH", "POP"):
                spilled = True
        if not found or spilled:
            bad.append(name + " does not use register-resident remainder path")
    return bad


def div_helper_cost(lines):
    code = {}
    fn = ""
    calls = 0
    for line in lines:
        m = FUNCTION.match(line)
        if m:
            fn = m.group(1)
            continue
        if fn in ("d1", "d2", "d4", "d8") and re.match(r"^[ \t]+[A-Za-z]", line):
            code[fn] = code.get(fn, 0) + 1
        if re.search(r"pushj.*__kcc_divdi3", line, re.I):
            calls += 1
    try:
        valid = (code["d1"] > code["d2"] and
                 code["d4"] < code["d1"] * 4 and
                 code["d8"] < code["d1"] * 8 and calls == 14)
    except KeyError:
        valid = False
    return [] if valid else ["divider inline/helper cost and call counts"]


def div_helper_selection(lines):
    """Preserve inline/helper choices and required installed runtime symbols."""
    bodies = {}
    current = ""
    for line in lines:
        m = FUNCTION.match(line)
        if m:
            current = m.group(1)
        elif current in ("one", "two", "mix", "utwo"):
            bodies.setdefault(current, []).append(line)
    body = {name: "\n".join(bodies.get(name, []))
            for name in ("one", "two", "mix", "utwo")}
    errors = []
    if "%DIDIV" not in body["one"] or "__kcc_divdi3" in body["one"]:
        errors.append("single division must be inline")
    if len(re.findall(r"pushj.*__kcc_divdi3", body["two"], re.I)) != 2:
        errors.append("two divisions must use two shared signed helpers")
    if "%DIDIV" not in body["mix"] or re.search(
            r"pushj.*__kcc_.*di3", body["mix"], re.I):
        errors.append("combined quotient/remainder must be inline")
    if len(re.findall(r"pushj.*__kcc_udivdi3", body["utwo"], re.I)) != 2:
        errors.append("two unsigned divisions must use two shared helpers")
    root = Path(os.environ.get("PDP10_PREFIX", "/usr/local")) / "lib/kcc"
    symbols = ("__kcc_divdi3", "__kcc_moddi3",
               "__kcc_udivdi3", "__kcc_umoddi3")
    for cpu in ("pdp6", "ka10", "ks10"):
        runtime = root / (cpu + "rt.s")
        try:
            text = runtime.read_text()
        except OSError:
            errors.append("runtime source unavailable: " + str(runtime))
            continue
        for symbol in symbols:
            if re.search(r"(?m)^" + symbol + r":", text) is None:
                errors.append(cpu + " runtime missing " + symbol)
    return errors


def direct_assignment_store(lines, machine):
    text = "\n".join(lines)
    stores = (
        re.search(r"(?im)^\s*movem\s+[1-7],gd$", text) and
        re.search(r"(?im)^\s*movem\s+[1-7],gd\+1$", text))
    double = re.search(r"(?im)^\s*dmovem\s+[1-7],gd$", text)
    if machine in ("pdp6", "ka10"):
        return [] if stores else ["missing MOVEM pair required on " + machine]
    if machine in ("ki10", "ks10"):
        return [] if double else ["missing DMOVEM required on " + machine]
    return ["unsupported processor for direct-store assertion: " + machine]


CHECKS = {
    "dimode-div-one-scratch": div_one_scratch,
    "dimode-div-reuse-bit-temp": div_reuse_bit_temp,
    "dimode-mod-no-quotient": mod_no_quotient,
    "dimode-div-helper-cost": div_helper_cost,
    "dimode-div-helper-selection": div_helper_selection,
    "direct-assignment-store": direct_assignment_store,
}


def failures(name, asm, machine=None, optname=None):
    if name.startswith("legacy-noopt-v66g/"):
        if optname != "noopt":
            return ["explicit unoptimized mode required"]
        from kcc_noopt_policy_v66g import check
        return check(name.split("/", 1)[1], asm.splitlines(), machine, _functions)
    if name not in CHECKS:
        return ["unknown KCC assembly checker " + name]
    if name in ("direct-assignment-store", "cheap-optimizer-pass",
                "sidiv-shared-edge"):
        if machine is None:
            return ["processor not supplied for " + name]
        return CHECKS[name](asm.splitlines(), machine)
    if name == "adjbp-shared-scratch-v66g":
        if optname not in ("opt", "noopt"):
            return ["optimization mode required"]
        return _adjbp_shared_scratch_v66g(asm.splitlines(), optname)
    if name in _POWER2_MODE_CHECKS:
        if optname not in ("opt", "noopt"):
            return ["optimization mode not supplied for " + name]
        return _power2_mode_v66b(asm.splitlines(),name,optname)
    return CHECKS[name](asm.splitlines())


def _functions(lines):
    bodies = {}
    name = None
    for line in lines:
        match = FUNCTION.match(line)
        if match:
            name = match.group(1)
            bodies.setdefault(name, [])
        elif name is not None:
            bodies[name].append(line)
    return bodies


def _has(lines, pattern):
    return re.search(pattern, "\n".join(lines), re.I | re.M) is not None


def _legacy_addsub(lines):
    bodies = _functions(lines)
    return [] if (sum(bool(line.strip()) for line in bodies.get("addpair", [])) <= 30
                  and "subpair" in bodies and "sub_store_mem" in bodies) else [
                      "addpair exceeds 30 nonblank lines or sub functions absent"]


def _legacy_corpus(lines):
    num = 0
    prev_zero = None
    instr_count = 0
    for line in lines:
        op, args = instruction(line)
        if op == "MOVE":
            fields = [a.strip() for a in args.split(",")]
            if len(fields) == 2 and fields[0] == fields[1]:
                return ["redundant MOVE AC,AC"]
        if prev_zero and op in ("SETZ", "SETCA", "MOVEI"):
            if args.split(",", 1)[0].strip() == prev_zero:
                return ["clearing instruction immediately overwritten"]
        prev_zero = args.split(",", 1)[0].strip() if op == "SETZ" else None
        if re.match(r"^(MOVE|MOVEM|SETZ|ADD|SUB|IMUL|AND|IOR|XOR|LSHC|ASHC|CAM|JUMP)", op):
            instr_count += 1
    return [] if instr_count > 40 else ["corpus fewer than 41 selected instructions"]


def _legacy_loop(lines):
    bodies = _functions(lines)
    errors = []
    for name in ("simple", "with_continue"):
        body = bodies.get(name, [])
        if not _has(body, r"addi\s+0?1[0-4],1"):
            errors.append(name + ": missing preserved induction pointer increment")
        bases = sum(bool(re.search(r"movei\s+[0-7]+,-[0-9]+\(17\)", line, re.I)) for line in body)
        if bases > 1:
            errors.append(name + ": rebuilt array base")
    for name in ("body_write", "address_taken", "volatile_array", "byte_array",
                 "stride_two", "labelled", "branch_calls"):
        if _has(bodies.get(name, []), r"addi\s+[0-7]+,1"):
            errors.append(name + ": invalid induction strength reduction")
    return errors


def _legacy_reverse(lines):
    bodies = _functions(lines)
    errors = []
    for name in ("reverse_move", "resolved_reverse"):
        prev = ""
        for line in bodies.get(name, []):
            if (re.search(r"^\s*move\s+2,1\s*$", prev, re.I) and
                    re.search(r"^\s*move\s+1,2\s*$", line, re.I)):
                errors.append(name + ": reversed register copies")
            prev = line
    if not _has(lines, r"jrst\s+sink\s*$"):
        errors.append("tail call to sink missing")
    return errors


def _legacy_preserved_blt(lines):
    """Check the same save/restore spans on both stack instruction ISAs.

    PDP-6 uses ADD/SUB of a word containing equal left and right
    halves instead of ADJSP. Leading octal zeros do not change an AC.
    Require the ordered triples, not unrelated instructions elsewhere.
    """
    bodies = _functions(lines)
    errors = []
    for name, count, base, end in (("keep4", "10", "7", "4"),
                                   ("keep4_auto", "5", "4", "1")):
        body = bodies.get(name, [])
        ins = [(op, args.replace(" ", "")) for op, args in
               map(instruction, body) if op]
        alloc = (r"^\s*adjsp\s+0*17,0*" + count + r"\s*$|"
                 r"^\s*add\s+0*17,\[0*" + count + r",,0*" +
                 count + r"\]\s*$")
        release = (r"^\s*adjsp\s+0*17,-0*" + count + r"\s*$|"
                   r"^\s*sub\s+0*17,\[0*" + count + r",,0*" +
                   count + r"\]\s*$")
        save = [("MOVEI", r"0+,-0*" + base + r"\(0*17\)"),
                ("HRLI", r"0+,0*10"),
                ("BLT", r"0+,-0*" + end + r"\(0*17\)")]
        restore = [("MOVEI", r"0+,0*10"),
                   ("HRLI", r"0+,-0*" + base + r"\(0*17\)"),
                   ("BLT", r"0+,0*13")]
        def matches(seq):
            return [i for i in range(len(ins)-len(seq)+1)
                    if all(op == actual and re.fullmatch(pattern, args)
                           for (op, pattern), (actual, args)
                           in zip(seq, ins[i:]))]
        starts, ends = matches(save), matches(restore)
        if len(starts)!=1 or len(ends)!=1 or starts[0]>=ends[0]:
            errors.append(name + ": wrong BLT save/restore span or order")
        allocations = [i for i,(op,args) in enumerate(ins)
                       if re.fullmatch(alloc, op + " " + args, re.I)]
        releases = [i for i,(op,args) in enumerate(ins)
                    if re.fullmatch(release, op + " " + args, re.I)]
        if (len(allocations)!=1 or len(releases)!=1 or
                len(starts)!=1 or len(ends)!=1 or
                not allocations[0]<starts[0]<ends[0]<releases[0]):
            errors.append(name + ": wrong fixed stack allocation/release order")
        if _has(body, r"^\s*(?:push\s+0*17,0*1[0-3]|move\s+0*1[0-3],-)"):
            errors.append(name + ": redundant individual preserved AC save/restore")
    body = bodies.get("keep3", [])
    for reg in ("10","11","12"):
        if not _has(body, r"^\s*move\s+0*" + reg + r",-"):
            errors.append("keep3: missing restore of AC" + reg)
    if _has(body, r"^\s*blt\s+"):
        errors.append("keep3: unexpected BLT")
    return errors


CHECKS.update({
    "dimode-addsub-registers": _legacy_addsub,
    "dimode-corpus-survey": _legacy_corpus,
    "loop-induction-address": _legacy_loop,
    "register-overwrite-fold": _legacy_reverse,
    "preserved-blt": _legacy_preserved_blt,
})


def _legacy_memory_result(lines):
    text = "\n".join(lines)
    errors = []
    for op in ("addb", "andb", "iorb", "xorb"):
        if not re.search(r"(?im)^\s*" + op + r"\s+[0-9]+,", text):
            errors.append("missing " + op)
    for op, target in (("andb", "b"), ("iorb", "c"), ("xorb", "d")):
        if not re.search(r"(?im)^\s*" + op + r"[^\n]*" + target, text):
            errors.append(op + " constant fold missing")
    functions = _functions(lines)
    if _has(functions.get("f_complex", [])[:8], r"^\s*addb\s+"):
        errors.append("nonleaf direct ADDB")
    reg = functions.get("f_reg_call", [])
    if not _has(reg, r"^\s*addb\s+[0-9]+,0?10(?:\s|$)"):
        errors.append("AC10 ADDB missing")
    if _has(reg, r"^\s*addb\s+[0-9]+,0\(0?10\)"):
        errors.append("indexed ADDB instead of AC10")
    if re.search(r"(?im)^\s*movem\s+[0-9]+,(?:b|c|d)(?:[^A-Za-z0-9_]|$)", text):
        errors.append("compound assignment still emits MOVEM")
    return errors


def _legacy_scratch_member(lines):
    funcs = _functions(lines)
    errors = []
    for name in ("member_delta", "pointer_member_delta", "second_pair",
                 "stack_byte_postinc"):
        if _has(funcs.get(name, []), r"push\s+17,0*16|move\s+16,"):
            errors.append(name + " uses AC16 scratch")
    if not _has(funcs.get("stack_byte_postinc", []), r"ibp"):
        errors.append("stack byte postincrement missing IBP")
    for pattern in (r"push\s+17,0*16", r"move\s+16,", r"pushj"):
        if not _has(funcs.get("indirect_call", []), pattern):
            errors.append("indirect_call missing " + pattern)
    for pattern in (r"push\s*17,0*16", r"move\s*16,0\(17\)"):
        if not _has(funcs.get("unsigned_divide", []), pattern):
            errors.append("unsigned_divide missing " + pattern)
    return errors


CHECKS.update({
    "memory-result-fold": _legacy_memory_result,
    "scratch-member-elision": _legacy_scratch_member,
})


def _legacy_double_store(lines):
    bodies = _functions(lines)
    forwarded = bodies.get("forwarded", [])
    vol = bodies.get("volatile_reload", [])
    # In KI10 mode the backend uses DMOVEM/DMOVE; otherwise it uses
    # the scalar pair. Infer the architecture from the emitted store form.
    ki10 = _has(vol, r"dmovem\s+[1-7],vd")
    state = 0
    saved = first = ""
    found = False
    for line in forwarded:
        op, arg = instruction(line)
        fields = arg.split(",", 1)
        if len(fields) != 2:
            if state:
                state = 0
            continue
        dst, src = fields
        if ki10:
            if op == "DMOVEM" and src == "-1(17)":
                saved, state = dst, 1
            elif state == 1 and op == "DMOVE" and src == saved:
                found, state = True, 0
            else:
                state = 0
        elif op == "MOVEM" and src == "-1(17)":
            saved, state = dst, 1
        elif state == 1 and op == "MOVEM" and src == "0(17)" and dst.isdigit() and saved.isdigit() and int(dst) == int(saved) + 1:
            state = 2
        elif state == 2 and op == "MOVE" and src == saved:
            first, state = dst, 3
        elif state == 3 and op == "MOVE" and src.isdigit() and saved.isdigit() and first.isdigit() and dst.isdigit() and int(src) == int(saved) + 1 and int(dst) == int(first) + 1:
            found, state = True, 0
        else:
            state = 0
    errors = [] if found else ["forwarded: pair store-reload forwarding absent"]
    patterns = ([r"dmovem\s+[1-7],vd", r"movei\s+[1-7],vd",
                 r"dmove\s+[1-7],0\([1-7]\)"] if ki10 else
                [r"movem\s+[1-7],vd", r"movem\s+[1-7],vd\+1",
                 r"movei\s+[1-7],vd", r"move\s+[1-7],0\([1-7]\)",
                 r"move\s+[1-7],1\([1-7]\)"])
    for p in patterns:
        if not _has(vol, p):
            errors.append("volatile_reload: missing " + p)
    return errors


CHECKS["double-store-forward"] = _legacy_double_store


def _legacy_identical(lines):
    bodies = _functions(lines)
    errors = []
    expected = {
        "add_self": ([r"^\s*lsh\s+1,0?1"], [r"^\s*(?:move|add)\s+"]),
        "sub_self": ([r"^\s*setz\s+1,"], [r"^\s*(?:move|sub|xor)\s+"]),
        "xor_self": ([r"^\s*setz\s+1,"], [r"^\s*(?:move|sub|xor)\s+"]),
        "and_self": ([], [r"^\s*(?:move|and|ior)\s+"]),
        "or_self": ([], [r"^\s*(?:move|and|ior)\s+"]),
    }
    for name, (required, forbidden) in expected.items():
        for pattern in required:
            if not _has(bodies.get(name, []), pattern):
                errors.append(name + " missing " + pattern)
        for pattern in forbidden:
            if _has(bodies.get(name, []), pattern):
                errors.append(name + " retained " + pattern)
    if sum(bool(re.search(r"^\s*pushj\s+17,side", l, re.I))
           for l in bodies.get("xor_calls", [])) != 2:
        errors.append("xor_calls side-effect count != 2")
    if sum(bool(re.search(r"^\s*move\s+[0-7]+,0\([0-7]+\)", l, re.I))
           for l in bodies.get("xor_volatile", [])) < 2:
        errors.append("xor_volatile access count < 2")
    return errors


def _legacy_cheap_pass(lines, machine):
    bodies = _functions(lines)
    errors = []
    for name, req, bad in (
        ("incp", r"^\s*aos\s+1,", r"^\s*move\s+1,"),
        ("decp", r"^\s*sos\s+1,", r"^\s*move\s+1,")):
        if not _has(bodies.get(name, []), req):
            errors.append(name + " missing " + req)
        if _has(bodies.get(name, []), bad):
            errors.append(name + " retained final MOVE")
    if _has(bodies.get("same_load", []), r"^\s*add\s+[0-9]+,glob"):
        errors.append("same_load rereads glob")
    previous = ""
    for line in bodies.get("copy_store", []):
        if (_has([previous], r"^\s*move\s+[0-9]+,[0-9]+\s*$")
                and _has([line], r"^\s*movem\s+")):
            errors.append("copy_store MOVE temporary followed by MOVEM")
        previous = line
    if machine in ("ki10", "ks10"):
        for op in ("DMOVE", "DMOVEM"):
            if not _has(bodies.get("pair_store", []), r"^\s*" + op + r"\s+"):
                errors.append("pair_store missing " + op)
    return errors


CHECKS.update({
    "identical-pure-fold": _legacy_identical,
    "cheap-optimizer-pass": _legacy_cheap_pass,
})


def _assert_patterns(bodies, specs):
    errors = []
    for fn, required, forbidden in specs:
        text = bodies.get(fn, [])
        for pattern in required:
            if not _has(text, pattern):
                errors.append(fn + ": missing " + pattern)
        for pattern in forbidden:
            if _has(text, pattern):
                errors.append(fn + ": forbidden " + pattern)
    return errors


def _legacy_cheap_six(lines):
    bodies = _functions(lines)
    specs = [
        ("addarg", [r"^\s*add\s+1,2"], [r"^\s*move\s+3,2"]),
        ("andarg", [r"^\s*and\s+1,2"], []),
        ("addone", [r"^\s*addi\s+1,1"], [r"^\s*movei\s+[0-9]+,1"]),
        ("bitzero", [r"^\s*trn[en]\s+1,0?777"], [r"^\s*(?:andi|cai)"]),
        ("bithigh", [r"^\s*tln[en]\s+1,0?777000"], [r"^\s*(?:andi|cai)"]),
        ("storezero", [r"^\s*setzb\s+1,"], [r"^\s*move\s+1,"]),
        ("storeones", [r"^\s*setob\s+1,"], [r"^\s*seto\s+1"]),
        ("complement", [r"^\s*setcm\s+1,0\(1\)"],
         [r"^\s*move\s+[0-9]+,0\(1\)"]),
    ]
    errors = _assert_patterns(bodies, specs)
    if not (_has(bodies.get("twice", []), r"^\s*add\s+([0-9]+),\1")
            or _has(bodies.get("twice", []), r"^\s*lsh\s+[0-9]+,1")):
        errors.append("twice not folded to one-register doubling")
    return errors


def _legacy_cheap_final(lines):
    bodies = _functions(lines)
    specs = []
    for name in ("eqc", "nec", "ltc"):
        specs.append((name, [r"^\s*cai[a-z]*\s+[0-7]+,7"],
                      [r"^\s*(?:movei|movni)\s+[0-7]+,7"]))
    specs += [
        ("csub", [r"^\s*movn\s+1,1", r"^\s*addi\s+1,7"], [r"^\s*sub\s+"]),
        ("idx1", [r"^\s*move\s+1,1\([0-7]+\)"], [r"^\s*addi\s+"]),
        ("idx3", [r"^\s*move\s+1,3\([0-7]+\)"], [r"^\s*addi\s+"]),
        ("asgn", [r"^\s*movem\s+2,0\(1\)", r"^\s*move\s+1,2"],
         [r"^\s*move\s+1,3"]),
        ("asadd", [r"^\s*movem\s+[0-7]+,0\(1\)", r"^\s*move\s+1,[0-7]+"], []),
        ("dupidx", [r"^\s*lsh\s+1,1"], []),
        ("cmp_sc", [r"^\s*move\s+2,0?10", r"^\s*lsh\s+2,0?33",
                    r"^\s*ash\s+2,-0?33"], [r"^\s*trne\s+0?10,0?400"]),
    ]
    for name, opcode in (("casadd", "addb"), ("casand", "andb"),
                         ("casor", "iorb"), ("casxor", "xorb")):
        specs.append((name, [r"^\s*" + opcode + r"\s+2,0\(1\)",
                             r"^\s*move\s+1,2"], [r"^\s*move\s+3,2"]))
    errors = _assert_patterns(bodies, specs)
    for name in ("dupidx", "dupand", "dupor"):
        p = (r"^\s*move\s+[0-7]+,0\([0-7]+\)" if name == "dupidx"
             else r"^\s*move\s+1,0\([0-7]+\)")
        count = sum(bool(re.search(p, l, re.I)) for l in bodies.get(name, []))
        if count != 1:
            errors.append(name + ": indexed load count " + str(count))
    return errors


CHECKS.update({
    "cheap-optimizer-1-6": _legacy_cheap_six,
    "cheap-optimizer-final": _legacy_cheap_final,
})


def _trimmed(lines):
    return [line.strip() for line in lines]


def _check_duplicate_tlz(lines):
    prev = ""
    for current in _trimmed(lines):
        if re.match(r"(?i)^tlz\s+", current) and current == prev:
            return ["consecutive identical TLZ"]
        prev = current
    return []


def _check_duplicate_sign_extension(lines):
    stripped = _trimmed(lines)
    for at in range(0, len(stripped) - 5):
        first = stripped[at:at + 3]
        second = stripped[at + 3:at + 6]
        if (first == second
                and re.match(r"(?i)^(TRNE|TLNE)\s+", first[0])
                and re.match(r"(?i)^TDOA\s+", first[1])
                and re.match(r"(?i)^ANDI\s+", first[2])):
            return ["duplicate signed-extension triple"]
    return []


def _check_self_move(lines):
    for op, args in map(instruction, lines):
        if op == "MOVE":
            parts = [p.strip() for p in args.split(",")]
            if len(parts) == 2 and re.fullmatch("[0-7]+", parts[0]) and parts[0] == parts[1]:
                return ["self MOVE survived"]
    return []


def _check_zero_immediate(lines):
    return (["zero immediate arithmetic survived"] if
            _has(lines, r"^\s*(?:addi|subi|iori|xori)\s+[0-7]+,0(?:\s|$)") else [])


CHECKS.update({
    "cleanup-duplicate-tlz": _check_duplicate_tlz,
    "cleanup-sign-extension": _check_duplicate_sign_extension,
    "cleanup-self-move": _check_self_move,
    "cleanup-zero-immediate": _check_zero_immediate,
})


def _packed_internal_stream(lines):
    # A full middle byte needs IDPB, not a read/modify/write ILDB.
    # Require one pointer and two advances in each three-byte access.
    errors = []
    bodies = _functions(lines)
    for name in ("rds", "rdb", "wrs", "wrb"):
        body = bodies.get(name, [])
        setup = re.findall(r"(?im)^\s*move\s+([0-7]+),\[POINT 9,\$" + name[-1] + r",8\]$", "\n".join(body))
        ops = [(op, args.rsplit(",", 1)[-1]) for op, args in map(instruction, body)
               if op in ("LDB", "ILDB", "DPB", "IDPB", "IBP")]
        expected = (["LDB", "ILDB", "ILDB"] if name.startswith("r")
                    else ["LDB", "DPB", "IDPB", "ILDB", "DPB"])
        if len(setup) != 1 or [op for op, _ in ops] != expected or any(
                int(reg, 8) != int(setup[0], 8) for _, reg in ops
                if re.fullmatch(r"[0-7]+", reg)) or any(
                    not re.fullmatch(r"[0-7]+", reg) for _, reg in ops):
            errors.append(name + ": broken three-byte pointer stream")
        if name.startswith("w"):
            if not _has(body, r"^\s*andi\s+16,0?760$"):
                errors.append(name + ": missing leading neighbor-bit preservation")
            if not _has(body, r"^\s*andi\s+16,0?" + ("17" if name == "wrs" else "77") + "$"):
                errors.append(name + ": missing trailing neighbor-bit preservation")
    return errors


def _adjbp_stack_abi(lines):
    """The local PDP-6 helper operates on caller slots, not AC1."""
    text = "\n".join(lines)
    errors = []
    if len(re.findall(r"(?im)^%ADJBPH:$", text)) != 1:
        return ["expected exactly one ADJBPH helper"]
    calls, helper = text.split("%ADJBPH:", 1)
    pattern = (r"(?im)^\s*ADD\s+17,\[2,,2\]$\n"
               r"(?:(?!^\s*(?:ADD|SUB|PUSHJ)\s+17,).*\n)*?"
               r"\s*PUSHJ\s+17,%ADJBPH$\n"
               r"\s*MOVE\s+[0-7]+,0\(17\)$\n"
               r"\s*SUB\s+17,\[2,,2\]$")
    marshalling = re.findall(pattern, calls)
    ncall = len(re.findall(r"(?im)^\s*PUSHJ\s+17,%ADJBPH$", calls))
    if len(marshalling) != ncall:
        errors.append("each ADJBPH call must consume exactly two caller slots")
    for block in marshalling:
        for slot in ("-1", "0"):
            if not re.search(r"(?im)^\s*MOVEM\s+[0-7]+," + slot + r"\(17\)$", block):
                errors.append("missing caller operand slot " + slot)
    for op in ("ADD", "SUB"):
        if len(re.findall(r"(?im)^\s*" + op + r"\s+17,\[3,,3\]$", helper)) != 1:
            errors.append("unbalanced three-word helper frame")
    for reg, slot in ((13, -2), (14, -1)):
        for op in ("MOVEM", "MOVE"):
            if len(re.findall(r"(?im)^\s*(?:%[A-Za-z0-9]+:\s*)?" + op + r"\s+" + str(reg) + "," + str(slot) + r"\(17\)$", helper)) != 1:
                errors.append("%s AC%d in slot %d missing or duplicated" % (op, reg, slot))
    for pattern in (r"\bHLRZ\s+13,-4\(17\)", r"\bMOVE\s+13,-5\(17\)",
                    r"\bHRRM\s+13,-4\(17\)", r"\bIBP\s+-4\(17\)"):
        if not re.search(pattern, helper, re.I):
            errors.append("missing stack operand access: " + pattern)
    if re.search(r"(?im)^\s*(?:%[A-Za-z0-9]+:\s*)?[A-Z]+\s+0?1,", helper):
        errors.append("helper must not clobber AC1")
    return errors


def _adjbp_shared_scratch_v66g(lines, mode):
    # Optimized g increments by IBP; -n retains the general adjustment.
    errors = _adjbp_stack_abi(lines)
    text = "\n".join(lines)
    calls = len(re.findall(r"(?im)^\s*PUSHJ\s+17,%ADJBPH$", text))
    if calls != (2 if mode == "opt" else 3):
        errors.append("unexpected number of shared ADJBPH calls")
    return errors


CHECKS["adjbp-shared-scratch-v66g"] = lambda lines: ["optimization mode required"]


CHECKS["gnu-packed-internal-stream"] = _packed_internal_stream


def _direct_abi_pairs(lines):
    bodies = _functions(lines)
    errors = []
    for name in ("add71", "id71", "sub71", "and71", "or71",
                 "xor71", "mul71"):
        body = bodies.get(name, [])
        if _has(body, r"^\s*push\s+17,16|^\s*move\s+16,0\(17\)"):
            errors.append(name + " unnecessary AC16 spill")
    if not _has(bodies.get("add71", []), r"DIADD"):
        errors.append("add71 missing DIADD")
    for name in ("add71", "id71", "mul71"):
        if _has(bodies.get(name, []), r"movem.*-1\(17\)"):
            errors.append(name + " unexpected stack pair snapshot")
    if _has(bodies.get("add71", []), r"movei.*-.*\(17\)"):
        errors.append("add71 builds unnecessary stack address")
    for name in ("twice71", "change71", "call71"):
        if not _has(bodies.get(name, []), r"movem.*-1\(17\)"):
            errors.append(name + " missing necessary stack preservation")
    return errors


CHECKS.update({
    "dimode-direct-abi-pairs": _direct_abi_pairs,
})


def _shared_fixed_epilogue(lines):
    bodies = _functions(lines)
    # GAS long-name output prefixes static C identifiers with '$'.
    names = [name for name in ("multi_return", "$multi_return")
             if name in bodies]
    if len(names) != 1:
        return ["missing or ambiguous multi_return identity"]
    body = bodies[names[0]]
    returns = [i for i,line in enumerate(body)
               if re.fullmatch(r"(?i)\s*(?:popj\s+0*17,|jrst\s+0\(0*6\))\s*", line)]
    if len(returns) != 1:
        return ["fixed-frame function requires exactly one epilogue"]
    labels = [(i, line[:-1]) for i,line in enumerate(body[:returns[0]])
              if re.fullmatch(r"%L[0-9]+:",line)]
    if len(labels) < 4:
        return ["shared epilogue or conditional return labels missing"]
    _, label = labels[-1]
    # The final computation may fall through or jump to the epilogue.
    # It cannot substitute for one of the three conditional returns.
    last_body, _ = labels[-2]
    incoming = set()
    block = "<entry>"
    for line in body[:last_body]:
        if re.fullmatch(r"%L[0-9]+:", line):
            block = line
        elif re.fullmatch(r"(?i)\s*jrst\s+"+re.escape(label)+r"\s*",line):
            incoming.add(block)
    # Three conditional return paths in this fixture. Duplicate
    # branches in one unoptimized basic block count only once.
    if len(incoming) < 3:
        return ["early returns lack branches to actual shared epilogue"]
    return []


def _packed_static_point(lines):
    """A real POINT initializer targeting the private backing object."""
    text = "\n".join(lines)
    labels = re.findall(r"(?m)^(\$?g):\s*$", text)
    if len(labels) != 1:
        return ["missing or ambiguous packed static object g"]
    label = labels[0]
    for declaration in re.finditer(r"(?im)^\s*\.(?:globl|global|extern)\s+([^;\n]+)", text):
        if label in (symbol.strip() for symbol in declaration.group(1).split(",")):
            return ["packed static object exported or declared external"]
    if not re.search(r"(?im)^\s*\.word\s+POINT\s+1,"+
                     re.escape(label)+r",5\s*$",text):
        return ["missing one-bit POINT initializer at offset 5 in g"]
    return []


CHECKS["gnu-packed-static-point"] = _packed_static_point


CHECKS["shared-fixed-epilogue"] = _shared_fixed_epilogue


def _sidiv_pair(lines, names):
    bodies = _functions(lines)
    errors = []
    for name in names:
        count = sum(bool(re.match(r"^\s*(?:idiv|uidiv)i?\s+", line, re.I))
                    for line in bodies.get(name, []))
        if count != 1:
            errors.append("%s: expected 1 IDIV, got %d" % (name, count))
    return errors


def _sidiv_divmod(lines):
    return _sidiv_pair(lines, ("q_then_r", "r_then_q", "direct_index",
                               "uq_then_r", "ur_then_q"))


def _sidiv_pair_cse(lines):
    return _sidiv_pair(lines, ("q_then_r_const", "r_then_q_const",
                               "idx_qr_const", "idx_rq_const", "idx_rq_var"))


def _sidiv_shared(lines, machine):
    helpers = sum(line.startswith("%SIDH") for line in lines)
    calls = sum(bool(re.search(r"PUSHJ.*%SIDH", line, re.I)) for line in lines)
    if machine == "pdp6":
        errors = []
        if helpers < 6:
            errors.append("PDP-6: fewer than six shared signed-IDIV helpers")
        if calls < 10:
            errors.append("PDP-6: fewer than ten signed helper call sites")
        if any(line.startswith("%SIDN") for line in lines):
            errors.append("PDP-6: obsolete per-site signed-IDIV body")
        return errors
    return (["PDP-6 signed-IDIV helper on " + machine]
            if helpers else [])


def _terminal_commutative(lines):
    bodies = _functions(lines)
    errors = []
    ops = (("add_ab", "add"), ("add_ba", "add"),
           ("and_ba", "and"), ("or_ba", "ior"), ("xor_ba", "xor"),
           ("mul_ab", "imul"), ("mul_ba", "imul"))
    for name, op in ops:
        body = bodies.get(name, [])
        if not _has(body, r"^\s*" + op + r"\s+1,2(?:\s|$)"):
            errors.append(name + ": missing direct AC1 " + op)
        if _has(body, r"^\s*move\s+[3-7],[12](?:\s|$)"):
            errors.append(name + ": retained commutative temporary")
    for name in ("sub_ba", "usub_ba"):
        for pat in (r"^\s*movn\s+1,1(?:\s|$)",
                    r"^\s*add\s+1,2(?:\s|$)"):
            if not _has(bodies.get(name, []), pat):
                errors.append(name + ": missing direct AC1 operation " + pat)
    return errors


def _subbp_index(lines):
    return (["linear SUBBP position search survived"] if
            _has(lines, r"^\s*CAIN\s+15,") else [])


CHECKS.update({
    "sidiv-divmod-cse": _sidiv_divmod,
    "sidiv-idiv-pair-cse": _sidiv_pair_cse,
    "terminal-commutative-ac1": _terminal_commutative,
    "subbp-index-arithmetic": _subbp_index,
})


_MACHINE_CHECKS = {"direct-assignment-store", "cheap-optimizer-pass",
                   "sidiv-shared-edge"}
CHECKS["sidiv-shared-edge"] = _sidiv_shared


def _di_loop_v66a(body, name, remainder):
    """Check carry propagation and quotient insertion by actual AC role."""
    loops = [(i, LOOP.match(line)) for i,line in enumerate(body) if LOOP.match(line)]
    if len(loops)!=1:
        return [name+": missing or repeated divider loop"]
    start=loops[0][0]
    end=next((i for i in range(start+1,len(body)) if LOOP_END.match(body[i])),None)
    if end is None:
        return [name+": missing loop end"]
    ins=[(op,args.replace(" ","")) for op,args in
         map(instruction,body[start+1:end]) if op and not op.endswith(":")]
    def ac(x):
        return int(x,8)
    def pair(i,op):
        if i>=len(ins) or ins[i][0]!=op:
            raise ValueError(op)
        return tuple(ac(x) for x in ins[i][1].split(","))
    try:
        tmp,nhi=pair(0,"MOVE")
        assert pair(1,"LSH")== (tmp,-0o43)
        nlo=pair(3,"LSH")[0]
        rhi=pair(7,"LSH")[0]
        rlo=pair(8,"LSH")[0]
        assert len({tmp,nhi,nlo,rhi,rlo})==5
        for i,hi,lo in ((2,nhi,nlo),(7,rhi,rlo)):
            assert pair(i,"LSH")== (hi,1)
            assert pair(i+1,"LSH")== (lo,1)
            assert pair(i+2,"SKIPGE")== (lo,)
            assert pair(i+3,"IORI")== (hi,1)
            assert pair(i+4,"TLZ")== (lo,0o400000)
        assert pair(12,"IOR")== (rlo,tmp)
        assert pair(13,"MOVE")== (tmp,rhi)
        assert pair(14,"TLC")== (tmp,0o400000)
        assert [tuple(ac(x) for x in args.split(",")) for op,args in ins if op=="IORI"] == (
            [(nhi,1),(rhi,1)] if remainder else [(nhi,1),(rhi,1),(nlo,1)])
        assert sum(op=="LSH" and re.fullmatch(r"[0-7]+,-0*43",args) is not None
                   for op,args in ins)==1
    except (ValueError, AssertionError, IndexError):
        return [name+": wrong carry propagation, scratch reuse or quotient insertion"]
    return []


def _di_register_divider(lines, names, remainder_only=False):
    """Resident operand pairs, allowing only balanced ABI-preserved saves."""
    errors=[]
    bodies=_functions(lines)
    for name in names:
        body=bodies.get(name,[])
        start=next((i for i,line in enumerate(body) if LOOP.match(line)),None)
        if start is None:
            errors.append(name+": missing register-divider loop")
            continue
        saves=[]
        restored=[]
        for i,line in enumerate(body):
            op,args=instruction(line)
            args=args.replace(" ","")
            if op in ("PUSH","POP"):
                m=re.fullmatch(r"0*17,0*([0-7]+)",args)
                reg=int(m[1],8) if m else -1
                if reg not in (0o10,0o11,0o12,0o13,0o14,0o16):
                    errors.append(name+": operand spill or invalid preserved save")
                elif op=="PUSH" and i<start and reg not in saves:
                    saves.append(reg)
                elif op=="POP" and i>start:
                    restored.append(reg)
                else:
                    errors.append(name+": unexpected stack operation")
            elif "(17)" in args:
                # The fixed epilogue may restore AC16 via MOVE/SUB.
                if (i>start and op=="MOVE" and
                        re.fullmatch(r"0*16,0+\(0*17\)",args)):
                    restored.append(0o16)
                else:
                    errors.append(name+": reconstructed stack argument or spill")
            elif op=="PUSHJ" or (op in ("ADD","SUB","ADJSP") and
                    re.match(r"0*17,",args) and
                    not (i>start and re.fullmatch(r"(?:0*17,-0*1|0*17,\[0*1,,0*1\])",args))):
                errors.append(name+": unexpected stack allocation or helper")
        if restored!=saves[::-1]:
            errors.append(name+": unbalanced preserved-register saves")
        # A balanced empty save list is not sufficient. Every clobbered
        # preserved AC must be saved before its first write.
        live_saves=set()
        writes={"MOVE","MOVEI","SETZ","LSH","ASH","TLC","TLZ","AND",
                "ANDI","IOR","IORI","XOR","MOVN","SUBI","ADD","SUB","IDIV","SOJG"}
        for line in body:
            op,args=instruction(line)
            args=args.replace(" ","")
            m=re.fullmatch(r"0*17,([0-7]+)",args)
            if op=="PUSH" and m:
                live_saves.add(int(m[1],8))
            elif op=="POP" and m:
                live_saves.discard(int(m[1],8))
            elif op in writes:
                m=re.match(r"^([0-7]+),",args)
                if m:
                    reg=int(m[1],8)
                    if reg in (0o10,0o11,0o12,0o13,0o14,0o16) and reg not in live_saves:
                        errors.append(name+": unsaved preserved scratch AC")
                    if op=="MOVE" and reg==0o16 and re.fullmatch(r"0*16,0+\(0*17\)",args):
                        live_saves.discard(reg)
        if live_saves:
            errors.append(name+": preserved AC not restored")
        # Confirm actual loop starts with the original numerator pair.
        first=[(op,args.replace(" ","")) for op,args in
               map(instruction,body[start+1:]) if op]
        if len(first)<4 or not re.fullmatch(r"[0-7]+,0*1",first[0][1]) or not re.fullmatch(r"0*2,1",first[3][1]):
            errors.append(name+": numerator not resident in incoming pair")
        errors.extend(_di_loop_v66a(body,name,name.endswith("r")))
    return errors


def _adjbp_helper(lines):
    text = "\n".join(lines)
    errors = []
    def has(pattern, textpart=text):
        return bool(re.search(pattern, textpart, re.I | re.M))
    body = _functions(lines)
    if len(re.findall(r"(?im)pushj\s+17,%ADJBPH", text)) != 1:
        errors.append("expected one call to ADJBPH")
    if has(r"%ADJBPH", "\n".join(body.get("subone", []))):
        errors.append("subone still calls ADJBPH")
    if not has(r"hrrz\s+16,0\(17\)", "\n".join(body.get("subone", []))):
        errors.append("subone missing HRRZ")
    if not has(r"\bibp\b"):
        errors.append("no IBP")
    cast = "\n".join(body.get("castaddone", []))
    if not has(r"\bibp\s+0?1\b", cast) or has(r"\bmove\s+0?1,0?[2-7]\b", cast):
        errors.append("castaddone does not keep direct IBP in AC1")
    for pattern in (r"exch\s+1,16",):
        if has(pattern):errors.append("forbidden EXCH 1,16")
    errors.extend(_adjbp_stack_abi(lines))
    for pattern in (r"(?m)^%ADJBPH:", r"(?m)^%ADJX"):
        if len(re.findall(pattern, text)) != 1:
            errors.append("helper emission count wrong: " + pattern)
    return errors


CHECKS.update({
    "dimode-div-register-fast": lambda lines: _di_register_divider(
        lines, ("sq", "sr", "uq", "ur")),
    "dimode-mod-no-quotient": lambda lines: _di_register_divider(
        lines, ("sr", "ur"), remainder_only=True),
    "adjbp-helper": _adjbp_helper,
})


_divider_fast_check = CHECKS["dimode-div-register-fast"]


def _divider_fast_with_pressure(lines):
    errors = _divider_fast_check(lines)
    if not re.search(r"(?m)^pressure:", "\n".join(lines)):
        errors.append("high-pressure divider case did not compile")
    return errors


CHECKS["dimode-div-register-fast"] = _divider_fast_with_pressure


def _wide_power2(lines, name):
    """Opcode and count checks transcribed from the legacy KCC wrappers."""
    asm = "\n".join(lines)
    errors = []
    def contains(pattern):
        return re.search(pattern, asm, re.I | re.M) is not None
    if name == "dimode-compare-registers":
        if contains(r"^\s*PUSH\s+17,[234567](?:\s|$)"):
            errors.append("comparison spilled an operand pair")
        if sum(instruction(line)[0] == "JUMPN" for line in lines) < 4:
            errors.append("fewer than four JUMPN instructions")
        if sum(instruction(line)[0] in ("CAML", "CAMLE") for line in lines) < 4:
            errors.append("fewer than four CAML/CAMLE instructions")
        return errors
    if name == "dimode-mul-no-snapshots":
        moves = sum(instruction(line)[0] == "MOVE" for line in lines)
        return [] if moves <= 10 else ["more than ten MOVE instructions: %d" % moves]
    return ["power-of-two checker requires explicit optimization mode"]


for _name in ("dimode-compare-registers", "dimode-mul-no-snapshots",
              "dimode-negative-power2", "dimode-signed-wide-power2",
              "dimode-unsigned-wide-power2"):
    CHECKS[_name] = (lambda lines, name=_name: _wide_power2(lines, name))

def _indirect_preserved_target_v65y(lines):
    """Prove register marshalling for the original three-argument call.

    Track entry AC values through the register-only prologue and call
    setup. Only original preserved AC saves are permitted on the stack:
    no redundant function-pointer snapshot, no extra argument shadows.
    A late AC16 copy and a direct preserved-AC call are equivalent.
    """
    bodies = _functions(lines)
    names = [name for name in ("callit", "$callit") if name in bodies]
    if len(names) != 1:
        return ["missing or ambiguous callit body"]
    preserved = set(range(0o10,0o15)) | {0o16}
    values = list(range(16))
    saved = set()
    for line in bodies[names[0]]:
        op,args = instruction(line)
        if not op or op.startswith("."):
            continue
        args = args.replace(" ", "")
        if op == "PUSHJ":
            match = re.fullmatch(r"0*17,0+\(([0-7]+)\)",args)
            if not match:
                return ["missing indirect call through reserved AC"]
            target = int(match[1],8)
            if target not in preserved or values[target]!=1:
                return ["wrong function-pointer value at call edge"]
            if values[1:4] != [2,3,4]:
                return ["incorrect indirect call argument values"]
            return []
        pair = re.fullmatch(r"([0-7]+),([0-7]+)",args)
        if not pair:
            return ["non-register operation or stack snapshot before call"]
        dst,src = (int(x,8) for x in pair.groups())
        if dst>=16 or src>=16:
            return ["invalid AC before indirect call"]
        if op == "PUSH":
            if (dst!=0o17 or src not in preserved or src in saved or
                    values[src]!=src or len(saved)>=5):
                return ["redundant stack snapshot or invalid saved AC"]
            saved.add(src)
        elif op == "MOVE":
            if dst in preserved and dst not in saved:
                return ["preserved AC overwritten without saving"]
            if dst==0o17:
                return ["unexpected stack-pointer write"]
            values[dst]=values[src]
        else:
            return ["unexpected operation before indirect call"]
    return ["missing indirect call"]


CHECKS["indirect-preserved-target-v65y"] = _indirect_preserved_target_v65y

def _wide_mul_ac_operands_v65z(lines):
    """Full modular multiply: three register MULs, no stack snapshots.

    Both cross-products recover bit 35 from the full product's high
    word. The last multiply writes the first pair and adds the cross
    sum from the dying second pair. No IMUL substitute is valid.
    """
    bodies = _functions(lines)
    errors = []
    for name in ("smul","umul"):
        body = bodies.get(name, [])
        ins = [(op,args.replace(" ","")) for op,args in map(instruction,body)
               if op and not op.startswith(".") and not op.endswith(":")]
        muls = [i for i,(op,args) in enumerate(ins) if op=="MUL"]
        if len(muls)!=3:
            errors.append(name+": expected three full MULs")
            continue
        def stack_write(op,args):
            # Unoptimized zero-size frame adjustments do not allocate
            # stack words, on either ADJSP or the equal-half ADD ISA.
            if op=="POPJ":
                return False
            if op=="ADJSP":
                return not re.fullmatch(r"0*17,0+",args)
            if op in ("ADD","SUB") and re.fullmatch(r"0*17,\[0+,,0+\]",args):
                return False
            return bool(re.match(r"0*17,",args))
        if any(op in ("PUSH","POP","PUSHJ","IMUL") or stack_write(op,args) or
               "(17)" in args for op,args in ins):
            errors.append(name+": stack snapshot, helper or narrowing multiply")
        pairs = [re.fullmatch(r"([0-7]+),([0-7]+)",ins[i][1]) for i in muls]
        if not all(pairs):
            errors.append(name+": non-AC multiply operand")
            continue
        (a,bl),(b,saved),(last,low) = [tuple(int(x,8) for x in m.groups()) for m in pairs]
        if (min(a,b,saved)<1 or max(a+1,b+1,saved)>0o14 or
                len({a,a+1,b,b+1,saved})!=5 or
                bl!=b+1 or last!=a or low!=b):
            errors.append(name+": wrong live multiply pairs")
            continue
        def match(i,op,args):
            if i<0 or i>=len(ins) or ins[i][0]!=op:
                return False
            parts=ins[i][1].split(",")
            try:
                return tuple(int(x,8) for x in parts)==args
            except ValueError:
                return False
        if not (match(muls[0]-3,"TRNE",(a,1)) and
                match(muls[0]-2,"TLO",(a+1,0o400000)) and
                match(muls[0]-1,"MOVE",(saved,a+1)) and
                match(muls[1]-1,"MOVE",(a,b+1))):
            errors.append(name+": missing original low-word preservation")
        for i,hi in zip(muls[:2],(a,b)):
            if not (match(i+1,"TLZ",(hi+1,0o400000)) and
                    match(i+2,"TRNE",(hi,1)) and
                    match(i+3,"TLO",(hi+1,0o400000))):
                errors.append(name+": missing modular cross-product bit recovery")
        if not (match(muls[1]+4,"ADD",(b+1,a+1)) and
                match(muls[2]-2,"MOVE",(b,saved)) and
                match(muls[2]-1,"TLZ",(b,0o400000)) and
                match(muls[2]+1,"ADD",(a,b+1))):
            errors.append(name+": incorrect cross sum or final result-pair update")
    return errors


CHECKS["dimode-mul-ac-operands-v65z"] = _wide_mul_ac_operands_v65z

def _div_single_sign_v66a(lines):
    bodies=_functions(lines)
    errors=[]
    for name in ("q","r"):
        body=bodies.get(name,[])
        n=next((i for i,line in enumerate(body) if re.fullmatch(r"%DIDIV[0-9]+N:",line)),None)
        d=next((i for i,line in enumerate(body) if re.fullmatch(r"%DIDIV[0-9]+D:",line)),None)
        if n is None or d is None or n>=d:
            errors.append(name+": missing signed magnitude conversion")
            continue
        ins=[(op,args.replace(" ","")) for op,args in map(instruction,body[:d]) if op]
        # Capture both extracted signs and their conditional branches.
        extracts=[]
        for i,(op,args) in enumerate(ins):
            if op=="LSH" and re.fullmatch(r"[0-7]+,-0*43",args):
                extracts.append((i,int(args.split(",")[0],8)))
        if len(extracts)!=2 or extracts[0][1]==extracts[1][1]:
            errors.append(name+": missing separate sign extraction")
            continue
        (i,sgn),(j,tmp)=extracts
        xor=[args for op,args in ins if op=="XOR"]
        if xor!=([("%o,0%o"%(sgn,tmp))] if name=="q" else []):
            errors.append(name+": wrong quotient/remainder sign combination")
        tail="\n".join(body[d:])
        if not re.search(r"(?im)^\s*JUMPE\s+0*"+format(sgn,"o")+r",%DIDIV[0-9]+M"+("Q" if name=="q" else "R")+r"$",tail):
            errors.append(name+": result sign not restored from numerator sign state")
    return errors


CHECKS["dimode-div-single-sign-v66a"]=_div_single_sign_v66a

# Only these strength-reduction policies depend on the selected mode.
# All other structural checks remain enabled in both configurations.
_POWER2_MODE_CHECKS={
    "dimode-negative-power2", "dimode-signed-wide-power2",
    "dimode-unsigned-wide-power2", "dimode-wide-identity-v66b",
}


def _power2_mode_v66b(lines, name, optname):
    bodies=_functions(lines)
    errors=[]
    identity=name=="dimode-wide-identity-v66b"
    if identity:
        specs=[("sd35",35,False,False),("sd36",36,False,False),
               ("sd70",70,True,False),("ud35",35,True,False),
               ("um35",35,True,True)]
    else:
        shifts=(1,34,35,36,70) if name=="dimode-negative-power2" else (35,36,70)
        unsigned=name=="dimode-unsigned-wide-power2"
        specs=[(prefix+str(k),k,unsigned,prefix=="m")
               for prefix in ("d","m") for k in shifts]
    for fn,k,unsigned,remainder in specs:
        body=bodies.get(fn,[])
        if not body:
            errors.append(fn+": missing function")
            continue
        if optname=="noopt":
            # The original fixture deliberately disables strength reduction.
            # The general divider must still have correct carry and quotient
            # state. Do not waive the check or require a particular prologue.
            errors.extend(_di_loop_v66a(body,fn,remainder))
            continue
        ins=[(op,args.replace(" ","")) for op,args in map(instruction,body)
             if op and not op.startswith(".") and not op.endswith(":")]
        if any(LOOP.match(line) for line in body) or any(
                op in ("PUSHJ","IDIV","DIV","LSHC") for op,args in ins):
            errors.append(fn+": general divider or incorrect 72-bit shift")
        if not (identity and fn=="sd70"):
            # Only a single saved AC16 is permitted, never operand spills.
            pushes=[args for op,args in ins if op=="PUSH"]
            pops=[args for op,args in ins if op=="POP"]
            restore=[args for op,args in ins if op=="MOVE" and args.endswith("(17)")]
            if (pushes not in ([],["17,016"],["17,16"]) or pops or
                restore != (["16,0(17)"] if pushes else []) or
                any("(17)" in args and (op,args)!=("MOVE","16,0(17)")
                    for op,args in ins)):
                errors.append(fn+": unexpected operand stack operations")
            adjust=[(op,args) for op,args in ins if op not in ("PUSH","POPJ")
                    and re.match(r"0*17,",args)]
            if (pushes and adjust not in ([("SUB","17,[1,,1]")],
                                          [("ADJSP","17,-1")])) or (not pushes and adjust):
                errors.append(fn+": wrong stack adjustment for saved AC16")
        def has(op,pattern):
            return any(actual==op and re.fullmatch(pattern,args) for actual,args in ins)
        def count(op,pattern):
            return sum(actual==op and re.fullmatch(pattern,args) is not None
                       for actual,args in ins)
        if remainder:
            if unsigned:
                good=(has("SETZ",r"0*1,") if k==35 else
                      has("AND",r"0*1,\[0*"+format((1<<(k-35))-1,"o")+r"\]"))
            else:
                reg=2 if k<35 else 1
                mask=(1<<(k if k<35 else k-35))-1
                good=count("AND",r"0*"+str(reg)+r",\[0*"+format(mask,"o")+r"\]")==2
                if k<35:
                    good=good and count("MOVN",r"0*1,0*1")==1 and count("SUBI",r"0*1,0*1")==1 and has("SETO",r"0*1,")
                else:
                    good=good and count("MOVN",r"0*1,0*1")==2 and count("SUBI",r"0*1,0*1")==2
            if not good:
                errors.append(fn+": wrong remainder mask or sign restoration")
        elif unsigned:
            if identity and fn=="sd70":
                # Hex literal with LL suffix selects unsigned long long
                # when the positive value is outside signed range.
                good=False
                for i,(op,args) in enumerate(ins[1:-1],1):
                    m=re.fullmatch(r"([0-7]+),-0*43",args)
                    if op!="LSH" or not m:
                        continue
                    lo=int(m[1],8)
                    src=re.fullmatch(r"([0-7]+),([0-7]+)",ins[i-1][1])
                    if not src or ins[i-1][0]!="MOVE":
                        continue
                    dst,hi=(int(x,8) for x in src.groups())
                    if dst==lo and hi+1==lo and ins[i+1]==("SETZ","%o,"%hi):
                        good=True
            else:
                good=has("MOVE",r"0*2,0*1") and has("SETZ",r"0*1,")
                if k==35:
                    good=good and has("TLZE",r"0*2,0*400000") and has("MOVEI",r"0*1,0*1")
                else:
                    good=good and has("LSH",r"0*2,-0*"+format(k-35,"o"))
            if not good:
                errors.append(fn+": incorrect unsigned quotient pair transfer")
        else:
            good=has("ASHC",r"0*1,-0*"+format(k,"o"))
            lowmask=(1<<min(k,35))-1
            good=good and has("ADD",r"0*2,\[0*"+format(lowmask,"o")+r"\]")
            if k>=35:
                good=good and has("ADD",r"0*1,\[0*"+format((1<<(k-35))-1,"o")+r"\]")
            if name=="dimode-negative-power2" or k==70:
                good=good and has("MOVN",r"0*1,0*1") and has("MOVN",r"0*2,0*2")
            if not good:
                errors.append(fn+": incorrect signed quotient bias/shift/negation")
    if identity:
        for fn,op in (("and35","AND"),("or35","IOR"),("xor35","XOR")):
            if not any(instruction(line)[0]==op for line in bodies.get(fn,[])):
                errors.append(fn+": missing bitwise operation")
    return errors


CHECKS["dimode-wide-identity-v66b"]=lambda lines: ["explicit mode required"]
