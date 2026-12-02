#!/usr/bin/env python3
"""Stack high-water profiling on the actual AAP batch backend."""
import os
from pathlib import Path
from importlib.machinery import SourceFileLoader
import importlib.util

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_loader(name, SourceFileLoader(name, str(path)))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main():
    reg = load('reg', HERE / 'test-p10run-backends-v1.py')
    prefix = Path(os.environ['PDP10_PREFIX'])
    perf = load('perf', prefix / 'bin/p10perf')
    env = dict(reg.ENV, P10PERF_AAP_V3='1', P10_AAP_INTERLEAVE_V1='0')
    source = reg.fixture('p10perf-known-stack-v1', '''
.text
.globl __start
.globl got
__start:
    movei 17,stack-1
    hrli 17,-020
    pushj 17,subr
    movem 1,got
    jrst 4,0
subr:
    push 17,1
    push 17,2
    pop 17,2
    pop 17,1
    movei 1,7
    popj 17,
.bss
stack: .block 020
got: .block 1
''')
    def run(name, src, e):
        out = reg.run(name, 'pdp6', 'aap', src, ('got=7',), stop='HALT', env=e)
        return out, perf.read_report(out/'guest.report.txt')
    out, p = run('stack-known', source, env)
    assert p['schema'] == 'p10perf-aap-v3'
    assert (p['stack_capacity_words'], p['peak_stack_words']) == (16, 3)
    _, again = run('stack-repeat', source, env)
    assert p == again
    legacy = dict(env, P10PERF_AAP_V3='0', P10PERF_AAP_V2='1')
    old, q = run('stack-v2', source, legacy)
    assert q['schema'] == 'p10perf-aap-v2' and 'peak_stack_words' not in q
    for key in ('model', 'ticks', 'intervals', 'opcodes', 'memory_requests'):
        assert p[key] == q[key]
    assert (out/'guest.dxr').read_bytes() == (old/'guest.dxr').read_bytes()
    other = reg.fixture('p10perf-no-stack-v1', '''
.text
.globl __start
.globl got
__start:
    movei 1,7
    movem 1,got
    jrst 4,0
.bss
got: .block 1
''')
    _, unknown = run('stack-unknown', other, env)
    assert unknown['stack_status'] == 'unavailable'
    invalid = reg.fixture('p10perf-invalid-stack-v1',
                          source.read_text().replace(
                              '    movem 1,got', '    hrli 17,0\n    movem 1,got'))
    _, bad = run('stack-invalid', invalid, env)
    assert bad['stack_status'] == 'unavailable'
    original = (out/'guest.report.txt').read_text()
    for i, corrupt in enumerate(('', 'P10PERF_STACK_V3 16 17',
                                'P10PERF_STACK_V3 0 0',
                                'P10PERF_STACK_V3 16 3\nP10PERF_STACK_V3 16 3')):
        path = reg.WORK / ('bad-stack-v1-%d.txt' % i)
        path.write_text(original.replace('P10PERF_STACK_V3 16 3', corrupt))
        try:
            perf.read_report(path)
        except ValueError:
            pass
        else:
            raise AssertionError('invalid stack profile accepted')
    print('AAP stack high-water: PASS')
    print('Evidence:', reg.WORK)


if __name__ == '__main__':
    main()
