#!/usr/bin/env python3
"""Verify versioned historical timing reference datasets and CLI compatibility."""
import argparse
import csv
import io
import os
from pathlib import Path
import subprocess
import re
import tempfile


def replay_simh(samples, simulator):
    """Replay the reference words and checked state with ordinary SIMH STEP.

    This is a semantic comparison only: SIMH does not reproduce the
    Type 162/161C physical residence or pulse timing of the AAP rows.
    Keep the real console commands and replies as diagnostic evidence.
    """
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="pdp6-reference-simh.", dir=tmp))
    print("SIMH evidence:", work, flush=True)
    commands = ["set cpu 16k"]
    if any(r.get("pi_device_replay") or r.get("io_replay") for r in samples):
        commands.extend(["set ptp enabled", "set ptr enabled"])
    for r in samples:
        commands.extend(["echo REFERENCE_CASE " + r["case"], "reset all",
                         "d flags 0", "d 1 " + r["ac_before_octal"],
                         "d 2 " + r["ac_next_before_octal"]])
        if r.get("pi_transfer_replay") or r.get("io_replay"):
            tape = work / ("tape-" + r["case"] + ".pt")
            tape.write_bytes(bytes([0o253]) if r["device"] == "PTR" else b"")
            dev = r["device"].lower()
            commands.extend(["attach " + dev + " " + str(tape), "d " + dev + " time " + ("1000" if r.get("pi_block_replay") and dev == "ptp" else "1")])
        if r["data_address_octal"] != "-":
            commands.append("d " + r["data_address_octal"] + " " + r["operand_octal"])
        for address, value, _ in r.get("extra_words", []):
            commands.append("d " + address + " " + value)
        if r.get("stage") != "fetch":
            commands.append("d " + r.get("physical_pc_octal", r["pc_octal"]) + " " +
                            r["instruction_octal"])
        if r.get("pi_user_replay"):
            # Posting via CONO updates SIMH's internal pending indication;
            # depositing PIR alone does not model a posted request.
            commands.extend(["d pienb 0", "d 700 %012o" % (0o700600004000 | (0o200 >> int(r["channel"]))),
                             "d pc 700", "step 1", "ex pir", "ex pipend"])
        if r.get("io_replay"):
            # Prepare the real device outside the measured instruction.
            # A reader service consumes the attached byte; the punch
            # ready state is established by its guest CONO instruction.
            reader = r["device"] == "PTR"
            commands.extend(["d pienb 0", "d pie 177", "d 700 " + ("710600000020" if reader else "710200000010"),
                             "d 701 255000000000", "d pc 700", "step 2",
                             "ex " + r["device"].lower() + " status",
                             "d " + r["device"].lower() + " time 1000"])
        if r.get("initial_mode") == "user":
            commands.extend(["d pl %o" % ((int(r["protection_page_octal"], 8) << 10) | 0o1777),
                             "d rl %o" % (int(r["relocation_page_octal"], 8) << 10),
                             "d flags 200"])
        if r.get("io_user_allowed"):
            commands.append("d userio 1")
        if "initial_user_io" in r:
            commands.append("d userio " + r["initial_user_io"])
        commands.append("d pc " + r["pc_octal"])
        if r.get("fault_replay"):
            commands.extend(["d aprirq 6", "d pie 2", "d pienb 1",
                             "break 1201", "go"])
        elif r.get("pi_replay"):
            commands.extend(["d pienb " + r["pi_enabled"], "d pie 177",
                             "d pih " + r["initial_hold_octal"]])
            for pc, values in r.get("checkpoints", []):
                commands.extend(["break " + pc, "go"])
                commands.extend("ex " + addr for addr, _ in values)
                commands.append("nobreak " + pc)
            commands.extend(["break " + r["next_pc_octal"], "go"])
        else:
            commands.append("step 1")
        commands.extend(["ex pc", "ex 1", "ex 2"])
        if r["data_after_octal"] != "-":
            commands.append("ex " + r["data_address_octal"])
        for address, _, _ in r.get("extra_words", []):
            commands.append("ex " + address)
        if r.get("fault_replay"):
            commands.extend(["ex flags", "ex memprot", "ex nxm", "ex pih", "nobreak 1201"])
        if r.get("pi_user_replay"):
            commands.extend(["ex flags", "ex rl", "ex pl"])
        if r.get("pi_replay"):
            commands.extend(["ex pih", "ex pir", "ex pienb", "ex pie",
                             "nobreak " + r["next_pc_octal"]])
        if "final_user_io" in r:
            commands.append("ex userio")
        if r.get("io_replay"):
            commands.extend(["ex pih", "ex pir", "ex pienb", "ex " + r["device"].lower() + " status"])
        if r.get("contention_replay"):
            commands.extend(["ex ptp status", "ex ptr status"])

        if r.get("io_user_allowed") or r.get("io_attached_trap"):
            commands.extend(["ex flags", "ex userio", "ex rl", "ex pl"])

        if (r.get("pi_block_replay") and r["device"] == "PTP") or r.get("io_output"):
            # Finish the delayed punch operation outside the measured
            # CPU sequence. Disable PI so its new ready request cannot
            # start another transfer, and execute a private idle loop.
            commands.extend(["d pienb 0", "d flags 0", "d 700 254000000700", "d pc 700", "step 1500"])
        if r.get("pi_transfer_replay") or r.get("io_replay"):
            commands.append("detach " + r["device"].lower())
    commands.extend(["echo REFERENCE_END", "quit"])
    script = work / "replay.ini"
    script.write_text("\n".join(commands) + "\n", encoding="ascii")
    result = subprocess.run([simulator, str(script)], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, timeout=90)
    (work / "replay.log").write_text(result.stdout, encoding="ascii")
    assert result.returncode == 0, result.stdout[-2000:]
    blocks = re.split(r"^REFERENCE_CASE ([0-9]+)$", result.stdout, flags=re.M)
    assert len(blocks) == 1 + 2 * len(samples)
    assert re.fullmatch(r"\s*PDP6 simulator[^\n]*\s*", blocks[0]), blocks[0]
    count = 0
    with (work / "comparison.tsv").open("w", encoding="ascii", newline="") as out:
        writer = csv.writer(out, delimiter="\t", lineterminator="\n")
        writer.writerow(["case", "opcode", "operation", "memory", "status"])
        for i, row in enumerate(samples):
            assert blocks[2 * i + 1] == row["case"]
            lines = blocks[2 * i + 2].strip().splitlines()
            if i == len(samples) - 1:
                assert lines[-2:] == ["REFERENCE_END", "Goodbye"]
                lines = lines[:-2]
            if (row.get("pi_block_replay") and row["device"] == "PTP") or row.get("io_output"):
                assert re.fullmatch(r"Step expired, PC: 000700 \(.*\)", lines.pop())
                while lines and not lines[-1].strip():
                    lines.pop()
            # Observe each real handler entry in multi-instruction PI runs.
            # Breakpoints inspect but do not modify guest or PI state.
            checkpoint_good = True
            if row.get("io_replay"):
                assert re.fullmatch(r"Step expired, PC: 000702 \(.*\)", lines.pop(0))
                match = re.fullmatch(r"STATUS:\s*([0-7]+)", lines.pop(0))
                assert match and int(match[1], 8) == 0o10, (row["case"], match)
            if row.get("pi_user_replay"):
                assert re.fullmatch(r"Step expired, PC: 000701 \(.*\)", lines.pop(0))
                for name, value in (("PIR", 0o200 >> int(row["channel"])), ("PIPEND", 1)):
                    match = re.fullmatch(name + r":\s*([0-7]+)", lines.pop(0))
                    assert match and int(match[1], 8) == value, row["case"]
            for pc, values in row.get("checkpoints", []):
                while lines and not lines[0].strip():
                    lines.pop(0)
                stop = re.fullmatch(r"Breakpoint, PC: ([0-7]+) \(.*\)", lines.pop(0))
                assert stop, (row["case"], pc)
                checkpoint_good &= int(stop[1], 8) == int(pc, 8)
                for address, value in values:
                    match = re.fullmatch(r"([A-Z]+|[0-7]+):\s*([0-7]+)", lines.pop(0))
                    assert match, (row["case"], address)
                    reg = address.split()[-1].upper()
                    assert (match[1] == reg if reg.isalpha() else int(match[1], 8) == int(reg, 8))
                    checkpoint_good &= int(match[2], 8) == int(value, 8)
            while lines and not lines[0].strip():
                lines.pop(0)
            stop_type = "Breakpoint" if row.get("fault_replay") or row.get("pi_replay") else "Step expired"
            stop = re.fullmatch(stop_type + r", PC: ([0-7]+) \(.*\)", lines[0])
            assert stop, (row["case"], lines)
            expected = [("PC", row["next_pc_octal"]), ("1", row["ac_after_octal"]),
                        ("2", row["ac_next_after_octal"])]
            if row["data_after_octal"] != "-":
                expected.append((row["data_address_octal"], row["data_after_octal"]))
            expected.extend((address, value) for address, _, value in
                            row.get("extra_words", []))
            if row.get("fault_replay"):
                expected.extend([("FLAGS", "-"), ("MEMPROT", "1" if row["operation"] == "protection" else "0"),
                                 ("NXM", "1" if row["operation"] == "nxm" else "0"), ("PIH", "2")])
            if row.get("pi_user_replay"):
                expected.extend([("FLAGS", "200"), ("RL", "%o" % (int(row["relocation_page_octal"], 8) << 10)), ("PL", "1777")])
            if row.get("pi_replay"):
                expected.extend([("PIH", row["final_hold_octal"]),
                                 ("PIR", row["final_pending_octal"]),
                                 ("PIENB", "1" if row.get("contention_replay") else row["pi_enabled"]), ("PIE", "177")])
            if "final_user_io" in row:
                expected.append(("USERIO", row["final_user_io"]))
            if row.get("io_replay"):
                expected.extend([("PIH", "000"), ("PIR", "000"), ("PIENB", "0"), ("STATUS", row["status_octal"])])
            if row.get("io_user_allowed") or row.get("io_attached_trap"):
                expected.extend([("FLAGS", "200" if row.get("io_user_allowed") else "-"),
                    ("USERIO", "1" if row.get("io_user_allowed") else "0"),
                    ("RL", "%o" % (int(row["relocation_page_octal"],8)<<10)), ("PL", "1777")])
            if row.get("contention_replay"):
                expected.extend([("STATUS", "100"), ("STATUS", "000")])
            assert len(lines) == len(expected) + 1, (row["case"], lines)
            good = checkpoint_good and int(stop[1], 8) == int(row["next_pc_octal"], 8)
            for line, (address, value) in zip(lines[1:], expected):
                match = re.fullmatch(r"([A-Z]+|[0-7]+):\s*([0-7]+)", line)
                assert match, (row["case"], line)
                assert (match[1] == address if address.isalpha() else
                        int(match[1], 8) == int(address, 8)), (row["case"], line)
                good &= value == "-" or int(match[2], 8) == int(value, 8)
                if address == "FLAGS" and not (row.get("pi_user_replay") or row.get("io_user_allowed")):
                    good &= not (int(match[2], 8) & 0o200)
            if row.get("pi_transfer_replay"):
                good &= (work / ("tape-" + row["case"] + ".pt")).read_bytes() == bytes([0o253])
            if row.get("io_replay"):
                content = bytes([0o253]) if row["device"] == "PTR" or row.get("io_output") else b""
                good &= (work / ("tape-" + row["case"] + ".pt")).read_bytes() == content
            count += good
            writer.writerow([row["case"], row["opcode_octal"], row["operation"],
                             row["memory"], "PASS" if good else "FAIL"])
    print("PDP-6 SIMH reference semantics: %d/%d" % (count, len(samples)))
    assert count == len(samples), work


def apr_permission_rows():
    """Shared C/SIMH and RTL permission matrix, including model-only rows."""
    path = Path(__file__).resolve().parents[1] / "manifests/PDP6-APR-PERMISSION.tsv"
    rows = list(csv.DictReader((l for l in path.read_text().splitlines()
                                if not l.startswith("#")), delimiter="\t"))
    assert len(rows) == 24
    assert {(r["memory"], int(r["initial_permission"]), int(r["mask_octal"], 8)) for r in rows} == {
        (m, initial, mask) for m in ("fast162", "core161c", "all-core161c")
        for initial in (0, 1) for mask in (0, 0o40000, 0o100000, 0o140000)}
    return rows


