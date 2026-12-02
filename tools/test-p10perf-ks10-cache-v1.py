#!/usr/bin/env python3
"""Check KS10 cache directory and data storage with an independent oracle."""
import argparse
import os
from pathlib import Path
import random
import subprocess
import tempfile

BENCH = r"""
`timescale 1ns/1ps
module tb;
    reg clk=0, reset;
    reg [17:0] addr, transfer_addr;
    reg [10:0] flags;
    reg commit, transfer_user, transfer_phys;
    reg [35:0] transfer_word;
    reg sweep;
    reg [7:0] offset;
    wire hit;
    wire [35:0] word;
    reg expect_hit;
    reg [35:0] expect_word;
    p10perf_ks10_cache_v1 dut(
        .clk(clk), .reset(reset), .lookup_address(addr),
        .lookup_user(flags[0]), .lookup_read(flags[1]),
        .lookup_physical(flags[2]), .lookup_io(flags[3]),
        .paging_enabled(flags[4]), .console_enabled(flags[5]),
        .microcode_inhibit(flags[6]), .mapping_valid(flags[7]),
        .mapping_cacheable(flags[8]), .mapping_user(flags[9]),
        .lookup_fault(flags[10]), .hit(hit), .read_word(word),
        .transfer_complete(commit), .transfer_address(transfer_addr),
        .transfer_user(transfer_user), .transfer_physical(transfer_phys),
        .transfer_word(transfer_word), .sweep(sweep), .sweep_offset(offset));
    integer f,n,count;
    reg [4095:0] filename;
    initial begin
        if (!$value$plusargs("vectors=%s",filename)) $fatal(1,"no vectors");
        f=$fopen(filename,"r");
        if (!f) $fatal(1,"cannot read vectors");
        count=0;
        while (!$feof(f)) begin
            n=$fscanf(f,"%h %h %h %h %h %h %h %h %h %h %h %h\n",
                reset,addr,flags,commit,transfer_addr,transfer_user,
                transfer_phys,transfer_word,sweep,offset,expect_hit,expect_word);
            if (n!=12) $fatal(1,"bad vector %d",count);
            #5; clk=1; #5;
            if (hit !== expect_hit || word !== expect_word)
                $fatal(1,"vector %d addr=%06o flags=%03x got %b %012o expected %b %012o",
                    count,addr,flags,hit,word,expect_hit,expect_word);
            clk=0; count=count+1;
        end
        $display("CACHE PASS %0d",count);
        $finish;
    end
endmodule
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", type=Path, default=Path.home() /
                        "git/daimos-tools/rtl-v1/p10perf-ks10-cache-v1.sv")
    parser.add_argument("--iverilog", default="iverilog")
    parser.add_argument("--vvp", default="vvp")
    parser.add_argument("--ivl-lib", type=Path)
    args = parser.parse_args()
    tmp = Path(os.environ.get("TMPDIR") or (Path.home() / "tmp"))
    tmp.mkdir(parents=True, exist_ok=True)
    # Independent reference: map a line number to the complete virtual
    # address and address space, rather than duplicate the RTL tag layout.
    directory = {}
    rows = []
    normal = 0b00110110010

    def step(addr=0o1000, flags=normal, write=None, sweep=None, reset=False):
        if reset:
            directory.clear()
        elif sweep is not None:
            directory.pop(sweep, None)
            directory.pop(sweep + 256, None)
        elif write is not None:
            a, user, physical, data = write
            index = a % 512
            if physical:
                directory.pop(index, None)
            else:
                directory[index] = (a, user, data)
        user = flags & 1
        eligible = (not reset and addr >= 16 and
                    flags == (normal | (513 if user else 0)))
        item = directory.get(addr % 512)
        hit = bool(eligible and item is not None and item[:2] == (addr, user))
        a, u, p, data = write or (0, 0, 0, 0)
        rows.append((int(reset), addr, flags, int(write is not None),
                     a, u, p, data, int(sweep is not None), sweep or 0,
                     int(hit), item[2] if hit else 0))

    rng = random.Random(512)
    step(reset=True)
    # Fill and read every line. Virtual address is not an AC.
    for i in range(512):
        a = 0o35000 + i
        step(a, write=(a, 0, 0, rng.getrandbits(36)))
    for i in range(512):
        step(0o35000 + i)
    # All eleven input flag combinations for both address spaces.
    a = 0o35104
    for user in (0, 1):
        step(a, normal | (513 if user else 0), write=(a, user, 0, 0o123456701234))
        for flags in range(2048):
            step(a, flags)
    # Conflict between pages sharing the same low nine address bits.
    step(a, write=(a, 0, 0, 123))
    step(a + 512, write=(a + 512, 0, 0, 456))
    step(a)
    step(a + 512)
    # Physical fill invalidates the slot even when its address is different.
    step(a + 512, write=(a + 1024, 0, 1, 789))
    step(a + 512)
    # Fills are independent of cache eligibility; writes replace data.
    for flags in (normal ^ 32, normal ^ 16, normal ^ 256, normal | 64, normal ^ 2):
        step(a, flags, write=(a, 0, 0, rng.getrandbits(36)))
        step(a)
    # A virtual AC must never hit even if a test supplies a directory entry.
    step(7, write=(7, 0, 0, 12))
    step(7)
    # Pair sweep invalidates both banks, and only the selected offset.
    for i in range(512):
        a = 0o35000 + i
        step(a, write=(a, 0, 0, i))
    for i in range(256):
        step(0o35000 + i, sweep=i)
        step(0o35400 + i)
        if i < 255:
            step(0o35000 + i + 1)
    for i in range(512):
        step(0o35000 + i)
    # Mix writes, replacements, lookup context, physical fills and sweeps.
    for _ in range(8192):
        a = (rng.randrange(512) << 9) | rng.randrange(512)
        index = a % 512
        user = rng.randrange(2)
        flags = normal | (513 if user else 0)
        action = rng.randrange(5)
        if action == 0:
            step(a, flags, write=(a, user, 0, rng.getrandbits(36)))
        elif action == 1:
            step(a, flags, write=(a, user, 1, rng.getrandbits(36)))
        elif action == 2:
            step(a, flags, sweep=index % 256)
        elif action == 3 and index in directory:
            addr, u, _ = directory[index]
            step(addr, normal | (513 if u else 0))
        else:
            step(a, flags ^ (1 << rng.randrange(11)))
    with tempfile.TemporaryDirectory(prefix="p10perf-ks10-cache-v1.", dir=tmp) as path:
        d = Path(path)
        v = d / "vectors-v1.txt"
        v.write_text("".join(" ".join("%x" % x for x in r) + "\n" for r in rows),
                     encoding="ascii")
        tb = d / "tb-v1.sv"
        tb.write_text(BENCH, encoding="ascii")
        exe = d / "tb-v1.vvp"
        lib = ["-B", str(args.ivl_lib)] if args.ivl_lib else []
        subprocess.run([args.iverilog, *lib, "-g2012", "-Wall", "-s", "tb",
                        "-o", str(exe), str(args.module), str(tb)], check=True)
        lib = ["-M", str(args.ivl_lib)] if args.ivl_lib else []
        out = subprocess.check_output([args.vvp, *lib, str(exe),
                                       "+vectors=" + str(v)], text=True)
        assert "CACHE PASS %d" % len(rows) in out, out
        print(out, end="")


if __name__ == "__main__":
    main()
