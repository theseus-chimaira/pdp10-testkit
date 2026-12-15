#!/usr/bin/env python3
"""Trace-on/off correctness and repeated AAP logical-tick reproducibility.

Twenty independently checked guest programs; three runs per case.
Tests the direct observer, not production console tracing or interrupt timing.
"""
import importlib.util
from pathlib import Path
import re
import tempfile

ROOT = Path(__file__).resolve().parents[2]
import sys
sys.path.insert(0, str(ROOT / "tools"))
from aap_batch_testlib import completed_guest, build_probe, temp_root, load_cost


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(emulator, work, words, result_address, trace_enabled):
    stdout, trace, states = completed_guest(emulator, work, words,
                                            [result_address], trace_enabled,
                                            timeout=8)
    assert states[-1] == 'HALTED'
    values = re.findall(r'%06o: ([0-7]{12})$' % result_address,
                        stdout, re.MULTILINE)
    assert len(values) == 1, (result_address, stdout)
    return values[0], trace


def main():
    guest_module = load('aap_basic_addressing', ROOT / 'misc/compat/test-aap-batch-basic-addressing.py')
    parser = load_cost()
    with tempfile.TemporaryDirectory(prefix='aap-instrumentation.', dir=temp_root()) as temp:
        work = Path(temp)
        emulator = build_probe(work)
        count = 0
        for family in ('direct', 'indexed', 'indirect', 'nested', 'arithmetic'):
            for number in (1, 3, 7, 10):
                words, opcodes, expected = guest_module.guest(family, number)
                off_result, off_trace = run(emulator, work, words, 0o1020, False)
                assert not off_trace.startswith('AAP_TIMING_V1'), (family, number, off_trace)
                assert off_result == '%012o' % expected, (family, number, 'untraced')
                costs = []
                for attempt in (1, 2):
                    result, trace = run(emulator, work, words, 0o1020, True)
                    assert result == off_result, (family, number, attempt)
                    trace_file = work / 'instrumentation.trace'
                    trace_file.write_text(trace)
                    intervals = parser.intervals(trace_file)
                    assert len(intervals) == len(opcodes) - 1
                    assert [x['opcode_octal'] for x in intervals] == opcodes[:-1]
                    costs.append([x['ticks'] for x in intervals])
                assert costs[0] == costs[1], (family, number, costs)
                count += 1
                print('AAP trace repeatability %02d/20 %s-%02d: PASS' %
                      (count, family, number), flush=True)
        assert count == 20
        print('AAP direct instrumentation: PASS (20 cases, 60 executions)')


if __name__ == '__main__':
    main()