def replay_apr_permission(simulator):
    """CONO APR permission controls and subsequent CONI, in executive mode."""
    rows = apr_permission_rows()
    samples = []
    for i, r in enumerate(rows, 1):
        pc = 0o10 if r["memory"] == "fast162" else 0o1000
        mask = int(r["mask_octal"], 8)
        initial = int(r["initial_permission"])
        # DEC bit 20 sets, bit 21 clears. Set-last for the combined
        # mask is only the existing software model convention.
        final = 1 if mask & 0o100000 else 0 if mask & 0o40000 else initial
        assert int(r["pc_octal"], 8) == pc and int(r["next_pc_octal"], 8) == pc+2
        assert int(r["final_permission"]) == final
        assert int(r["status_octal"], 8) == final * 0o100000
        assert int(r["logical_ticks"]) == (8431 if pc == 0o10 else 11852)
        samples.append(dict(case=str(i), opcode_octal="700",
                            operation="APR-permission-model-only" if mask == 0o140000 else "APR-permission",
                            memory=r["memory"], pc_octal=r["pc_octal"], next_pc_octal=r["next_pc_octal"],
                            instruction_octal="%012o" % (0o700200000000|mask),
                            ac_before_octal="123456701234", ac_after_octal="123456701234",
                            ac_next_before_octal="765432107654", ac_next_after_octal="765432107654",
                            data_address_octal="1600", operand_octal="777777777777",
                            data_after_octal=r["status_octal"],
                            extra_words=[("%o" % (pc+1), "700240001600", "700240001600")],
                            initial_user_io=str(initial), final_user_io=str(final),
                            pi_replay=True, pi_enabled="0", initial_hold_octal="0",
                            final_hold_octal="0", final_pending_octal="0"))
    replay_simh(samples, simulator)


def replay_apr_permission_rtl(fpdpga):
    """Check the actual PDP-6 CPA latch at its decoded signal boundary."""
    root = Path(__file__).resolve().parents[1]
    fpdpga = Path(fpdpga).resolve()
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="pdp6-rtl-permission.", dir=tmp))
    print("PDP-6 CPA RTL evidence:", work, flush=True)
    # Memory placement is irrelevant at the decoded CPA boundary. Reuse
    # the eight unique states from the existing 24-row guest matrix.
    cases = sorted({(r["initial_permission"], r["mask_octal"], r["final_permission"])
                    for r in apr_permission_rows()})
    assert len(cases) == 8
    fixture = work / "cases.txt"
    fixture.write_text("".join(" ".join(row) + "\n" for row in cases), encoding="ascii")
    top = "pdp6_apr_permission_test"
    sources = [root / "misc/compat/pdp6-apr-permission.sv", fpdpga / "pdp6/apr.v"]
    sources.extend(fpdpga / "rtl" / name for name in ("helpers.v", "modules_50.v", "dly_50.v"))
    build = work / "build"
    cmd = ["verilator", "--binary", "--timing", "-Wno-fatal", "--top-module", top,
           "-Dsimulation", "-j", "4", "--Mdir", str(build)] + list(map(str, sources))
    with (work / "build.log").open("w") as log:
        subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=300)
    run = subprocess.run([str(build / ("V" + top)), "+fixture=" + str(fixture)],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=20)
    (work / "test.log").write_text(run.stdout, encoding="ascii")
    print(run.stdout, end="", flush=True)
    assert run.returncode == 0 and "PDP6 CPA permission: 16/16" in run.stdout, work
    return work


def replay_historical_permission(simulator):
    """Original part3 user-IOT maintenance fragment, shared with AAP."""
    root = Path(__file__).resolve().parents[1]
    image = root / "misc/compat/pdp6-part3-user-iot.inc"
    words = re.findall(r"\{0([0-7]+), 0([0-7]+)ULL\}", image.read_text())
    assert len(words) == 74 and len({a for a, _ in words}) == 74
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="pdp6-part3-simh.", dir=tmp))
    commands = ["set cpu 16k", "reset all"]
    commands.extend("d " + a + " " + v for a, v in words)
    commands.extend(["d pc 4210", "break 4307", "go", "ex pc", "ex 4275",
                     "ex 4303", "ex userio", "ex flags", "quit"])
    ini = work / "replay.ini"
    ini.write_text("\n".join(commands) + "\n")
    result = subprocess.run([simulator, str(ini)], capture_output=True, text=True, timeout=15)
    (work / "replay.log").write_text(result.stdout + result.stderr)
    assert result.returncode == 0 and "Breakpoint, PC: 004307" in result.stdout, work
    observed = dict(re.findall(r"^([A-Z]+|[0-7]+):\s*([0-7]+)$", result.stdout, re.M))
    assert int(observed["PC"], 8) == 0o4307
    assert int(observed["4275"], 8) == 0o004000004275
    assert int(observed["4303"], 8) == 0o040000004303
    assert int(observed["USERIO"], 8) == 0 and not int(observed["FLAGS"], 8) & 0o200
    print("SIMH original part3 user IOT diagnostic: PASS", work, flush=True)


def replay_binary_tape(simulator):
    """Real binary PTR/PTP transfers, including every incomplete length."""
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="pdp6-binary-simh.", dir=tmp))
    commands = ["set cpu 16k", "set ptr enabled", "set ptp enabled"]
    expected = []
    for mode, pc in enumerate((0o10, 0o1000, 0o1000)):
        for length in range(8):
            punch = length == 7
            dev = "ptp" if punch else "ptr"
            case = len(expected)+1
            tape = work / ("tape-%d.pt" % case)
            if punch:
                tape.write_bytes(b"")
                words = [0o710200000041, 0o710140001600, 0o710240001602,
                         0o710140001601, 0o710240001603]
                data = [0o377,0o100,0,0]
                want = [0o377,0o100,0o51,0o51]
                output = bytes([0o277,0o200])
            else:
                content = bytes([0,0o177]) + bytes(0o200 | ((0o123456701234 >> (30-6*k)) & 0o77) for k in range(6))
                content += bytes([0,0o177]) + bytes(0o200 | ((0o765432107654 >> (30-6*k)) & 0o77) for k in range(length))
                tape.write_bytes(content)
                words = [0o710600000061,0o710640001600,0o710440001601,
                         0o710640001602,0o710440001603 if length == 6 else 0o255000000000,
                         0o710640001604]
                data = [0o777777777777]*5
                want = [0o51,0o123456701234,0o51 if length == 6 else 0o61,
                        0o765432107654 if length == 6 else 0o777777777777,0o61]
                output = content
            commands.extend(["echo CASE %d" % case,"reset all", "attach " + dev + " " + str(tape),
                             "d " + dev + " time 1", "d pienb 0", "d pie 0",
                             "d 1 123456701234", "d 2 765432107654"])
            commands.extend("d %o %012o" % (pc+i,v) for i,v in enumerate(words))
            commands.extend("d %o %012o" % (0o1600+i,v) for i,v in enumerate(data))
            commands.extend(["d pc %o" % pc, "step %d" % len(words), "ex pc", "ex 1", "ex 2", "ex pih", "ex pir", "ex pienb"])
            commands.extend("ex %o" % (0o1600+i) for i in range(len(data)))
            commands.extend(["ex " + dev + " status", "detach " + dev])
            values = {"PC":pc+len(words),"1":0o123456701234,"2":0o765432107654,
                      "PIH":0,"PIR":0,"PIENB":0,"STATUS":want[-1]}
            values.update({"%o" % (0o1600+i):v for i,v in enumerate(want)})
            expected.append((values,tape,output))
    commands.extend(["echo END", "quit"])
    ini = work / "replay.ini"
    ini.write_text("\n".join(commands)+"\n")
    result = subprocess.run([simulator,str(ini)],capture_output=True,text=True,timeout=30)
    (work / "replay.log").write_text(result.stdout+result.stderr)
    assert result.returncode == 0, work
    blocks = re.split(r"^CASE (\d+)$",result.stdout,flags=re.M)
    assert len(blocks) == 49, work
    for i,(values,tape,output) in enumerate(expected,1):
        assert int(blocks[2*i-1]) == i
        observed = {k:int(v,8) for k,v in re.findall(r"^([A-Z]+|[0-7]+):\s*([0-7]+)$",blocks[2*i],re.M)}
        assert observed == values and tape.read_bytes() == output, (work,i,observed,values)
    print("SIMH binary tape: PASS (21 reader, 3 punch cases)",work,flush=True)


def replay_binary_resume(simulator):
    """Resume a partly read binary word by attaching its continuation.

    Use a real enabled PI, BLKI even vector, and JSR/JEN odd vector.
    The reattached reader completes at the resumed instruction boundary.
    """
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="pdp6-binary-resume-simh.", dir=tmp))
    commands = ["set cpu 16k", "set ptr enabled"]
    expected = []
    value = 0o123456701234
    tape = bytes(0o200 | ((value >> (30-6*k)) & 0o77) for k in range(6))
    for pc in (0o10,0o1000,0o1000):
        for ch in range(1,8):
            for split in range(6):
                for ov in range(2):
                    case = len(expected)+1
                    first = work / ("first-%d.pt" % case)
                    rest = work / ("rest-%d.pt" % case)
                    first.write_bytes(bytes([0,127])+tape[:split])
                    rest.write_bytes(bytes([0,127])+tape[split:])
                    h = 0o1400+8*ch
                    pointer = ((0o777777 if ov else 0o777776)<<18)|0o1600
                    words = {pc:0o710600000060|ch,pc+1:0o710640001602,
                             pc+2:0o255000000000,pc+3:0o710600000000,
                             0o40+2*ch:0o710400001600,0o41+2*ch:0o264000000000|h,
                             h:0o777777777777,h+1:0o254420000000|h,
                             0o1600:pointer,0o1601:0o777777777777,0o1602:0o777777777777,
                             1:0o123456701234,2:0o765432107654}
                    commands.extend(["echo CASE %d"%case,"reset all","attach ptr "+str(first),
                                     "d ptr time 1","d pienb 1","d pie 177"])
                    commands.extend("d %o %012o"%(a,v) for a,v in words.items())
                    commands.extend(["d pc %o"%pc,"step 2","ex pc","ex ptr status","ex pir","ex pih","ex 1602",
                                     "detach ptr","attach ptr "+str(rest),"break %o"%(pc+4),"go",
                                     "ex pc","ex ptr status","ex pir","ex pih","ex %o"%h,"ex 1600","ex 1601","ex 1602","ex 1","ex 2",
                                     "nobreak %o"%(pc+4),"detach ptr"])
                    before = [("PC",pc+2),("STATUS",0o60|ch),("PIR",0),("PIH",0),("1602",0o60|ch)]
                    after = [("PC",pc+4),("STATUS",0),("PIR",0),("PIH",0),("%o"%h,pc+2 if ov else 0o777777777777),
                             ("1600",((0 if ov else 0o777777)<<18)|0o1601),("1601",value),("1602",0o60|ch),
                             ("1",0o123456701234),("2",0o765432107654)]
                    expected.append(before+after)
    commands.extend(["echo END","quit"])
    ini=work/"replay.ini"
    ini.write_text("\n".join(commands)+"\n")
    result=subprocess.run([simulator,str(ini)],capture_output=True,text=True,timeout=60)
    (work/"replay.log").write_text(result.stdout+result.stderr)
    assert result.returncode==0,work
    blocks=re.split(r"^CASE (\d+)$",result.stdout,flags=re.M)
    assert len(blocks)==505,work
    passed=0
    rows=[]
    for i,want in enumerate(expected,1):
        assert int(blocks[2*i-1])==i
        observed=[(k,int(v,8)) for k,v in re.findall(r"^([A-Z]+|[0-7]+):\s*([0-7]+)$",blocks[2*i],re.M)]
        good=observed==want and "Breakpoint, PC:" in blocks[2*i] and "Step expired, PC:" in blocks[2*i]
        passed+=good
        rows.append("%d\t%s"%(i,"PASS" if good else "FAIL"))
    (work/"comparison.tsv").write_text("case\tstatus\n"+"\n".join(rows)+"\n")
    print("SIMH binary resume PI BLKI: %d/252"%passed,work,flush=True)
    assert passed==252,work


