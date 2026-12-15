#!/usr/bin/env python3
"""Execute complete SETRUN loop bodies on the upstream KS10 FPGA core.

Finite loop-boundary observations, not the original timer interrupt test.
Requires the local extracted diagnostic and the optional RTL dependencies.
"""
import argparse
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile


def module(path, name):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    result = importlib.util.module_from_spec(spec)
    loader.exec_module(result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    prefix = Path(os.environ["PDP10_PREFIX"])
    parser.add_argument("--rtl", type=Path, required=True)
    parser.add_argument("--extraction", type=Path, required=True)
    parser.add_argument("--tool", type=Path, default=prefix / "bin/p10perf-dskfa-word-layout")
    parser.add_argument("--analyzer", type=Path, default=prefix / "bin/p10perf-ks10-seq")
    parser.add_argument("--verilator", default="verilator")
    parser.add_argument("--verilator-root", type=Path)
    parser.add_argument("--evidence", type=Path)
    parser.add_argument("--native-t-clock", action="store_true",
                        help="experiment with one phase-1 clock per 150 ns T clock")
    args = parser.parse_args()
    tool = module(args.tool, "dskfa")
    base = module(Path(__file__).with_name("test-p10perf-ks10-rtl-v2.py"), "rtl")
    source, entries, digest = tool.load(args.extraction)
    bench = base.BENCH
    if args.native_t_clock:
        # Four 37.5 ns phase steps make a 150 ns phase-1 period.
        assert "always #10 clk=~clk;" in bench
        bench = bench.replace("always #10 clk=~clk;", "always #18.75 clk=~clk;")
    # Terminate after the second closing AOJA is fetched, before executing it.
    # The interval between the two IR loads includes one closing branch and
    # every word of the following loop body.
    bench = bench.replace("integer n=0, phase_count=0, t_count=0;",
                          "integer n=0, phase_count=0, t_count=0, closes=0;\n"
                          "  reg finished=0;")
    needle = '      // Observe all phase-1 clocks'
    assert needle in bench
    bench = bench.replace(needle, '''      if (cpu.clkenEX && cpu.uDROM.loadIR &&
          cpu.dbus==36'o344400035104) begin
        closes=closes+1;
        if (closes==2) finished=1;
      end
''' + needle)
    bench = bench.replace('if (n>5000)', 'if (n>200000)')
    a = bench.index('    wait(!halt); wait(halt);')
    b = bench.index('    $display("KSRTL_END', a)
    bench = bench[:a] + '''    wait(finished);
    @(negedge phase[1]);
    if (cpu.uRAMFILE.ram[8] !== 36'o1)
      $fatal(1,"wrong AOJA counter %012o",cpu.uRAMFILE.ram[8]);
    $display("LOOP PASS CC=%012o",cpu.uRAMFILE.ram[8]);
''' + bench[b:]
    rtl = args.rtl.resolve()
    src = rtl / "fpga"
    cpu = src / "ks10/cpu"
    rom = rtl / "microcode/V130R1/cram4k.mcr"
    env = os.environ.copy()
    if args.verilator_root:
        env["VERILATOR_ROOT"] = str(args.verilator_root.resolve())
    tmp = Path(env.get("TMPDIR") or (Path.home() / "tmp"))
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="p10perf-dskfa-rtl-v1.", dir=tmp) as name:
        d = Path(name)
        for kind in ("crom", "drom"):
            argv = ["gawk"] + (["-v", "SERIALNUM=2020"] if kind == "crom" else [])
            with (d / (kind + "-v1.dat")).open("w") as stream:
                subprocess.run([*argv, "-f", str(cpu / "useq" / (kind + ".awk")),
                                str(rom)], stdout=stream, check=True, env=env)
        b = d / "loop-v1.sv"
        b.write_text(bench, encoding="ascii")
        files = [src / "ks10/ks10bus.sv", *sorted(cpu.glob("*.v")),
                 *sorted(cpu.glob("*.sv")), *sorted((cpu / "useq").glob("*.v")), b]
        # The upstream fractional divider assumes CLKFRQ > KS10TCLKFRQ.
        # At equality its 32-bit increment overflows to zero. Extend
        # the increment to 33 bits in a private copy so equality means
        # exactly one tick per phase-1 clock; all other logic is unchanged.
        clock_hz = 12500000
        if args.native_t_clock:
            original = cpu / "timing.v"
            timing = original.read_text(encoding="ascii")
            old = "wire [0:31] tclkINC ="
            assert timing.count(old) == 1
            timing = timing.replace(old, "wire [0:32] tclkINC =")
            old = "{1'b0, tclkACCUM} + {1'b0, tclkINC}"
            assert timing.count(old) == 1
            timing = timing.replace(old, "{1'b0, tclkACCUM} + tclkINC")
            private = d / "timing-native-t-v1.v"
            private.write_text(timing, encoding="ascii")
            files = [private if f == original else f for f in files]
            clock_hz = 6666667
        cmd = [args.verilator, "--binary", "--timing", "-Wno-fatal",
               "--top-module", "tb", "-j", "2", "--Mdir", str(d / "obj-v1"),
               "-I" + str(cpu), "-I" + str(cpu / "useq"), "-DCLKFRQ=%d" % clock_hz,
               '-DCROM_DAT="' + str(d / "crom-v1.dat") + '"',
               '-DDROM_DAT="' + str(d / "drom-v1.dat") + '"', *map(str, files)]
        build = subprocess.run(cmd, cwd=d, env=env, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True)
        if build.returncode:
            print(build.stdout)
            build.check_returncode()
        results = []
        # Include both hidden baselines, branch relocation and a
        # multiword group. Avoid UUO, privileged I/O and mutable
        # setup-dependent groups until full diagnostic setup is present.
        selected = {"031050", "031076"}
        cases = {1, 2, 3, 4, 5, 6, 7, 8, 9, 13, 16, 19, 31}
        if args.native_t_clock:
            cases = {1, 2, 3, 4, 5, 6, 7, 8, 9}
        for layout in ("cache_allowed", "cache_inhibited"):
            for address, row in entries.items():
                if address not in selected and row["case"] not in cases:
                    continue
                if layout == "cache_inhibited" and (args.native_t_clock or row["case"] not in (5, 19)):
                    continue
                loop = tool.loop(source, row, layout)
                start = int(loop["code_address"], 8)
                words = [int(w, 8) for w in loop["words"]]
                memory = {int(a, 8): int(w, 8) for a, w in
                          source["listed_operand_words"].items()}
                memory[0o35051] = 0  # TIMEX clears TEMP
                memory[0o100] = 0o400140000000  # SETZ 3,
                memory[0o101] = 0o201400000000  # MOVEI CC,0
                memory[0o102] = (0o254 << 27) | start
                memory.update({start + i: w for i, w in enumerate(words)})
                fixture = d / "fixture-v1.mem"
                fixture.write_text("".join("@%x\n%09x\n" % (a, w)
                                           for a, w in sorted(memory.items())), encoding="ascii")
                trace = d / "trace-v1.txt"
                with trace.open("w") as stream:
                    proc = subprocess.run([str(d / "obj-v1/Vtb"), "+historical-speed",
                                           "+fixture=" + str(fixture)], cwd=d, env=env,
                                          stdout=stream, stderr=subprocess.STDOUT)
                if proc.returncode:
                    with trace.open("rb") as stream:
                        stream.seek(max(0, trace.stat().st_size - 4000))
                        print(stream.read().decode("ascii", errors="replace"))
                    proc.check_returncode()
                profile = json.loads(subprocess.check_output(
                    [str(args.analyzer), str(d / "crom-v1.dat"), str(trace),
                     "--fpga-drom", str(d / "drom-v1.dat")], text=True))
                actual = []
                closed = False
                with trace.open() as stream:
                    for line in stream:
                        if line.startswith("KSIR "):
                            word, clock, micro, tick = line.split()[1:]
                            actual.append((int(word, 8), int(clock), int(micro), int(tick)))
                        elif line.startswith("LOOP PASS CC="):
                            closed = True
                assert closed and not profile["calibrated"]
                # Validate the complete fetched instruction stream after
                # the setup jump; no assumption about instruction timings.
                i = next(i for i, r in enumerate(actual) if r[0] == memory[0o102])
                body = actual[i + 1:]
                assert [r[0] for r in body] == words * 2, (address, len(body), len(words))
                first, last = body[len(words)-1], body[-1]
                clocks, micros, ticks = (last[j] - first[j] for j in (1, 2, 3))
                if args.native_t_clock:
                    assert clocks == ticks, (address, clocks, ticks)
                count = loop["groups_per_loop"]
                # Sampled FPGA T clock is nominally 150 ns, not an
                # independently calibrated physical KS10 clock.
                raw_ns = ticks * 150 // count
                result = {"layout": layout, "rtl_cache_enabled": False, "native_t_clock": args.native_t_clock, "case": row["case"],
                          "measurement_address": address, "groups": count,
                          "phase1_clocks": clocks, "microinstructions": micros,
                          "fpga_t_samples": ticks, "experimental_raw_ns": raw_ns}
                results.append(result)
                print(json.dumps(result, sort_keys=True), flush=True)
                if args.evidence:
                    args.evidence.mkdir(parents=True, exist_ok=True)
                    path = args.evidence / ("%s-%s-v1.txt" % (layout, address))
                    assert not path.exists()
                    trace.rename(path)
        # Apply original CALC using only measurements from the same layout.
        summary = {}
        for layout in ("cache_allowed", "cache_inhibited"):
            raw = {r["measurement_address"]: r["experimental_raw_ns"]
                   for r in results if r["layout"] == layout}
            summary[layout] = tool.calculate(entries, raw)
        output = {"schema": "p10perf-dskfa-rtl-loop-v1", "calibrated": False,
                  "native_t_clock": args.native_t_clock,
                  "rtl_cache_enabled": False,
                  "extraction_sha256": digest, "observations": results,
                  "corrected": summary}
        if args.evidence:
            (args.evidence / "summary-v1.json").write_text(
                json.dumps(output, indent=2) + "\n", encoding="ascii")
        if args.native_t_clock:
            case1 = next(r for r in summary["cache_allowed"] if r["case"] == 1)
            assert case1["corrected_ns"] == 150, case1
        for r in summary["cache_allowed"]:
            if r["corrected_ns"] is not None:
                print("case %3d corrected experimental ns %d" %
                      (r["case"], r["corrected_ns"]))
    print("p10perf-dskfa-rtl-v1: PASS")


if __name__ == "__main__":
    main()
