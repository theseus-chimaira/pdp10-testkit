"""Shared direct APR execution and original batch timing/semantic oracles.

Guest images and expected results are independently calculated by fixtures.
The real APR executes the image through the existing native batch loader;
only actual IT0/ET0A pulses are recorded by the test-local observer. The
existing milestone parser remains the interval/nesting/continuation oracle.
"""
import importlib.util
import os
from pathlib import Path
import re
import shlex
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MASK = (1 << 36) - 1
OPERANDS = (0, 1, 2, 0o777777, 0o400000000000,
            MASK, 0o377777777777, 0o400000000001,
            0o123456701234, 0o765432107654)
EVENT = re.compile(r'^AAP_TIMING_V1 (IT0|ET0A) tick=(\d+) pc=([0-7]{6}) inst=([0-7]{3})$')
STOP = re.compile(r'P10RUN_STOP_V1 HALT [0-7]{6} ([1-9][0-9]*)')
WORD = re.compile(r'P10RUN_WORD_V1 (\d+) ([0-7]{6}) ([0-7]{12})')


def instruction(op, ac, indirect=0, index=0, address=0):
    return (op << 27) | (ac << 23) | (indirect << 22) | (index << 18) | address


def temp_root():
    root = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    root.mkdir(parents=True, exist_ok=True)
    return root


def load_cost():
    spec = importlib.util.spec_from_file_location('cost', ROOT / 'tools/aap-tick-cost-v1.py')
    cost = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cost)
    return cost


def build_probe(work):
    """Compile the actual current APR with the established C99 test flags."""
    aap = Path(os.environ.get('PDP6_AAP_ROOT', str(ROOT.parent / 'pdp6'))).resolve()
    tools = Path(os.environ.get('PDP10_TOOLS_REPO', str(ROOT.parent / 'daimos-tools'))).resolve()
    emulator = work / 'probe'
    subprocess.run(shlex.split(os.environ.get('CC', 'cc')) + [
        '-std=c99', '-D_DEFAULT_SOURCE', '-O2', '-ffunction-sections',
        '-fdata-sections', '-I' + str(aap / 'emu'), '-I' + str(tools),
        str(ROOT / 'misc/compat/aap-batch-probe.c'), str(aap / 'emu/mem.c'),
        str(aap / 'emu/threading.c'), str(aap / 'tools/pdp6common.c'),
        '-Wl,--gc-sections', '-lpthread', '-lm', '-o', str(emulator)], check=True)
    return emulator