def replay_binary_stream(simulator):
    """Binary PI BLKI/BLKO streams ending with count overflow."""
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="pdp6-binary-stream-simh.", dir=tmp))
    commands = ["set cpu 16k", "set ptr enabled", "set ptp enabled"]
    values = (0o123456701234,0o765432107654,0o377,0o777777777777,0o400000000000,0)
    expected = []
    for pc in (0o10,0o1000,0o1000):
        for dev in ("ptp","ptr"):
            punch = dev == "ptp"
            code = 0o20 if punch else 0o21
            def iot(fn,ea):
                return (0o700<<27)|(code<<26)|(fn<<23)|ea
            for ch in range(1,8):
                for n in (2,3,6):
                    case = len(expected)+1
                    tape = work / ("tape-%d.pt"%case)
                    input_data = b"" if punch else b"".join(bytes([0,127])+bytes(0o200|((v>>(30-6*k))&0o77) for k in range(6)) for v in values[:n])
                    tape.write_bytes(input_data)
                    h = 0o1400+8*ch
                    mask = 0o200>>ch
                    words = {pc:iot(4,(0o50 if punch else 0o60)|ch),pc+1:0o336000001700,pc+2:0o254000000000|(pc+1),
                             pc+3:iot(7,0o10) if punch else 0o255000000000,
                             pc+4:0o254000000000|(pc+3) if punch else 0o255000000000,pc+5:iot(4,0),
                             0o40+2*ch:iot(2 if punch else 0,0o1600),0o41+2*ch:0o264000000000|h,
                             h:0o777777777777,h+1:0o700600001000|mask,h+2:0o476000001700,h+3:0o254420000000|h,
                             0o1600:((0o1000000-n)<<18)|0o1600,0o1700:0,0o1601+n:0o1234567,
                             1:0o123456701234,2:0o765432107654}
                    words.update({0o1601+j:v if punch else 0o777777777777 for j,v in enumerate(values[:n])})
                    commands.extend(["echo CASE %d"%case,"reset all","attach "+dev+" "+str(tape),
                                     "d "+dev+" time "+("10" if punch else "1"),"d pienb 1","d pie 177"])
                    commands.extend("d %o %012o"%(a,v) for a,v in words.items())
                    commands.extend(["d pc %o"%pc,"break %o"%(h+1),"go","ex pih","ex pir","ex 1600","ex %o"%h,"nobreak %o"%(h+1),
                                     "break %o"%(pc+6),"go","ex pc","ex pih","ex pir","ex pie","ex pienb","ex "+dev+" status","ex 1700","ex 1600","ex 1","ex 2"])
                    commands.extend("ex %o"%(0o1601+j) for j in range(n+1))
                    commands.extend(["nobreak %o"%(pc+6),"detach "+dev])
                    before = [("PIH",mask),("PIR",0),("1600",0o1600+n)]
                    after = [("PC",pc+6),("PIH",0),("PIR",0),("PIE",0o177&~mask),("PIENB",1),("STATUS",0),
                             ("1700",0o777777777777),("1600",0o1600+n),("1",values[0]),("2",values[1])]
                    after += [("%o"%(0o1601+j),v) for j,v in enumerate(values[:n]+(0o1234567,))]
                    output = bytes(0o200|(v&0o77) for v in values[:n]) if punch else input_data
                    expected.append((before,after,h,pc,tape,output))
    commands.extend(["echo END","quit"])
    ini=work/"replay.ini"
    ini.write_text("\n".join(commands)+"\n")
    result=subprocess.run([simulator,str(ini)],capture_output=True,text=True,timeout=60)
    (work / "replay.log").write_text(result.stdout+result.stderr)
    assert result.returncode==0,work
    blocks=re.split(r"^CASE (\d+)$",result.stdout,flags=re.M)
    assert len(blocks)==253,work
    rows=[]
    for i,(before,after,h,pc,tape,output) in enumerate(expected,1):
        assert int(blocks[2*i-1])==i
        observed=[(k,int(v,8)) for k,v in re.findall(r"^([A-Z]+|[0-7]+):\s*([0-7]+)$",blocks[2*i],re.M)]
        good=(len(observed)==len(before)+len(after)+1 and observed[:3]==before and observed[3][0]=="%o"%h
              and observed[3][1]&0o777777 in (pc+1,pc+2) and observed[4:]==after
              and blocks[2*i].count("Breakpoint, PC:")==2 and tape.read_bytes()==output)
        rows.append("%d\t%s"%(i,"PASS" if good else "FAIL"))
    (work/"comparison.tsv").write_text("case\tstatus\n"+"\n".join(rows)+"\n")
    passed=sum(r.endswith("PASS") for r in rows)
    print("SIMH binary PI streams: %d/126"%passed,work,flush=True)
    assert passed==126,work


def replay_binary_abort(simulator):
    """Cancel an unfinished word through guest CONO or APR I/O reset."""
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="pdp6-binary-abort-simh.", dir=tmp))
    commands = ["set cpu 16k", "set ptr enabled"]
    expected = []
    def tape_word(v):
        return bytes(0o200|((v>>(30-6*k))&0o77) for k in range(6))
    for pc in (0o10,0o1000,0o1000):
        for split in range(6):
            for reset in range(2):
                case=len(expected)+1
                first=work/("first-%d.pt"%case)
                fresh=work/("fresh-%d.pt"%case)
                first.write_bytes(bytes([0,127])+tape_word(0o123456701234)[:split])
                fresh.write_bytes(bytes([0,127])+tape_word(0o765432107654))
                words=(0o710600000061,0o710640001600,0o700200200000 if reset else 0o710600000000,
                       0o710640001601,0o710600000061,0o710640001602,0o710440001603,0o710600000000)
                commands.extend(["echo CASE %d"%case,"reset all","attach ptr "+str(first),"d ptr time 1","d pienb 0","d pie 0",
                                 "d 1 123456701234","d 2 765432107654"])
                commands.extend("d %o %012o"%(pc+i,v) for i,v in enumerate(words))
                commands.extend("d %o 777777777777"%a for a in range(0o1600,0o1604))
                commands.extend(["d pc %o"%pc,"step 2","ex pc","ex ptr status","ex 1600","ex pir","ex pih",
                                 "step 2","ex pc","ex ptr status","ex 1601","ex pir","ex pih",
                                 "detach ptr","attach ptr "+str(fresh),"step 4","ex pc","ex ptr status","ex pir","ex pih","ex pienb",
                                 "ex 1600","ex 1601","ex 1602","ex 1603","ex 1","ex 2","detach ptr"])
                expected.append([("PC",pc+2),("STATUS",0o61),("1600",0o61),("PIR",0),("PIH",0),
                                 ("PC",pc+4),("STATUS",0),("1601",0),("PIR",0),("PIH",0),
                                 ("PC",pc+8),("STATUS",0),("PIR",0),("PIH",0),("PIENB",0),
                                 ("1600",0o61),("1601",0),("1602",0o51),("1603",0o765432107654),("1",0o123456701234),("2",0o765432107654)])
    commands.extend(["echo END","quit"])
    ini=work/"replay.ini"
    ini.write_text("\n".join(commands)+"\n")
    result=subprocess.run([simulator,str(ini)],capture_output=True,text=True,timeout=30)
    (work/"replay.log").write_text(result.stdout+result.stderr)
    assert result.returncode==0,work
    blocks=re.split(r"^CASE (\d+)$",result.stdout,flags=re.M)
    assert len(blocks)==73,work
    rows=[]
    for i,want in enumerate(expected,1):
        assert int(blocks[2*i-1])==i
        observed=[(k,int(v,8)) for k,v in re.findall(r"^([A-Z]+|[0-7]+):\s*([0-7]+)$",blocks[2*i],re.M)]
        good=observed==want and blocks[2*i].count("Step expired, PC:")==3
        rows.append("%d\t%s"%(i,"PASS" if good else "FAIL"))
    (work/"comparison.tsv").write_text("case\tstatus\n"+"\n".join(rows)+"\n")
    passed=sum(r.endswith("PASS") for r in rows)
    print("SIMH binary reader abort: %d/36"%passed,work,flush=True)
    assert passed==36,work


def replay_fault_no_pi(simulator):
    """APR faults without PI acceptance, including latched requests."""
    root = Path(__file__).resolve().parents[1]
    path = root / "manifests/PDP6-APR-NO-PI.tsv"
    rows = list(csv.DictReader((l for l in path.read_text().splitlines() if not l.startswith("#")), delimiter="\t"))
    assert len(rows) == 84 and len({tuple(r.values()) for r in rows}) == 84
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="pdp6-fault-no-pi-simh.", dir=tmp))
    commands = ["set cpu 16k"]
    for i, row in enumerate(rows, 1):
        pc = int(row["pc"], 8)
        commands.extend(["echo CASE %d" % i, "reset all", "d nxmstop " + row["memory_disable"],
                         "d aprirq 6", "d pie 2", "d pienb 0", "d 1 123456701234", "d 2 765432107654", "d 0 0",
                         "d 40 777777777777", "d 41 264000001300", "d 1300 777777777777", "d 54 264000001200",
                         "d 1200 777777777777", "d 2000 7654321", "d 4000 1234567"])
        if row["stage"] != "1":
            commands.append("d " + row["physical_pc"] + " " + row["instruction"])
        commands.extend(["d flags " + ("200" if row["user"] == "1" else "0"),
                         "d rl %o" % (int(row["relocation"], 8) << 10),
                         "d pl %o" % ((int(row["protection"], 8)+1)*1024-1), "d pc %o" % pc, "step 1",
                         "ex pc", "ex 1", "ex 2", "ex flags", "ex pir", "ex pih", "ex pienb", "ex memprot", "ex nxm",
                         "ex 40", "ex 1300", "ex 1200", "ex 2000", "ex 4000", "ex nxmstop"])
    commands.extend(["echo END", "quit"])
    ini = work / "replay.ini"
    ini.write_text("\n".join(commands) + "\n")
    result = subprocess.run([simulator, str(ini)], capture_output=True, text=True, timeout=30)
    (work / "replay.log").write_text(result.stdout + result.stderr)
    assert result.returncode == 0 and "Invalid argument" not in result.stdout, work
    blocks = re.split(r"^CASE (\d+)$", result.stdout, flags=re.M)
    assert len(blocks) == 169, work
    compared = []
    for i, row in enumerate(rows, 1):
        wait = int(row["memory_disable"])
        trap = int(row["uuo"])
        pc = int(row["pc"], 8)
        observed = {k:int(v, 8) for k,v in re.findall(r"^([A-Z0-9]+):\s*([0-7]+)$", blocks[2*i], re.M)}
        want = {"PC":int(row["next_pc"], 8), "1":int(row["ac1"], 8), "2":0o765432107654,
                "PIH":0, "PIENB":0, "MEMPROT":int(row["operation"] == "protection"), "NXM":int(row["operation"] == "nxm"),
                "40":0 if trap else 0o777777777777, "1300":((pc+1)|(0o10000000000 if row["user"] == "1" else 0)) if trap else 0o777777777777,
                "1200":0o777777777777, "2000":0o7654321, "4000":0o1234567, "NXMSTOP":wait}
        good = all(observed.get(k) == v for k,v in want.items()) and bool(observed.get("FLAGS", 0)&0o200) == bool(int(row["final_user"]))
        good &= ("Invalid access, PC:" if wait else "Step expired, PC:") in blocks[2*i]
        # Check the stored PIR independently of global PI enable.
        pir_match = observed.get("PIR") == int(row["pir"])
        compared.append((i, wait, "PASS" if good else "FAIL", "PASS" if pir_match else "DIFFERENT"))
    (work / "comparison.tsv").write_text("case\tmemory_disable\tarchitectural_state\tpir\n"+"\n".join("%d\t%d\t%s\t%s" % r for r in compared)+"\n")
    assert all(r[2] == "PASS" for r in compared), work
    assert all(r[3] == "PASS" for r in compared), work
    unresolved = sum(r[3] != "PASS" for r in compared)
    print("SIMH APR no-PI: 84/84 architectural snapshots; 28/28 memory-stop; %d PIR differences" % unresolved, work, flush=True)


