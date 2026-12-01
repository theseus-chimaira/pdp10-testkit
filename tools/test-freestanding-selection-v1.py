#!/usr/bin/env python3
"""Host-only positive/negative controls for freestanding member selection."""

from freestanding_selection_v1 import (select_freestanding, heap_startup_required,
                                        select_console, select_console_streams)


def expect(source, machine, members, symbols, compiler=None):
    got_members, got_symbols = select_freestanding(
        source, machine, compiler)
    assert got_members == members, (got_members, members)
    assert got_symbols == set(symbols), (got_symbols, symbols)


def main():
    expect("pushj 17,memmove\n", "pdp6",
           ["kcc-libc-memmove-v1.s", "kcc-libc-memcpy-v1.s"],
           ("memmove", "memcpy"))
    expect("jrst memcpy\n", "pdp6", ["kcc-libc-memcpy-v1.s"],
           ("memcpy",))
    expect(".extern strstr\n", "pdp6", ["kcc-libc-strstr-v1.s"],
           ("strstr",))
    expect("pushj 17,strspn\npushj 17,strpbrk\n", "pdp6",
           ["kcc-libc-strpbrk-v1.s", "kcc-libc-strspn-v1.s"],
           ("strpbrk", "strspn"))
    expect("pushj 17,strcpy\npushj 17,strchr\n", "pdp6",
           ["kcc-libc-string-v1.s"], ("strcpy", "strchr"))
    expect("memcpy:\n popj 17,\n pushj 17,memcpy\n", "pdp6", [], ())
    expect("pushj 17,memset\n", "pdp6", ["kcc-libc-memset-v1.s"],
           ("memset",))
    expect("pushj 17,p10bcmp_v2\n", "pdp6", ["p10bytes-v2.s"],
           ("p10bcmp_v2",))
    expect("pushj 17,__kcc_floatdidf\n", "pdp6",
           ["kcc-libc-dimode-float-pdp6-v1.s"], ("__kcc_floatdidf",))
    expect("pushj 17,__kcc_floatunssisf\n", "pdp6",
           ["kcc-libc-fp36-pdp6-v1.s"],
           ("__kcc_floatunssisf",))
    expect("pushj 17,__kcc_floatunsidf\n", "pdp6",
           ["kcc-libc-fp36-pdp6-v1.s"],
           ("__kcc_floatunsidf",))
    expect("pushj 17,__kcc_floatunsidf\n", "ka10",
           ["kcc-libc-fp36-pdp6-v1.s"], ("__kcc_floatunsidf",))
    expect("pushj 17,__kcc_fixunssfsi\n", "pdp6",
           ["kcc-libc-fp36-pdp6-v1.s"],
           ("__kcc_fixunssfsi",))
    expect("pushj 17,__kcc_fixunsdfsi\n", "pdp6",
           ["kcc-libc-fp36-pdp6-v1.s"],
           ("__kcc_fixunsdfsi",))
    expect("pushj 17,__kcc_floatsisf\n", "pdp6",
           ["kcc-libc-fp36-pdp6-v1.s"],
           ("__kcc_floatsisf",))
    expect("pushj 17,__kcc_fixsfsi\n", "pdp6",
           ["kcc-libc-fp36-pdp6-v1.s"],
           ("__kcc_fixsfsi",))
    expect("pushj 17,__kcc_fixdfsi\n", "pdp6",
           ["kcc-libc-fp36-signed-df-pdp6-v1.s",
            "kcc-libc-fp36-pdp6-v1.s"],
           ("__kcc_fixdfsi", "__kcc_fixunsdfsi", "__kcc_floatunsidf"))
    expect("pushj 17,__kcc_floatsidf\n", "pdp6",
           ["kcc-libc-fp36-signed-df-pdp6-v1.s",
            "kcc-libc-fp36-pdp6-v1.s"],
           ("__kcc_floatsidf", "__kcc_fixunsdfsi", "__kcc_floatunsidf"))
    expect("pushj 17,__kcc_fixdfsi\n", "ka10",
           ["kcc-libc-fp36-signed-df-pdp6-v1.s",
            "kcc-libc-fp36-pdp6-v1.s"],
           ("__kcc_fixdfsi", "__kcc_fixunsdfsi", "__kcc_floatunsidf"))
    expect("pushj 17,__kcc_floatsidf\n", "ki10",
           ["kcc-libc-fp36-signed-df-pdp6-v1.s",
            "kcc-libc-fp36-pdp6-v1.s"],
           ("__kcc_floatsidf", "__kcc_fixunsdfsi", "__kcc_floatunsidf"))
    expect("pushj 17,__kcc_floatdidf\n", "ks10",
           ["kcc-libc-dimode-float-pdp6-v1.s"], ("__kcc_floatdidf",))
    expect("pushj 17,malloc\n", "pdp6", [], ())
    expect("pushj 17,sprintf\n", "pdp6",
           ["p10stdio-format-v3.s"], ("sprintf",), "gcc")
    expect("pushj 17,vsnprintf\npushj 17,vsprintf\n", "ka10",
           ["p10stdio-format-v3.s"], ("vsnprintf", "vsprintf"), "gcc")
    expect("pushj 17,isprint\n", "pdp6",
           ["kcc-libc-ctype-c-locale-v1.s"], ("isprint",), "kcc")
    expect(".long isprint\n.long isspace\n", "pdp6",
           ["kcc-libc-ctype-c-locale-v1.s"],
           ("isprint", "isspace"), "gcc")
    expect(".word isprint\n", "pdp6",
           ["kcc-libc-ctype-c-locale-v1.s"], ("isprint",), "gcc")
    expect(".word 0,,isprint\n.word 0 ,, isspace\n", "pdp6",
           ["kcc-libc-ctype-c-locale-v1.s"],
           ("isprint", "isspace"), "gcc")
    expect("isprint:\n popj 17,\n.word 0,,isprint\n", "pdp6", [], (), "gcc")
    expect("isprint:\n popj 17,\n.long isprint\n", "pdp6", [], (), "gcc")
    expect("pushj 17,sprintf\n", "pdp6",
           ["p10stdio-format-v3.s"], ("sprintf",), "kcc")
    expect("movei 1,sprintf\n", "pdp6",
           ["p10stdio-format-v3.s"], ("sprintf",), "gcc")
    expect("movei 2,sprintf\n", "pdp6",
           ["p10stdio-format-v3.s"], ("sprintf",), "kcc")
    expect("sprintf:\n movei 1,sprintf\n", "pdp6", [], (), "kcc")
    expect("sprintf:\n popj 17,\n pushj 17,sprintf\n",
           "pdp6", [], (), "gcc")
    # Standalone output is explicit and uses no DAIMOS veneer.  Do not
    # select the formatter for character-only output or a local printf.
    expect("pushj 17,printf\n", "pdp6", ["p10stdio-format-v3.s"],
           ("__p10stdio_vformat_v2",), "gcc")
    expect("pushj 17,putchar\n", "pdp6", [], (), "gcc")
    expect("printf:\n pushj 17,printf\n pushj 17,puts\n", "pdp6", [], (), "gcc")
    expect("pushj 17,printf\n", "pdp6", ["p10stdio-format-v3.s"],
           ("__p10stdio_vformat_v2",), "kcc")
    for cpu in ("pdp6", "ka10", "ki10", "ks10"):
        backend = "console-ks10-v61e.s" if cpu == "ks10" else "console-cty-v61e.s"
        assert select_console("pushj 17,printf\n.long vprintf\nmovei 1,puts\n", cpu, "gcc") == (("printf", "vprintf", "puts"), backend)
        assert select_console("printf:\n pushj 17,printf\n pushj 17,putchar\n", cpu, "gcc") == (("putchar",), backend)
        assert select_console("pushj 17,printf\n", cpu, "kcc") == (("printf",), backend)
        assert select_console("printf:\n pushj 17,printf\n pushj 17,putchar\n", cpu, "kcc") == (("putchar",), backend)
    assert select_console("pushj 17,printf\n", "kl10", "gcc") == ((), None)
    stream_refs = "fputs:\n pushj 17,fputs\n pushj 17,fputc\n.long fwrite\njrst fprintf\n"
    for cpu in ("pdp6", "ka10", "ki10", "ks10"):
        assert select_console_streams(stream_refs, cpu, "gcc") == ("fputc", "fwrite", "fprintf")
        assert select_console_streams(stream_refs, cpu, "kcc") == ()
        assert select_freestanding(stream_refs, cpu, "gcc", streams=True) == (
            ["p10stdio-format-v3.s"], {"__p10stdio_vformat_v2"})
        assert select_freestanding(stream_refs, cpu, "gcc") == ([], set())
        assert select_freestanding("pushj 17,fputc\n", cpu, "gcc", streams=True) == ([], set())
    assert select_console_streams(stream_refs, "kl10", "gcc") == ()
    expect("pushj 17,floor\n", "pdp6", ["p10math-floor-v1.s"], ("floor",), "gcc")
    expect("jrst pow\n", "pdp6", ["p10math-pow-v1.s", "p10math-errno-v1.s"],
           ("pow", "errno"), "gcc")
    expect("movem 4,errno\n", "pdp6", ["p10math-errno-v1.s"], ("errno",), "gcc")
    expect("errno:\n .word 0\n jrst pow\n", "pdp6", ["p10math-pow-v1.s"], ("pow",), "gcc")
    expect(".comm errno,4\n movem 4,errno\n jrst pow\n", "pdp6",
           ["p10math-pow-v1.s"], ("pow",), "gcc")
    # KCC streams select only missing public definitions and load
    # the formatter only for formatted output, not byte writes.
    for cpu in ("pdp6", "ka10", "ki10", "ks10"):
        backend = "console-ks10-v61e.s" if cpu == "ks10" else "console-cty-v61e.s"
        stream = ".extern stdout\npushj 17,fwrite\n"
        assert select_console(stream, cpu, "kcc") == (("stdout", "fwrite"), backend)
        assert select_console(stream, cpu, "gcc") == ((), None)
        expect(stream, cpu, [], (), "kcc")
        stream = ".extern stderr\npushj 17,fprintf\n"
        assert select_console(stream, cpu, "kcc") == (("stderr", "fprintf"), backend)
        expect(stream, cpu, ["p10stdio-format-v3.s"], ("__p10stdio_vformat_v2",), "kcc")
        assert select_console("stdout:\n.extern stdout\nfputs:\n pushj 17,fputs\n", cpu, "kcc") == ((), None)
    for compiler in ("gcc", "kcc"):
        expect("pushj 17,malloc\n", "pdp6",
               ["p10heap-arena-v1.s"], ("malloc",), compiler)
        expect("pushj 17,calloc\npushj 17,free\n", "pdp6",
               ["p10heap-arena-v1.s"], ("calloc", "free"), compiler)
        expect("malloc:\n popj 17,\n pushj 17,free\n", "pdp6",
               [], (), compiler)
        for asm, initialize in (
            ("pushj 17,malloc\n", True),
            ("pushj 17,p10heap_init_v1\npushj 17,malloc\n", False),
            ("pushj 17,strlen\n", False),
        ):
            fragments, _ = select_freestanding(asm, "pdp6", compiler)
            assert heap_startup_required(asm, fragments) == initialize
    expect("pushj 17,floor\n", "pdp6",
           ["p10math-floor-v1.s"], ("floor",), "kcc")
    expect(".word pow\n", "pdp6",
           ["p10math-pow-v1.s", "p10math-errno-v1.s",
            "kcc-libc-fp36-signed-df-pdp6-v1.s",
            "kcc-libc-fp36-pdp6-v1.s"],
           ("pow", "errno", "__kcc_floatsidf", "__kcc_fixdfsi",
            "__kcc_fixunsdfsi", "__kcc_floatunsidf"), "kcc")
    expect(".extern errno\n", "pdp6",
           ["p10math-errno-v1.s"], ("errno",), "kcc")
    expect("floor:\n popj 17,\n pushj 17,floor\n", "pdp6", [], (), "kcc")
    print("PASS: freestanding member selection (host-only controls)")


if __name__ == "__main__":
    main()