def completed_guest(emulator, work, words, readbacks, trace_enabled=True, timeout=8):
    """Execute a fixed-origin fixture; normalize only the actual loader reply.

    Return the original checker interface (address/value lines, trace,
    HALTED state). HALTED is derived solely from the validated HALT record.
    No instruction results, timestamps, or stop states are synthesized.
    """
    base = 0o1000
    assert base in words and all(base <= a <= 0o777777 and 0 <= v <= MASK
                                 for a, v in words.items())
    size = max(words) - base + 1
    assert size <= 0o777777
    # Fixed-origin DXR, no BSS or relocation; holes are initially zero.
    image = work / 'guest.dxr'
    data = [0o447062 << 18, size << 18, (size << 18) | 1024]
    data.extend(words.get(a, 0) for a in range(base, base + size))
    data.extend([0] * ((size + 35) // 36))
    image.write_bytes(struct.pack('<%dQ' % len(data), *data))
    request = work / 'request'
    request.write_text('P10RUN_BATCH_V1\n%s\n1000\n1000\n10000\n%s\n' %
                       (image, '\n'.join('%o' % a for a in readbacks)), encoding='ascii')
    cmd = [str(emulator), str(request)]
    if not trace_enabled:
        cmd.append('--no-trace')
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=True)
    lines = result.stdout.splitlines()
    assert len(lines) == len(readbacks) + 1 and STOP.fullmatch(lines[0]), result.stdout
    out = []
    for i, (address, line) in enumerate(zip(readbacks, lines[1:])):
        match = WORD.fullmatch(line)
        assert match and int(match[1]) == i and int(match[2], 8) == address, line
        out.append('%s: %s' % (match[2], match[3]))
    return '\n'.join(out) + '\n', result.stderr, ['HALTED']


def check_case(guest, emulator, work, family, number, cost, mode):
    """One common trace oracle, with the original fixture-specific readbacks."""
    case = guest(family, number)
    if mode == 'sequential':
        words, opcodes, expected = case
        pcs = list(range(0o1000, 0o1000 + len(opcodes)))
        nested, address, extra = [], 0o1020, ()
    elif mode == 'branch':
        words, pcs, opcodes, expected, nested = case
        address, extra = 0o1020, ()
    else:
        words, pcs, opcodes, expected, nested, address, *extra = case
    wanted = {address: expected}
    if mode in ('byte-increment', 'pointer'):
        wanted[0o1010] = extra[0]
    elif mode == 'doubleword':
        wanted[0o1021] = extra[0]
    elif mode == 'blt':
        wanted = {0o1300 + i: words[0o1200 + i] for i in range(int(family[3:]))}
        assert wanted[address] == expected
    elif mode == 'blt-overlap':
        wanted = extra[0]
        assert wanted[address] == expected
    elif mode == 'bit-test':
        # The original generator returns the same expected result twice.
        assert extra[0] == expected
    else:
        assert not extra, (family, number, extra)
    out, trace, states = completed_guest(emulator, work, words, list(wanted), timeout=8)
    assert states[-1] == 'HALTED', (family, number, states)
    for addr, value in wanted.items():
        actual = re.findall(r'%06o: ([0-7]{12})$' % addr, out, re.MULTILINE)
        assert actual == ['%012o' % value], (family, number, addr, actual, value)
    matches = [EVENT.fullmatch(line) for line in trace.splitlines()]
    assert matches and all(matches), (family, number, 'trace', trace[-800:])
    if mode == 'sequential':
        assert [m[1] for m in matches] == ['IT0', 'ET0A'] * len(opcodes), (family, number)
        assert [m[4] for m in matches[1::2]] == opcodes, (family, number)
        assert [m[3] for m in matches[1::2]] == ['%06o' % pc for pc in pcs], (family, number)
    starts = [m for m in matches if m[1] == 'IT0']
    assert len(starts) == len(pcs), (family, number, 'start count', len(starts), len(pcs))
    assert [m[3] for m in starts] == ['%06o' % pc for pc in pcs], (family, number)
    ticks = [int(m[2]) for m in matches]
    assert all(a < b for a, b in zip(ticks, ticks[1:])), (family, number)
    path = work / 'guest.trace'
    path.write_text(trace, encoding='ascii')
    try:
        intervals = cost.intervals(path)
    except ValueError:
        print('TRACE FAILURE', family, number, trace[-2600:], flush=True)
        raise
    assert len(intervals) == len(opcodes) - 1, (family, number)
    assert [i['opcode_octal'] for i in intervals] == opcodes[:-1], (family, number)
    assert [i['pc'] for i in intervals] == ['%06o' % pc for pc in pcs[:-1]], (family, number)
    assert all(i['ticks'] > 0 for i in intervals), (family, number)
    assert intervals[0]['nested_opcodes_octal'] == nested, (family, number)
    if mode in ('blt', 'blt-overlap'):
        assert intervals[1]['blt_continuation_milestones'] == int(family[3:]) - 1, (family, number, intervals)
    if mode in ('byte', 'byte-increment'):
        byte_entry = intervals[0] if family.startswith('ldc') else intervals[1]
        assert byte_entry['byte_continuation_milestones'] >= 1, (family, number, intervals)
    return sum(i['ticks'] for i in intervals)


def run_cases(emulator, work, name, families, guest, mode, expected_count):
    cost = load_cost()
    count = 0
    for family in families:
        for number in range(1, 11):
            total = check_case(guest, emulator, work, family, number, cost, mode)
            count += 1
            print('%02d/%d %-10s %02d: PASS (%d complete ticks)' %
                  (count, expected_count, family, number, total), flush=True)
    assert count == expected_count
    print('AAP %s: PASS (%d/%d)' % (name, count, expected_count))


def run_suite(name, families, guest, mode, expected_count):
    output = os.environ.get('P10TK_SOURCES_ONLY_DIR')
    if output:
        export_sources(Path(output), name, families, guest, expected_count)
        return
    with tempfile.TemporaryDirectory(prefix='aap-' + name + '.', dir=temp_root()) as directory:
        work = Path(directory)
        emulator = build_probe(work)
        run_cases(emulator, work, name, families, guest, mode, expected_count)


def export_sources(output, name, families, guest, expected_count):
    """Export the actual fixed-origin guest words without building an APR."""
    output.mkdir(parents=True, exist_ok=True)
    count = 0
    for family in families:
        for number in range(1, 11):
            words = guest(family, number)[0]
            assert 0o1000 in words
            lines = ['; AAP %s %s case %d; entry 01000' % (name, family, number),
                     '.text', '.globl start']
            previous = None
            for address, word in sorted(words.items()):
                assert 0o1000 <= address <= 0o777777 and 0 <= word <= MASK
                if previous is None or address != previous + 1:
                    lines.append('.org 0%o' % address)
                if address == 0o1000:
                    lines.append('start:')
                lines.append('        .word 0%012o' % word)
                previous = address
            (output / ('%s-%02d.s' % (family, number))).write_text(
                '\n'.join(lines) + '\n', encoding='ascii')
            count += 1
    assert count == expected_count, (count, expected_count)
    print('GENERATED AAP %s: %d assembler sources' % (name, count))