def replay_device_latch(simulator):
    """External ready requests survive withdrawal and subsequent masking."""
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="pdp6-device-latch-simh.", dir=tmp))
    commands = ["set cpu 16k", "set ptr enabled", "set ptp enabled"]
    expected = []
    for pc in (0o10,0o1000,0o1000):
        for dev in ("ptp","ptr"):
            base = 0o710200000000 if dev == "ptp" else 0o710600000000
            for ch in range(1,8):
                mask = 0o200 >> ch
                h = 0o1400+8*ch
                for variant in range(3):
                    case = len(expected)+1
                    words = {pc:base|0o10|ch,pc+1:base,pc+2:0o700600001000|mask if variant==2 else 0o255000000000,
                             pc+3:0o700600000200,pc+4:0o255000000000,
                             0o40+2*ch:0o264000000000|h,h:0o777777777777,h+1:0o254420000000|h,
                             1:0o123456701234,2:0o765432107654}
                    commands.extend(["echo CASE %d"%case,"reset all","d pienb 0","d pie %o"%(mask if variant else 0)])
                    commands.extend("d %o %012o"%(a,v) for a,v in words.items())
                    commands.extend(["d pc %o"%pc,"step 2","ex pc","ex pir","ex pih","ex pienb","ex "+dev+" status",
                                     "step 1","ex pir","ex pie","break %o"%(pc+5),"go","ex pc","ex pir","ex pih","ex pienb","ex pie",
                                     "ex %o"%h,"ex 1","ex 2","ex "+dev+" status","nobreak %o"%(pc+5)])
                    status=0o100 if dev=="ptp" else 0
                    expected.append([("PC",pc+2),("PIR",mask if variant else 0),("PIH",0),("PIENB",0),("STATUS",status),
                                     ("PIR",mask if variant else 0),("PIE",mask if variant==1 else 0),
                                     ("PC",pc+5),("PIR",0),("PIH",0),("PIENB",1),("PIE",mask if variant==1 else 0),
                                     ("%o"%h,pc+4 if variant else 0o777777777777),("1",0o123456701234),("2",0o765432107654),("STATUS",status)])
    commands.extend(["echo END","quit"])
    ini=work/"replay.ini"
    ini.write_text("\n".join(commands)+"\n")
    result=subprocess.run([simulator,str(ini)],capture_output=True,text=True,timeout=30)
    (work/"replay.log").write_text(result.stdout+result.stderr)
    assert result.returncode==0,work
    blocks=re.split(r"^CASE (\d+)$",result.stdout,flags=re.M)
    assert len(blocks)==253,work
    rows=[]
    for i,want in enumerate(expected,1):
        assert int(blocks[2*i-1])==i
        observed=[(k,int(v,8)) for k,v in re.findall(r"^([A-Z]+|[0-7]+):\s*([0-7]+)$",blocks[2*i],re.M)]
        good=observed==want and blocks[2*i].count("Step expired, PC:")==2 and blocks[2*i].count("Breakpoint, PC:")==1
        rows.append("%d\t%s"%(i,"PASS" if good else "FAIL"))
    (work/"comparison.tsv").write_text("case\tstatus\n"+"\n".join(rows)+"\n")
    passed=sum(r.endswith("PASS") for r in rows)
    print("SIMH external PI latch: %d/126"%passed,work,flush=True)
    assert passed==126,work


def replay_memory_stop_pi(simulator, stop=True):
    """Shared APR fault replay for stopped and normally dispatched chains."""
    root = Path(__file__).resolve().parents[1]
    path = root / "manifests" / ("PDP6-MEMORY-STOP-PI.tsv" if stop else "PDP6-DEEP-FAULTS.tsv")
    rows = list(csv.DictReader((l for l in path.read_text().splitlines() if not l.startswith("#")), delimiter="\t"))
    count = 80 if stop else 72
    assert len(rows) == count and len({tuple(r.values()) for r in rows}) == count
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="pdp6-memory-stop-pi-simh." if stop else "pdp6-deep-fault-simh.", dir=tmp))
    commands = ["set cpu 16k"]
    expected = []
    for i, row in enumerate(rows, 1):
        pc = int(row["pc"], 8)
        user = int(row["user"])
        delta = int(row["relocation"], 8) << 10
        active = 1 if stop else int(row["pi_enabled"])
        hold, pending = (int(row["pih"], 8), int(row["pir"], 8)) if stop else (0, 0)
        depth = int(row["depth"])
        words = {0:0,1:0o123456701234,2:0o765432107654,0o40:0o777777777777,
                 0o41:0o264000001300,0o1300:0o777777777777,0o54:0o264000001200,
                 0o1200:0o777777777777,0o2000:0o7654321,0o4000:0o1234567}
        want = {"PC":int(row["next_pc"],8),"1":int(row["ac1"],8),"2":words[2],"PIH":hold,"PIR":pending,
                "PIENB":active,"PIE":2,"MEMPROT":int(row["operation"]=="protection"),"NXM":int(row["operation"]=="nxm"),"NXMSTOP":int(stop),
                "40":words[0o40],"1200":words[0o1200],"2000":words[0o2000],"4000":words[0o4000]}
        if row.get("stage") != "1":
            words[int(row["physical_pc"],8)] = int(row["instruction"],8)
        if not stop:
            want.update(PIH=2 if active else 0, PIR=0 if active else 2)
            want["1200"]=int(row["link"],8)
        for j in range(max(0,depth-1)):
            addr = 0o500+j
            ptr = (1<<22) | ((0o2000 if user else 0o40000) if j+1==depth-1 else addr+1)
            words[addr+delta]=ptr
            want["%o"%(addr+delta)]=ptr
            if delta:
                words[addr]=0o7654
                want["%o"%addr]=0o7654
        commands.extend(["echo CASE %d"%i,"reset all","d nxmstop %d"%stop,"d aprirq 6","d pie 2","d pienb 0","d pih %o"%hold])
        if pending:
            # Post a genuine software request before enabling PI.
            commands.extend(["d 700 %012o"%(0o700600004000|pending),"d pc 700","step 1"])
        commands.extend("d %o %012o"%(a,v) for a,v in words.items())
        commands.extend(["d flags "+("200" if user else "0"),"d rl %o"%delta,
                         "d pl %o"%((int(row["protection"],8)+1)*1024-1),"d pienb %d"%active,"d pc %o"%pc])
        if not stop and active:
            commands.extend(["break 1201","go","nobreak 1201"])
        else:
            commands.append("step 1")
        commands.extend("ex "+k for k in want)
        commands.append("ex flags")
        expected.append((want,user if stop or not active else 0, "Invalid access, PC:" if stop else "Breakpoint, PC:" if active else "Step expired, PC:"))
    commands.extend(["echo END","quit"])
    ini=work/"replay.ini"
    ini.write_text("\n".join(commands)+"\n")
    result=subprocess.run([simulator,str(ini)],capture_output=True,text=True,timeout=30)
    (work/"replay.log").write_text(result.stdout+result.stderr)
    assert result.returncode==0 and "Invalid argument" not in result.stdout,work
    blocks=re.split(r"^CASE (\d+)$",result.stdout,flags=re.M)
    assert len(blocks)==2*count+1,work
    compared=[]
    for i,(want,user,reason) in enumerate(expected,1):
        assert int(blocks[2*i-1])==i
        observed={k:int(v,8) for k,v in re.findall(r"^([A-Z0-9]+):\s*([0-7]+)$",blocks[2*i],re.M)}
        good=all(observed.get(k)==v for k,v in want.items()) and bool(observed.get("FLAGS",0)&0o200)==bool(user) and reason in blocks[2*i]
        compared.append("%d\t%s"%(i,"PASS" if good else "FAIL"))
    (work/"comparison.tsv").write_text("case\tstatus\n"+"\n".join(compared)+"\n")
    passed=sum(r.endswith("PASS") for r in compared)
    print(("SIMH memory-stop with active PI" if stop else "SIMH deep indirect faults") + ": %d/%d"%(passed,count),work,flush=True)
    assert passed==count,work


def replay_handler_faults(simulator):
    """Real guest PI entry, NXM, APR nesting or deferral, and JEN return."""
    root = Path(__file__).resolve().parents[1]
    path = root / "manifests/PDP6-HANDLER-FAULTS.tsv"
    rows = list(csv.DictReader((l for l in path.read_text().splitlines() if not l.startswith("#")), delimiter="\t"))
    assert len(rows) == 441 and len({tuple(r.values()) for r in rows}) == 441
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="pdp6-handler-fault-simh.", dir=tmp))
    commands = ["set cpu 16k"]
    expected = []
    for i,r in enumerate(rows,1):
        pc=int(r["pc"],8); outer=int(r["outer"]); inner=int(r["inner"]); v=int(r["variant"])
        h=0o1400+8*outer; om=0o200>>outer; im=0o200>>inner
        early=inner<outer and v==1
        words={0:0o7654,1:0o123456701234,2:0o765432107654,
               pc:0o700600004000|om,pc+1:0o255000000000,pc+2:0o255000000000,
               0o40+2*outer:0o264000000000|h,0o40+2*inner:0o264000001600,
               h:0o777777777777,h+1:((0o350 if v==2 else 0o200)<<27)|(1<<23)|0o40000|((1<<22) if v==1 else 0),
               h+2:0o255000000000,h+3:0o254420000000|h,0o1600:0o777777777777,
               0o1601:0o700200010000|inner,0o1602:0o350000001600 if early else 0o254420001600}
        if early: words[0o1603]=0o254420001600
        if outer==inner:
            # The first handler rewrites its vector before raising NXM.
            # Its own linkage must survive until JEN releases the level.
            vector=0o40+2*outer
            fault=words[h+1]
            words.update({vector:0o264000000000|h, h+1:0o200140000000|h+6,
                          h+2:0o202140000000|vector, h+3:fault,
                          h+4:0o255000000000, h+5:0o254420000000|h,
                          h+6:0o264000001600})
        commands.extend(["echo CASE %d"%i,"reset all","d nxmstop 0","d aprirq %o"%inner,"d pie 177","d pienb 1"])
        commands.extend("d %o %012o"%(a,w) for a,w in words.items())
        commands.extend(["d pc %o"%pc,"break 1601","go","ex pih","ex pir","ex nxm","ex 1600","nobreak 1601",
                         "break %o"%(pc+3),"go","ex pc","ex pih","ex pir","ex nxm","ex pienb","ex %o"%h,"ex 1600","ex 0","ex 1","ex 2","nobreak %o"%(pc+3)])
        expected.append([("PIH",im|(om if inner<outer else 0)),("PIR",0),("NXM",1),
                         ("1600",int(r["apr_link"],8)-int(early)),("PC",pc+3),("PIH",0),("PIR",0),("NXM",0),("PIENB",1),
                         ("%o"%h,int(r["outer_link"],8)),("1600",int(r["apr_link"],8)),("0",0o7654),("1",int(r["ac1"],8)),("2",0o765432107654)])
    commands.extend(["echo END","quit"])
    ini=work/"replay.ini"; ini.write_text("\n".join(commands)+"\n")
    result=subprocess.run([simulator,str(ini)],capture_output=True,text=True,timeout=60)
    (work/"replay.log").write_text(result.stdout+result.stderr)
    assert result.returncode==0,work
    blocks=re.split(r"^CASE (\d+)$",result.stdout,flags=re.M)
    assert len(blocks)==2*len(rows)+1,work
    compared=[]
    for i,want in enumerate(expected,1):
        assert int(blocks[2*i-1])==i
        observed=[(k,int(v,8)) for k,v in re.findall(r"^([A-Z0-9]+):\s*([0-7]+)$",blocks[2*i],re.M)]
        good=observed==want and blocks[2*i].count("Breakpoint, PC:")==2
        compared.append("%d\t%s"%(i,"PASS" if good else "FAIL"))
    (work/"comparison.tsv").write_text("case\tstatus\n"+"\n".join(compared)+"\n")
    passed=sum(r.endswith("PASS") for r in compared)
    print("SIMH handler NXM: %d/%d"%(passed,len(rows)),work,flush=True)
    assert passed==len(rows),work


def replay_handler_uuo(simulator):
    """Reuse the PI checkpoint replay for UUO inside a held channel."""
    path = Path(__file__).resolve().parents[1] / "manifests/PDP6-HANDLER-UUO.tsv"
    rows = list(csv.DictReader((l for l in path.read_text().splitlines()
                                if not l.startswith("#")), delimiter="\t"))
    modes = ("fast162", "core161c", "all-core161c")
    assert {(r["memory"], int(r["channel"]), int(r["opcode"], 8)) for r in rows} == {
        (m, ch, op) for m in modes for ch in range(1, 8) for op in range(64)}
    assert len(rows) == 1344
    samples = []
    for i, r in enumerate(rows, 1):
        ch, op = int(r["channel"]), int(r["opcode"], 8)
        pc = 0o10 if r["memory"] == "fast162" else 0o1000
        h = 0o1400 + 8*ch
        mask = 0o200 >> ch
        saved = (op << 27) | (1 << 23) | 0o1234
        link = 0o040000000000 | (h+2)
        assert int(r["pc"], 8) == pc and int(r["next_pc"], 8) == pc+2
        assert int(r["saved_040"], 8) == saved
        assert int(r["outer_link"], 8) == pc+1 and int(r["uuo_link"], 8) == link
        assert tuple(int(r[k]) for k in ("pi_ticks", "uuo_ticks", "logical_ticks")) == (
            (3381, 18531, 50912) if pc == 0o10 else (5751, 20901, 56202))
        words = [(0o40, 0o777777777777, saved),
                 (0o41, 0o264000001600, 0o264000001600),
                 (0o40+2*ch, 0o264000000000|h, 0o264000000000|h),
                 (h, 0o777777777777, pc+1), (h+1, saved, saved),
                 (h+2, 0o254420000000|h, 0o254420000000|h),
                 (0o1600, 0o777777777777, link),
                 (0o1601, 0o254120001600, 0o254120001600),
                 (pc+1, 0o255000000000, 0o255000000000)]
        checks = [("pih", "%o" % mask), ("pir", "0"),
                  ("40", "%012o" % saved), ("1600", "%012o" % link)]
        samples.append(dict(case=str(i), opcode_octal=r["opcode"],
                            operation="handler-UUO", memory=r["memory"],
                            pc_octal=r["pc"], next_pc_octal=r["next_pc"],
                            instruction_octal="%012o" % (0o700600004000|mask),
                            ac_before_octal="123456701234", ac_after_octal="123456701234",
                            ac_next_before_octal="765432107654", ac_next_after_octal="765432107654",
                            data_after_octal="-", data_address_octal="-",
                            pi_replay=True, pi_enabled="1", initial_hold_octal="0",
                            final_hold_octal="0", final_pending_octal="0",
                            extra_words=[("%o" % a, "%012o" % b, "%012o" % c) for a,b,c in words],
                            checkpoints=[("1601", checks), ("%o" % (h+2), checks)]))
    replay_simh(samples, simulator)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analyzer", default=str(
        Path(os.environ["PDP10_PREFIX"]) / "bin/p10perf"))
    parser.add_argument("--simh", help="optional PDP-6 SIMH executable for semantic replay")
    parser.add_argument("--pdp6-rtl", type=Path, help="optional fpdpga source root for CPA signal replay")
    args = parser.parse_args()
    tool = args.analyzer

    def run(*argv):
        return subprocess.check_output([tool, *argv], text=True)

    def table(machine):
        raw = run("reference", "--machine", machine)
        lines = raw.splitlines()
        assert all(line.isascii() for line in lines)
        if machine != "pdp6":
            assert any(line.startswith("# source=https://") for line in lines)
            assert any(line.startswith("# kind=") for line in lines)
        rows = list(csv.DictReader(io.StringIO("\n".join(
            line for line in lines if not line.startswith("#"))),
            delimiter="\t"))
        assert all(None not in row and all(v for v in row.values()) for row in rows)
        return rows

    assert run("reference") == run("reference", "--machine", "pdp6")
    pdp6 = table("pdp6")
    assert len(pdp6) == 23
    assert next(r for r in pdp6 if r["class"] == "block_transfer") == {
        "class": "block_transfer", "fast_us": "1.5+0.8*n", "slow_us": "2.4+1.2*n"}
    samples = run("reference", "--machine", "pdp6", "--dataset", "instructions")
    assert "# kind=checked-emulator-samples" in samples
    assert "# model_git=" in samples
    samples = list(csv.DictReader(io.StringIO("\n".join(
        line for line in samples.splitlines() if not line.startswith("#"))),
        delimiter="\t"))
    assert len(samples) >= 552
    assert all(int(r["logical_ticks"]) > 0 for r in samples)
    assert [int(r["case"]) for r in samples] == list(range(1, len(samples) + 1))
    for r in samples:
        assert int(r["instruction_octal"], 8) >> 27 == int(r["opcode_octal"], 8)
    movei = next(r for r in samples if r["operation"] == "MOVEI" and
                 r["memory"] == "fast162")
    assert movei["logical_ticks"] == "1601"
    assert movei["ac_after_octal"] == "000000000007"
    assert movei["addressing"] == "immediate"
    long_ops = {"141": "FADL", "145": "FADRL", "151": "FSBL",
                "155": "FSBRL", "161": "FMPL", "165": "FMPRL",
                "171": "FDVL", "175": "FDVRL"}
    for opcode, name in long_ops.items():
        long_rows = [r for r in samples if r["opcode_octal"] == opcode and
                     r["operation"] == name and r["status"] == "exact-baseline"]
        assert {r["memory"] for r in long_rows} == {
            "fast162", "core161c", "core-code-fast-data", "all-core161c"}
        assert all(r["addressing"] == "direct" and
                   r["ac_next_after_octal"] != "-" for r in long_rows)
    fadrl = next(r for r in samples if r["operation"] == "FADRL" and
                 r["memory"] == "fast162")
    assert fadrl["ac_after_octal"] == "201400000001"
    assert fadrl["ac_next_after_octal"] == "200000000000"
    assert fadrl["logical_ticks"] == "7587"
    new_ops = "142 143 152 153 162 163 172 173 227 233 237 252 253 256 264 265 266 267 324 342 343 347 361 362 363".split()
    for opcode in new_ops:
        cases = [r for r in samples if r["opcode_octal"] == opcode and
                 r["status"] == "exact-baseline"]
        assert {r["memory"] for r in cases} == {
            "fast162", "core161c", "core-code-fast-data", "all-core161c"}
        assert all(r["ac_next_after_octal"] != "-" for r in cases)
    for r in samples:
        assert len(r["next_pc_octal"]) == 6
        int(r["next_pc_octal"], 8)
    jsr = next(r for r in samples if r["operation"] == "JSR" and
               r["memory"] == "fast162")
    assert jsr["next_pc_octal"] == "000004"
    assert jsr["data_after_octal"] == "000000000011"
    xct = next(r for r in samples if r["operation"] == "XCT-MOVEI" and
               r["memory"] == "fast162")
    assert xct["next_pc_octal"] == "000011"
    assert xct["ac_after_octal"] == "000000000007"
    bad = subprocess.run([tool, "reference", "--machine", "ka10", "--dataset",
                          "instructions"], capture_output=True)
    assert bad.returncode != 0 and not bad.stdout
    trap_text = run("reference", "--machine", "pdp6", "--dataset", "traps")
    assert "# kind=checked-emulator-trap-samples" in trap_text
    trap_meta = dict(line[2:].split("=", 1) for line in trap_text.splitlines()
                     if line.startswith("# ") and "=" in line)
    traps = list(csv.DictReader(io.StringIO("\n".join(
        line for line in trap_text.splitlines() if not line.startswith("#"))),
        delimiter="\t"))
    forms = ("direct", "indexed", "indirect-low", "indirect-core",
             "indexed-indirect-low", "indexed-indirect-core")
    modes = ("fast162", "core161c", "all-core161c")
    assert len(traps) == 3456
    assert {(r["opcode_octal"], r["memory"], r["initial_mode"],
             r["relocation_page_octal"], r["addressing"]) for r in traps} == {
        ("%03o" % op, mode, initial, reloc, form) for op in range(0o100)
        for mode in modes for form in forms
        for initial, reloc in (("executive", "000"), ("user", "000"),
                               ("user", "001"))}
    io_trap_text = run("reference", "--machine", "pdp6", "--dataset", "io-traps")
    assert "# kind=checked-emulator-io-trap-samples" in io_trap_text
    io_traps = list(csv.DictReader((l for l in io_trap_text.splitlines() if not l.startswith("#")), delimiter="\t"))
    assert len(io_traps) == 576
    assert {(int(r["instruction_octal"],8) >> 23, r["memory"], r["relocation_page_octal"], r["addressing"]) for r in io_traps} == {
        (((0o700 << 27) | (dev << 26) | (fn << 23)) >> 23, mode, reloc, form)
        for dev in (0o20,0o21) for fn in range(8) for mode in modes
        for reloc in ("000","001") for form in forms}
    deltas = ((0, 0, 0), (670, 0, 4700), (580, 0, 4700),
              (4500, 4700, 4700), (1225, 0, 9400), (5250, 4700, 9400))
    for i, r in enumerate(traps + io_traps, 1):
        io_trap = i > len(traps)
        user = r["initial_mode"] == "user"
        fast = r["memory"] == "fast162"
        pc = int(r["pc_octal"], 8)
        form = forms.index(r["addressing"])
        indexed = form in (1, 4, 5)
        indirect = form >= 2
        insn = int(r["instruction_octal"], 8)
        op = int(r["opcode_octal"], 8)
        assert insn >> 27 == op
        ac = (insn >> 23) & 15
        assert io_trap or ac == 1
        assert not io_trap or user
        assert (insn >> 18) & 15 == (4 if indexed else 0)
        assert (insn >> 22) & 1 == indirect
        assert r["index_word_octal"] == ("000000000001" if indexed else "-")
        address = (insn & 0o777777) + indexed
        if indirect:
            assert address == (0o500 if form & 1 else 5)
            assert int(r["pointer_logical_octal"], 8) == address
            physical = address + ((int(r["relocation_page_octal"], 8) << 10)
                                  if user and address >= 0o20 else 0)
            assert int(r["pointer_physical_octal"], 8) == physical
            address = int(r["pointer_word_octal"], 8)
        else:
            assert r["pointer_logical_octal"] == r["pointer_physical_octal"] == r["pointer_word_octal"] == "-"
        assert address == 0o1234
        assert int(r["saved_040_octal"], 8) == (op << 27) | (ac << 23) | address
        assert int(r["link_1200_octal"], 8) == (pc + 1) | (1 << 30 if user else 0)
        assert r["next_pc_octal"] == "001201"
        assert r["protection_page_octal"] == "000"
        assert int(r["physical_pc_octal"], 8) == pc + (
            int(r["relocation_page_octal"], 8) << 10 if user and not fast else 0)
        assert int(r["entry_ticks"]) + int(r["vector_ticks"]) == int(r["logical_ticks"])
        extra = deltas[form][modes.index(r["memory"])]
        if user and (not fast or form in (3, 5)):
            extra += 100
        assert int(r["entry_ticks"]) == (1830 if fast else 5750) + extra
        assert r["vector_ticks"] == "9300"
        # Reuse the single-outer-instruction replay with two more
        # explicit memory cells; no translation of the UUO opcode.
        r.update(case=str(i-len(traps) if io_trap else i), operation="IO-trap" if io_trap else "UUO", data_address_octal="000040",
                 operand_octal=trap_meta["initial_040_and_1200"],
                 data_after_octal=r["saved_040_octal"],
                 ac_before_octal=trap_meta["initial_ac1"],
                 ac_next_before_octal=trap_meta["initial_ac2"],
                 ac_after_octal=trap_meta["initial_ac1"],
                 ac_next_after_octal=trap_meta["initial_ac2"],
                 extra_words=[("000041", r["vector_instruction_octal"], r["vector_instruction_octal"]),
                              ("001200", trap_meta["initial_040_and_1200"], r["link_1200_octal"])])
        if user and int(r["relocation_page_octal"], 8):
            # The relocated user cell must not be overwritten by the
            # executive UUO store, even for the low 001-037 encodings.
            sentinel = trap_meta["initial_040_and_1200"]
            r["extra_words"].append(("%06o" % (0o40 +
                (int(r["relocation_page_octal"], 8) << 10)), sentinel, sentinel))
        if indexed:
            r["extra_words"].append(("000004", r["index_word_octal"], r["index_word_octal"]))
        if indirect:
            r["extra_words"].append((r["pointer_physical_octal"],
                r["pointer_word_octal"], r["pointer_word_octal"]))
            if r["pointer_physical_octal"] != r["pointer_logical_octal"]:
                r["extra_words"].append((r["pointer_logical_octal"],
                    "000000007654", "000000007654"))
    attached_text = run("reference", "--machine", "pdp6", "--dataset", "io-attached-traps")
    assert "# kind=checked-emulator-io-attached-trap-samples" in attached_text
    attached_traps = list(csv.DictReader((l for l in attached_text.splitlines() if not l.startswith("#")), delimiter="\t"))
    assert len(attached_traps) == len(io_traps) == 576
    for r, base in zip(attached_traps, io_traps):
        assert all(base[k] == v for k,v in r.items())
        r.update(base)
        r["extra_words"] = list(base["extra_words"])
        ea = 0o1234
        physical = ea + (int(r["relocation_page_octal"],8)<<10)
        r["extra_words"].extend([("%06o"%physical,"777776001234","777776001234"),
                                  ("%06o"%(physical+1),"000007654321","000007654321")])
        if physical != ea:
            r["extra_words"].append(("001234","000001234567","000001234567"))
        dev = "PTR" if (int(r["instruction_octal"],8)>>26)&0o177 == 0o21 else "PTP"
        r.update(device=dev, io_replay=True, io_attached_trap=True, status_octal="010")
    faults = run("reference", "--machine", "pdp6", "--dataset", "faults")
    assert "# kind=checked-emulator-apr-fault-samples" in faults
    faults = list(csv.DictReader((l for l in faults.splitlines() if not l.startswith("#")), delimiter="\t"))
    assert len(faults) == 56
    assert {(r["stage"], r["operation"], r["initial_mode"], r["relocation_page_octal"], r["memory"], r["opcode_octal"]) for r in faults} == {
        (stage, kind, initial, reloc, mode, op)
        for kind, initial, reloc in
        (("protection", "user", "000"), ("protection", "user", "001"),
         ("nxm", "executive", "000"), ("nxm", "user", "017"))
        for stage, ops in (("operand", ("200", "202")), ("fetch", ("200",)),
                           ("indirect", ("200",)), ("rmw", ("350",)))
        for mode in modes if stage != "fetch" or mode != "fast162"
        for op in ops}
    for i, r in enumerate(faults, 1):
        nxm = r["operation"] == "nxm"
        user = r["initial_mode"] == "user"
        early = r["stage"] in ("fetch", "indirect")
        assert int(r["instruction_octal"], 8) >> 27 == int(r["opcode_octal"], 8)
        assert int(r["fault_ticks"]) - int(r["request_ticks"]) == (100000 if nxm else 150)
        assert int(r["fault_ticks"]) < int(r["pi_ticks"]) < int(r["logical_ticks"])
        assert int(r["link_1200_octal"], 8) == (int(r["pc_octal"], 8) + (not early and (nxm or r["opcode_octal"] == "202"))) | (1 << 30 if user else 0)
        expected_ac = r["ac_before_octal"]
        if nxm and not early:
            if r["opcode_octal"] == "200":
                expected_ac = "000000000000"
            elif r["opcode_octal"] == "350":
                expected_ac = "000000000001"
        assert r["ac_after_octal"] == expected_ac
        r.update(case=str(i), fault_replay=True, ac_next_after_octal=r["ac_next_before_octal"],
                 data_address_octal="-", data_after_octal="-", extra_words=[
                     ("000040", "777777777777", "777777777777"),
                     ("000054", "264000001200", "264000001200"),
                     ("001200", "777777777777", r["link_1200_octal"]),
                     ("002000", "000007654321", "000007654321"),
                     ("004000", "000001234567", "000001234567")])
    pi = run("reference", "--machine", "pdp6", "--dataset", "pi")
    assert "# kind=checked-emulator-pi-samples" in pi
    pi = list(csv.DictReader((l for l in pi.splitlines() if not l.startswith("#")), delimiter="\t"))
    assert len(pi) == 165
    assert sum(r["operation"] == "CONO-PI" for r in pi) == 105
    assert sum(r["operation"] == "JEN" for r in pi) == 60
    for i, r in enumerate(pi, 1):
        enabled = r["pi_enabled"] == "1"
        held = int(r["initial_hold_octal"], 8)
        posted = int(r["posted_octal"], 8)
        winner = 0
        if r["operation"] == "CONO-PI":
            if enabled:
                for ch in range(1, 8):
                    bit = 0o200 >> ch
                    if held & bit:
                        break
                    if posted & bit:
                        winner = ch
                        held |= bit
                        break
            assert int(r["instruction_octal"], 8) == 0o700600004000 | posted
            assert int(r["next_pc_octal"], 8) == (0o1201 + 2*winner if winner else int(r["pc_octal"], 8) + 1)
            accept = (3381 if r["memory"] == "fast162" else 5751) if winner else 0
            total = accept + 5650 if winner else (3181 if r["memory"] == "fast162" else 5551)
        else:
            assert r["operation"] == "JEN" and not posted
            if enabled and held:
                held ^= 1 << (held.bit_length() - 1)
            assert r["instruction_octal"] == "254400001300"
            assert r["next_pc_octal"] == "001300"
            accept = 0
            total = 1780 if r["memory"] == "fast162" else 4150
        assert int(r["winner"]) == winner
        assert int(r["final_hold_octal"], 8) == held
        assert int(r["final_pending_octal"], 8) == posted & ~held
        assert int(r["accept_ticks"]) == accept and int(r["logical_ticks"]) == total
        words = []
        for ch in range(1, 8):
            vector = "%012o" % (0o264000001200 + 2*ch)
            link = "%012o" % (int(r["pc_octal"], 8) + 1) if ch == winner else "777777777777"
            words.extend([("%06o" % (0o40 + 2*ch), vector, vector),
                          ("%06o" % (0o1200 + 2*ch), "777777777777", link)])
        r.update(case=str(i), pi_replay=True, opcode_octal="700" if r["operation"] == "CONO-PI" else "254",
                 ac_before_octal="123456701234", ac_after_octal="123456701234",
                 ac_next_before_octal="765432107654", ac_next_after_octal="765432107654",
                 data_address_octal="-", data_after_octal="-", extra_words=words)
    sequences = run("reference", "--machine", "pdp6", "--dataset", "pi-sequences")
    assert "# kind=checked-emulator-pi-sequence-samples" in sequences
    sequences = list(csv.DictReader((l for l in sequences.splitlines() if not l.startswith("#")), delimiter="\t"))
    assert len(sequences) == 126
    assert {(r["operation"], r["memory"], int(r["high_channel"]), int(r["low_channel"])) for r in sequences} == {
        (op, mode, hi, lo) for op in ("nested", "deferred") for mode in modes
        for hi in range(1, 7) for lo in range(hi+1, 8)}
    for i, r in enumerate(sequences, 1):
        nested = r["operation"] == "nested"
        fast = r["memory"] == "fast162"
        hi, lo = int(r["high_channel"]), int(r["low_channel"])
        hm, lm = 0o200 >> hi, 0o200 >> lo
        h, l = 0o1400 + 8*hi, 0o1400 + 8*lo
        pc = int(r["pc_octal"], 8)
        assert pc == (0o10 if fast else 0o1000)
        assert int(r["next_pc_octal"], 8) == pc+3
        timing = (3381, 18532, 55114, 79996) if fast else (5751, 20902, 60404, 88206)
        if not nested:
            timing = (3381, 27382, 0, 48144) if fast else (5751, 29752, 0, 57053)
        assert tuple(int(r[k]) for k in ("first_accept_ticks", "second_accept_ticks", "repeat_accept_ticks", "logical_ticks")) == timing
        words = []
        def word_at(addr, word, result=None):
            words.append(("%06o" % addr, "%012o" % word, "%012o" % (word if result is None else result)))
        for ch in range(1, 8):
            target = h if ch == hi else l if ch == lo else 0o1200 + 2*ch
            word_at(0o40 + 2*ch, 0o264000000000 | target)
            word_at(0o1200 + 2*ch, 0o777777777777)
        word_at(h, 0o777777777777, (0o40000000000 | (pc+2)) if nested else pc+1)
        word_at(l, 0o777777777777, pc+1 if nested else 0o40000000000 | (pc+1))
        cono = 0o700600004000
        jen = 0o254420000000
        jfcl = 0o255000000000
        word_at(h+1, cono | (hm if nested else lm))
        word_at(h+2, jen | h)
        word_at(l+1, (cono | hm) if nested else jen | l)
        if nested:
            word_at(l+2, jen | l)
        word_at(pc+1, (cono | hm) if nested else jfcl)
        word_at(pc+2, jfcl)
        def checkpoint(addr, hold, pending, link_addr, link):
            return ("%06o" % addr, [("PIH", "%03o" % hold), ("PIR", "%03o" % pending),
                                    ("%06o" % link_addr, "%012o" % link)])
        if nested:
            checkpoints = [checkpoint(l+1, lm, 0, l, pc+1),
                           checkpoint(h+1, hm|lm, 0, h, 0o40000000000 | (l+2)),
                           checkpoint(h+2, hm|lm, 0, h, 0o40000000000 | (l+2)),
                           checkpoint(l+2, lm, 0, l, pc+1),
                           checkpoint(pc+1, 0, 0, l, pc+1),
                           checkpoint(h+1, hm, 0, h, 0o40000000000 | (pc+2))]
        else:
            checkpoints = [checkpoint(h+1, hm, 0, h, pc+1), checkpoint(h+2, hm, lm, h, pc+1),
                           checkpoint(l+1, lm, 0, l, 0o40000000000 | (pc+1))]
        r.update(case=str(i), pi_replay=True, opcode_octal="700", instruction_octal="%012o" % (cono | (lm if nested else hm)),
                 pi_enabled="1", initial_hold_octal="000", final_hold_octal="000", final_pending_octal="000",
                 ac_before_octal="123456701234", ac_after_octal="123456701234", ac_next_before_octal="765432107654",
                 ac_next_after_octal="765432107654", data_address_octal="-", data_after_octal="-", extra_words=words,
                 checkpoints=checkpoints)
    users = run("reference", "--machine", "pdp6", "--dataset", "pi-user")
    assert "# kind=checked-emulator-pi-user-samples" in users
    users = list(csv.DictReader((l for l in users.splitlines() if not l.startswith("#")), delimiter="\t"))
    assert len(users) == 42
    assert {(r["memory"], int(r["channel"]), r["relocation_page_octal"]) for r in users} == {
        (mode, ch, reloc) for mode in modes for ch in range(1, 8) for reloc in ("000", "001")}
    for i, r in enumerate(users, 1):
        ch = int(r["channel"])
        reloc = int(r["relocation_page_octal"], 8) << 10
        pc = int(r["pc_octal"], 8)
        fast = r["memory"] == "fast162"
        h = 0o1400 + 8*ch
        assert pc == (0o10 if fast else 0o1000)
        assert int(r["physical_pc_octal"], 8) == pc + (0 if fast else reloc)
        assert int(r["next_pc_octal"], 8) == pc+1
        assert int(r["accept_ticks"]) == 200
        assert int(r["logical_ticks"]) == {"fast162":20051, "core161c":22971, "all-core161c":24650}[r["memory"]]
        words = [("%06o" % (0o40+2*ch), "%012o" % (0o264000000000 | h), "%012o" % (0o264000000000 | h)),
                 ("%06o" % h, "777777777777", "%012o" % (0o10000000000 | pc)),
                 ("%06o" % (h+1), "%012o" % (0o254520000000 | h), "%012o" % (0o254520000000 | h))]
        if reloc:
            for addr in (0o40+2*ch+reloc, h+reloc):
                words.append(("%06o" % addr, "777777777777", "777777777777"))
            if not fast:
                words.append(("%06o" % pc, "201040001234", "201040001234"))
        r.update(case=str(i), pi_replay=True, pi_user_replay=True, opcode_octal="201", operation="PI-user",
                 initial_mode="user", protection_page_octal="000", instruction_octal="201040007654",
                 pi_enabled="1", initial_hold_octal="000", final_hold_octal="000", final_pending_octal="000",
                 ac_before_octal="123456701234", ac_after_octal="000000007654",
                 ac_next_before_octal="765432107654", ac_next_after_octal="765432107654",
                 data_address_octal="-", data_after_octal="-", extra_words=words,
                 checkpoints=[("%06o" % (h+1), [("PIH", "%03o" % (0o200 >> ch)), ("PIR", "000"),
                     ("FLAGS", "1000"), ("%06o" % h, "%012o" % (0o10000000000 | pc))])])
    devices = run("reference", "--machine", "pdp6", "--dataset", "pi-devices")
    assert "# kind=checked-emulator-pi-device-samples" in devices
    devices = list(csv.DictReader((l for l in devices.splitlines() if not l.startswith("#")), delimiter="\t"))
    assert len(devices) == 42
    assert {(r["device"], r["memory"], int(r["channel"])) for r in devices} == {
        (dev, mode, ch) for dev in ("PTP", "PTR") for mode in modes for ch in range(1, 8)}
    for i, r in enumerate(devices, 1):
        dev = r["device"]
        ch = int(r["channel"])
        pc = int(r["pc_octal"], 8)
        fast = r["memory"] == "fast162"
        h = 0o1400 + 8*ch
        assert pc == (0o10 if fast else 0o1000)
        assert int(r["next_pc_octal"], 8) == pc+2
        assert int(r["accept_ticks"]) == (3381 if fast else 5751)
        assert int(r["logical_ticks"]) == (34513 if fast else 39803)
        devcode = 0o20 if dev == "PTP" else 0o21
        def iot(fn, ea):
            return (0o700 << 27) | (devcode << 26) | (fn << 23) | ea
        words = []
        def word_at(addr, word, result=None):
            words.append(("%06o" % addr, "%012o" % word, "%012o" % (word if result is None else result)))
        for c in range(1, 8):
            target = h if c == ch else 0o1200+2*c
            word_at(0o40+2*c, 0o264000000000 | target)
            word_at(0o1200+2*c, 0o777777777777)
        word_at(h, 0o777777777777, pc+1)
        word_at(h+1, iot(7, 0o10))
        word_at(h+2, 0o254200000000)
        word_at(h+3, iot(4, 0))
        word_at(h+4, 0o254420000000 | h)
        word_at(pc+1, 0o255000000000)
        mask = 0o200 >> ch
        # SIMH PTP reports NO_TAPE_PP when no tape is attached; the
        # Type 166 AAP fixture does not model this extra status bit.
        idle_status = 0o100 if dev == "PTP" else 0
        status = dev.lower() + " status"
        checkpoints = [("%06o" % (h+1), [("PIH", "%03o" % mask), ("PIR", "000"),
                          (status, "%03o" % (idle_status | 0o10 | ch)),
                          ("%06o" % h, "%012o" % (pc+1))]),
                       ("%06o" % (h+4), [("PIH", "%03o" % mask), ("PIR", "000"),
                          (status, "%03o" % idle_status)])]
        r.update(case=str(i), pi_replay=True, pi_device_replay=True, opcode_octal="%03o" % (iot(4,0) >> 27),
                 operation=dev+"-PI", instruction_octal="%012o" % iot(4,0o10|ch),
                 pi_enabled="1", initial_hold_octal="000", final_hold_octal="000", final_pending_octal="000",
                 ac_before_octal="123456701234", ac_after_octal="123456701234", ac_next_before_octal="765432107654",
                 ac_next_after_octal="765432107654", data_address_octal="-", data_after_octal="-",
                 extra_words=words, checkpoints=checkpoints)
    transfers = run("reference", "--machine", "pdp6", "--dataset", "pi-transfers")
    assert "# kind=checked-emulator-pi-transfer-samples" in transfers
    transfers = list(csv.DictReader((l for l in transfers.splitlines() if not l.startswith("#")), delimiter="\t"))
    assert len(transfers) == 42
    assert {(r["device"], r["memory"], int(r["channel"])) for r in transfers} == {
        (dev, mode, ch) for dev in ("PTP", "PTR") for mode in modes for ch in range(1, 8)}
    for i, r in enumerate(transfers, 1):
        dev = r["device"]
        punch = dev == "PTP"
        ch = int(r["channel"])
        pc = int(r["pc_octal"], 8)
        fast = r["memory"] == "fast162"
        h = 0o1400 + 8*ch
        completion = pc + (2 if punch else 1)
        assert pc == (0o10 if fast else 0o1000)
        assert int(r["completion_pc_octal"], 8) == completion
        assert int(r["next_pc_octal"], 8) == completion+1
        accept = (9312 if fast else 15802) if punch else (3381 if fast else 5751)
        assert int(r["accept_ticks"]) == accept
        assert int(r["completion_ticks"]) == accept-200
        total = (40444 if punch else 44564) if fast else 49854
        assert int(r["logical_ticks"]) == total
        devcode = 0o20 if punch else 0o21
        def iot(fn, ea):
            return (0o700 << 27) | (devcode << 26) | (fn << 23) | ea
        words = []
        def word_at(addr, word, result=None):
            words.append(("%06o" % addr, "%012o" % word, "%012o" % (word if result is None else result)))
        for c in range(1, 8):
            target = h if c == ch else 0o1200+2*c
            word_at(0o40+2*c, 0o264000000000 | target)
            word_at(0o1200+2*c, 0o777777777777)
        word_at(h, 0o777777777777, completion)
        word_at(h+1, iot(7, 0o10))
        word_at(h+2, 0o254200000000)
        if punch:
            word_at(pc+1, iot(3, 0o1600))
            word_at(h+3, iot(4, 0))
            word_at(h+4, 0o254420000000 | h)
            word_at(0o1600, 0o253)
        else:
            word_at(h+3, iot(1, 0o1600))
            word_at(h+4, iot(4, 0))
            word_at(h+5, 0o254420000000 | h)
            word_at(0o1600, 0o777777777777, 0o253)
        word_at(completion, 0o255000000000)
        mask = 0o200 >> ch
        status = dev.lower() + " status"
        checkpoints = [("%06o" % (h+1), [("PIH", "%03o" % mask), ("PIR", "000"),
                          (status, "%03o" % (0o10 | ch)),
                          ("%06o" % h, "%012o" % completion)]),
                       ("%06o" % (h+(4 if punch else 5)), [("PIH", "%03o" % mask), ("PIR", "000"),
                          (status, "000"), ("001600", "000000000253")])]
        r.update(case=str(i), pi_replay=True, pi_device_replay=True, pi_transfer_replay=True,
                 opcode_octal="%03o" % (iot(4,0) >> 27), operation=dev+"-transfer-PI",
                 instruction_octal="%012o" % iot(4,ch if punch else 0o20|ch),
                 pi_enabled="1", initial_hold_octal="000", final_hold_octal="000", final_pending_octal="000",
                 ac_before_octal="123456701234", ac_after_octal="123456701234", ac_next_before_octal="765432107654", ac_next_after_octal="765432107654",
                 data_address_octal="-", data_after_octal="-", extra_words=words, checkpoints=checkpoints)
    blocks = run("reference", "--machine", "pdp6", "--dataset", "pi-block")
    assert "# kind=checked-emulator-pi-block-samples" in blocks
    blocks = list(csv.DictReader((l for l in blocks.splitlines() if not l.startswith("#")), delimiter="\t"))
    assert len(blocks) == 84
    assert {(r["operation"], r["memory"], int(r["channel"]), r["overflow"]) for r in blocks} == {
        (op, mode, ch, ov) for op in ("BLKI", "BLKO") for mode in modes for ch in range(1, 8) for ov in ("0", "1")}
    for i, r in enumerate(blocks, 1):
        punch = r["operation"] == "BLKO"
        overflow = r["overflow"] == "1"
        ch = int(r["channel"])
        pc = int(r["pc_octal"], 8)
        fast = r["memory"] == "fast162"
        h = 0o1400 + 8*ch
        assert pc == (0o10 if fast else 0o1000)
        assert int(r["next_pc_octal"], 8) == pc+2
        assert int(r["accept_ticks"]) == (3381 if fast else 5751)
        totals = ((19908, 38503), (24648, 43793)) if punch else ((18093, 40438), (26583, 45728))
        assert int(r["logical_ticks"]) == totals[not fast][overflow]
        dev = "PTP" if punch else "PTR"
        devcode = 0o20 if punch else 0o21
        def iot(fn, ea):
            return (0o700 << 27) | (devcode << 26) | (fn << 23) | ea
        words = []
        def word_at(addr, word, result=None):
            words.append(("%06o" % addr, "%012o" % word, "%012o" % (word if result is None else result)))
        for c in range(1, 8):
            word_at(0o40+2*c, iot(2 if punch else 0, 0o1600) if c == ch else 0o264000001200+2*c)
            word_at(0o1200+2*c, 0o777777777777)
        word_at(0o41+2*ch, 0o264000000000 | h)
        word_at(h, 0o777777777777, pc+1 if overflow else 0o777777777777)
        word_at(h+1, 0o254420000000 | h)
        word_at(pc+1, 0o255000000000 if punch else iot(4, 0))
        word_at(0o1600, ((0o777777 if overflow else 0o777776) << 18) | 0o1600,
                ((0 if overflow else 0o777777) << 18) | 0o1601)
        word_at(0o1601, 0o253 if punch else 0o777777777777, 0o253)
        mask = 0o200 >> ch
        status = dev.lower() + " status"
        # For overflow, stop at actual odd-vector handler. For both
        # paths final linkage/pointer/data and idle PI state are checked.
        checkpoints = [("%06o" % (h+1), [("PIH", "%03o" % mask), ("PIR", "000"),
                          (status, "%03o" % (0o20 | ch)),
                          ("%06o" % h, "%012o" % (pc+1)), ("001601", "000000000253")])] if overflow else []
        r.update(case=str(i), pi_replay=True, pi_device_replay=True, pi_transfer_replay=True, pi_block_replay=True,
                 device=dev, opcode_octal="%03o" % (iot(2 if punch else 0,0) >> 27),
                 instruction_octal="%012o" % iot(4,(0o10 if punch else 0o20)|ch),
                 pi_enabled="1", initial_hold_octal="000", final_hold_octal="000", final_pending_octal="000",
                 ac_before_octal="123456701234", ac_after_octal="123456701234", ac_next_before_octal="765432107654", ac_next_after_octal="765432107654",
                 data_address_octal="-", data_after_octal="-", extra_words=words, checkpoints=checkpoints)
    io_samples = run("reference", "--machine", "pdp6", "--dataset", "io")
    assert "# kind=checked-emulator-io-samples" in io_samples
    io_samples = list(csv.DictReader((l for l in io_samples.splitlines() if not l.startswith("#")), delimiter="\t"))
    io_modes = ("fast162", "core161c", "core-code-fast-data", "all-core161c")
    assert len(io_samples) == 288
    assert {(r["memory"], int(r["function"]), int(r["variant"]),r["addressing"]) for r in io_samples} == {
        (mode, fn, v, form) for mode in io_modes for fn in range(8) for form in forms
        for v in range(2 if fn in (0, 2, 6, 7) else 1)}
    names = ("BLKI", "DATAI", "BLKO", "DATAO", "CONO", "CONI", "CONSZ", "CONSO")
    timing = ((4736,5056,3601,4696,5016,3561,3181,3601,3880,3880,3880,3880),
              (11531,11876,6301,15446,15791,10051,5551,6301,6250,6250,6250,6250),
              (7106,7426,5971,7066,7386,5931,5551,5971,6250,6250,6250,6250),
              (11531,11876,6301,15446,15791,10051,5551,6301,6250,6250,6250,6250))
    extra_timing = (
        ((645, 645, 645, 645, 645, 645, 645, 645, 690, 710, 690, 710), (0, 0, 690, 0, 0, 0, 645, 690, 690, 710, 690, 710), (645, 645, 645, 645, 645, 645, 645, 645, 690, 710, 690, 710), (4700, 4700, 4810, 4700, 4700, 4700, 4765, 4810, 4810, 4830, 4810, 4830)),
        ((580, 580, 580, 580, 580, 580, 580, 580, 580, 580, 580, 580), (0, 0, 580, 0, 0, 0, 580, 580, 580, 580, 580, 580), (580, 580, 580, 580, 580, 580, 580, 580, 580, 580, 580, 580), (4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700)),
        ((2950, 2950, 2950, 2950, 2950, 2950, 2950, 2950, 2950, 2950, 2950, 2950), (4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700), (4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700), (4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700)),
        ((1225, 1225, 1225, 1225, 1225, 1225, 1225, 1225, 1225, 1225, 1225, 1225), (0, 0, 1225, 0, 0, 0, 1225, 1225, 1225, 1225, 1225, 1225), (1225, 1225, 1225, 1225, 1225, 1225, 1225, 1225, 1225, 1225, 1225, 1225), (9400, 9400, 9400, 9400, 9400, 9400, 9400, 9400, 9400, 9400, 9400, 9400)),
        ((3700, 3700, 3700, 3700, 3700, 3700, 3700, 3700, 3700, 3700, 3700, 3700), (4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700), (4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700), (9400, 9400, 9400, 9400, 9400, 9400, 9400, 9400, 9400, 9400, 9400, 9400)),
    )
    variants = [(fn,v) for fn in range(8) for v in range(2 if fn in (0,2,6,7) else 1)]
    user_text = run("reference", "--machine", "pdp6", "--dataset", "io-user")
    assert "# kind=checked-emulator-io-user-samples" in user_text
    io_users = list(csv.DictReader((l for l in user_text.splitlines() if not l.startswith("#")), delimiter="\t"))
    assert len(io_users) == 576
    assert {(r["memory"], int(r["function"]), int(r["variant"]),r["addressing"],r["relocation_page_octal"]) for r in io_users} == {
        (mode,fn,v,form,reloc) for mode in io_modes for fn,v in variants for form in forms for reloc in ("000","001")}
    for i, r in enumerate(io_samples + io_users, 1):
        allowed = i > len(io_samples)
        reloc = int(r.get("relocation_page_octal","0"),8)<<10
        fn,v = int(r["function"]),int(r["variant"])
        mode = r["memory"]
        pc,ea = int(r["pc_octal"],8),int(r["ea_octal"],8)
        assert pc == (0o10 if mode == "fast162" else 0o1000)
        assert ea == (0o43 if fn == 4 else (0o20 if v else 0o10) if fn >= 6 else 3 if mode in ("fast162","core-code-fast-data") else 0o1010)
        assert r["device"] == ("PTR" if fn < 2 else "PTP")
        code = 0o21 if fn < 2 else 0o20
        form = forms.index(r["addressing"])
        indexed = form in (1,4,5)
        pointer = (0o500 if form & 1 else 5) if form >= 2 else 0
        assert int(r["instruction_octal"],8) == ((0o700<<27)|(code<<26)|(fn<<23)|
            (6<<18 if indexed else 0)|(1<<22 if pointer else 0)|((pointer or ea)-indexed))
        skip = (not v if fn in (0,2,7) else v if fn == 6 else 0)
        assert int(r["next_pc_octal"],8) == pc+1+skip
        assert int(r["status_octal"],8) == (0o43 if fn == 4 else 0o20 if fn < 4 else 0o10)
        m,n = io_modes.index(mode),variants.index((fn,v))
        user_delta = 100 * (int(mode != "fast162" or form in (3,5)) +
            int(mode in ("core161c","all-core161c") and fn in (0,1,5))) if allowed else 0
        assert int(r["logical_ticks"]) == timing[m][n] + (extra_timing[form-1][m][n] if form else 0) + user_delta
        physical_ea = ea + (reloc if ea >= 0o20 else 0)
        physical_data = ea+1 + (reloc if ea+1 >= 0o20 else 0)
        if allowed:
            assert int(r["physical_pc_octal"],8) == pc + (reloc if pc >= 0o20 else 0)
            assert int(r["physical_ea_octal"],8) == physical_ea
            assert int(r["physical_data_octal"],8) == physical_data
        words = []
        if indexed:
            words.append(("000006","000000000001","000000000001"))
        if pointer:
            physical_pointer = pointer + (reloc if pointer >= 0o20 else 0)
            words.append(("%06o"%physical_pointer,"%012o"%ea,"%012o"%ea))
            if physical_pointer != pointer:
                words.append(("%06o"%pointer,"000000007654","000000007654"))
        if fn in (0,2):
            assert int(r["operand_before_octal"],8) == ((0o777777 if v else 0o777776)<<18)|ea
            assert int(r["operand_after_octal"],8) == ((0 if v else 0o777777)<<18)|(ea+1)
            assert int(r["block_data_octal"],8) == 0o253
            words.append(("%06o"%physical_data, "000000000253" if fn == 2 else "777777777777", "000000000253"))
        elif fn in (1,3,5):
            assert r["operand_before_octal"] == ("000000000253" if fn == 3 else "777777777777")
            assert r["operand_after_octal"] == ("000000000010" if fn == 5 else "000000000253")
        if fn in (0,1,2,3,5):
            words.append(("%06o"%physical_ea,r["operand_before_octal"],r["operand_after_octal"]))
            if physical_ea != ea:
                words.append((r["ea_octal"],"000007654321","000007654321"))
                if fn in (0,2):
                    words.append(("%06o"%(ea+1),"000001234567","000001234567"))
        r.update(case=str(i-len(io_samples) if allowed else i), io_replay=True, io_output=fn in (2,3), operation=names[fn], opcode_octal="%03o"%(int(r["instruction_octal"],8)>>27),
                 ac_before_octal="123456701234", ac_after_octal="123456701234", ac_next_before_octal="765432107654", ac_next_after_octal="765432107654",
                 data_address_octal="-", data_after_octal="-", extra_words=words)
        if allowed:
            r.update(initial_mode="user",protection_page_octal="000",io_user_allowed=True)
    contention_text = run("reference", "--machine", "pdp6", "--dataset", "pi-contention")
    assert "# kind=checked-emulator-pi-contention-samples" in contention_text
    contention = list(csv.DictReader((l for l in contention_text.splitlines() if not l.startswith("#")), delimiter="\t"))
    assert len(contention) == 147
    assert {(r["memory"], int(r["ptp_channel"]), int(r["ptr_channel"])) for r in contention} == {
        (mode,p,r) for mode in modes for p in range(1,8) for r in range(1,8)}
    for i,r in enumerate(contention,1):
        p,q = int(r["ptp_channel"]),int(r["ptr_channel"])
        hi,lo = sorted((p,q))
        pc = int(r["pc_octal"],8)
        fast = r["memory"] == "fast162"
        assert pc == (0o10 if fast else 0o1000)
        assert int(r["next_pc_octal"],8) == pc+4
        assert int(r["first_accept_ticks"]) == (12381 if fast else 16853)
        assert int(r["second_accept_ticks"]) == (0 if p==q else 36382 if fast else 40854)
        assert int(r["logical_ticks"]) == ((42814 if p==q else 61614) if fast else (50206 if p==q else 69006))
        words = []
        def word_at(addr, word, result=None):
            words.append(("%06o" % addr,"%012o" % word,"%012o" % (word if result is None else result)))
        word_at(pc+1, 0o710600000010 | q)
        word_at(pc+2, 0o700600000200)
        word_at(pc+3, 0o255000000000)
        for ch in range(1,8):
            h = 0o1400+8*ch
            word_at(0o40+2*ch,0o264000000000 | h)
            word_at(h,0o777777777777,pc+3 if ch==hi else (0o40000000000 | (pc+3)) if ch==lo else 0o777777777777)
            n = h+1
            if ch==p:
                word_at(n,0o710200000000)
                n+=1
            if ch==q:
                word_at(n,0o710600000000)
                n+=1
            word_at(n,0o254420000000 | h)
        # Inspect actual first handler, then second (if distinct).
        checkpoints = [("%06o"%(0o1401+8*hi),[("PIH","%03o"%(0o200>>hi)),("PIR","%03o"%(0 if p==q else 0o200>>lo)),
                            ("ptp status","%03o"%(0o110|p)),("ptr status","%03o"%(0o10|q))])]
        if p!=q:
            checkpoints.append(("%06o"%(0o1401+8*lo),[("PIH","%03o"%(0o200>>lo)),("PIR","000"),
                ("ptp status","%03o"%(0o100 if p==hi else 0o110|p)),("ptr status","%03o"%(0 if q==hi else 0o10|q))]))
        r.update(case=str(i),pi_replay=True,pi_device_replay=True,contention_replay=True,operation="PI-contention",opcode_octal="710",
                 instruction_octal="%012o"%(0o710200000010|p), pi_enabled="0",initial_hold_octal="000",final_hold_octal="000",final_pending_octal="000",
                 ac_before_octal="123456701234",ac_after_octal="123456701234",ac_next_before_octal="765432107654",ac_next_after_octal="765432107654",
                 data_address_octal="-",data_after_octal="-",extra_words=words,checkpoints=checkpoints)
    ka = table("ka10")
    assert len(ka) == len({(r["kind"], r["operation"]) for r in ka})
    ka = {(r["kind"], r["operation"]): r for r in ka}
    assert ka["execute", "MUL"]["time_us"] == "6.02+0.13*n"
    assert ka["published_exec", "MOVEI"]["time_us"] == "1.36"
    assert ka["published_user", "MOVEI"]["time_us"] == "1.47"
    assert ka["published_average_exec", "MUL"]["time_us"] == "10.60"
    ki = table("ki10")
    assert len(ki) == len({(r["kind"], r["operation"]) for r in ki})
    ki = {r["operation"]: r for r in ki}
    assert ki["MOVEI MOVSI"]["time_us"] == "0.45"
    assert ki["DIV"]["time_us"] == "8.10-8.51"
    assert ki["TRN"]["time_us"] == "0.34"
    assert ki["TSON"]["time_us"] == "1.54"
    assert ki["page refill cycle"]["kind"] == "correction"
    kl = {r["operation"]: r for r in table("kl10")}
    assert kl["move from memory"]["time_us"] == "0.48"
    ks = table("ks10")
    assert [int(r["case"]) for r in ks] == list(range(1, 124))
    assert ks[0]["dec_us"] == "0.151"
    assert ks[4]["operation"] == "MOVEI" and ks[4]["dec_us"] == "1.220"
    assert [(r["case"], r["dec_us"], r["printed_column_us"])
            for r in ks if r["status"] == "conflict"] == [
                ("55", "63.350", "65.350")]
    assert all(r["status"] in ("ok", "conflict") for r in ks)
    bad = subprocess.run([tool, "reference", "--machine", "unknown"],
                         capture_output=True)
    assert bad.returncode == 2 and not bad.stdout
    if args.simh:
        replay_simh(samples, args.simh)
        replay_simh(traps, args.simh)
        replay_simh(faults, args.simh)
        replay_simh(pi, args.simh)
        replay_simh(sequences, args.simh)
        replay_simh(users, args.simh)
        replay_simh(devices, args.simh)
        replay_simh(transfers, args.simh)
        replay_simh(blocks, args.simh)
        replay_simh(io_samples, args.simh)
        replay_simh(io_traps, args.simh)
        replay_simh(io_users, args.simh)
        replay_simh(attached_traps, args.simh)
        replay_simh(contention, args.simh)
        replay_apr_permission(args.simh)
        replay_historical_permission(args.simh)
        replay_binary_tape(args.simh)
        replay_binary_resume(args.simh)
        replay_binary_stream(args.simh)
        replay_binary_abort(args.simh)
        replay_fault_no_pi(args.simh)
        replay_device_latch(args.simh)
        replay_memory_stop_pi(args.simh)
        replay_memory_stop_pi(args.simh, stop=False)
        replay_handler_faults(args.simh)
        replay_handler_uuo(args.simh)
    if args.pdp6_rtl:
        replay_apr_permission_rtl(args.pdp6_rtl)
    print("p10perf-reference: PASS")


if __name__ == "__main__":
    main()
