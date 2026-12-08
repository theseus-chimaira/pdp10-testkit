#!/usr/bin/env python3
"""Check actual BLT setup lengths and exact output across a length-only fix."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[1]
T = runpy.run_path(str(ROOT / 'tools/test-gcc-pdp6-loadhi-context-r2-v263.py'))
LIB = T['LIB']
OLD = '373ce37d744683358c829ed65e847c7709f3f48d3f9839d9705e3b9706fa3f4e'
NEW = '724df9db3d80af4e682770d10aea2f1443cdd8773476810986869a3b1e1e632c'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def rows():
    source = [('reg', 4, 0), ('const', 0, 0o5000), ('indexed', 5, -2)]
    dest = [('reg', 7, 0), ('const', 0, 0o4000), ('indexed', 15, 3)]
    return [{'code': 117, 'a': a, 'src': s, 'dst': d,
             'alt': (2 if s[0] != 'reg' else 0) + (1 if d[0] != 'reg' else 0)}
            for a in (0, 1, 14) for s in source for d in dest]


def script(arch, bits, cases):
    s = T['script'](arch, bits, cases)
    a = s.index("    cmd('set $a=gen_rtx_REG")
    b = s.index("    cmd('set $i=make_insn_raw", a)
    s = s[:a] + """    cmd('set $a=gen_rtx_REG(SImode,%d)'%c['a'])
    for name in ('src','dst'):
        kind,reg,off=c[name]
        if kind=='const':cmd('set $%s=gen_rtx_CONST_INT(VOIDmode,%d)'%(name,off))
        else:
            cmd('set $%s=gen_rtx_REG(SImode,%d)'%(name,reg))
            if kind=='indexed':cmd('set $%s=plus_constant_wide($%s,%d)'%(name,name,off))
    cmd('set $pattern=gen_pdp10_blt_setup($a,$src,$dst)')
""" + s[b:]
    s = s.replace("    cmd('set $out=(FILE*)fopen", "    length=int(v('(int)insn_default_length($i)'))\n    cmd('set $out=(FILE*)fopen")
    s = s.replace("print('CASE',i,got,int(v('which_alternative')))", "print('CASE',i,got,int(v('which_alternative')),length)")
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ('old-prefix', 'new-prefix', 'coverage-dir', 'length-report', 'length-work', 'work', 'output'):
        ap.add_argument('--' + name, type=Path, required=True)
    a = ap.parse_args()
    a.work.mkdir()
    cases = rows()
    report = json.loads(a.length_report.read_text())
    require(report['cc1_sha256'] == OLD and report['calls'] == 12576 and report['final_mismatches'] == 371, 'v281 baseline')
    require(sha(a.old_prefix / LIB) == OLD and sha(a.new_prefix / LIB) == NEW, 'compiler identities')
    # Use the same frozen assembler, runtime and model tools throughout.
    for p in a.old_prefix.rglob('*'):
        if p.is_file() and p.relative_to(a.old_prefix) != Path(LIB):
            require(sha(p) == sha(a.new_prefix / p.relative_to(a.old_prefix)), 'tool/runtime drift ' + str(p))
    env = dict(os.environ, PDP10_PREFIX=str(a.new_prefix), TMPDIR=os.environ.get('TMPDIR') or str(Path.home() / 'tmp'))
    for key in ('GCC_EXEC_PREFIX', 'COMPILER_PATH', 'LIBRARY_PATH', 'SIMH_PDP6'):
        env.pop(key, None)
    jobs = [(arch, bits) for arch in ('base', 'pdp6') for bits in (71,72)]

    def strict(job):
        arch, bits = job
        name = '%s-%d' % job
        result = {'profile': name, 'status': 'FAIL'}
        try:
            outputs = []
            for tag, prefix, expected in (('old', a.old_prefix, 1), ('new', a.new_prefix, 2)):
                d = a.work / 'strict' / name / tag
                d.mkdir(parents=True)
                (d / 'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n')
                (d / 'probe.gdb').write_text(script(arch, bits, cases))
                with (d / 'gdb.log').open('wb') as log:
                    subprocess.run(['gdb', '-nx', '-batch', '-x', 'probe.gdb', prefix / LIB], cwd=d, env=env, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=180)
                text = (d / 'gdb.log').read_text()
                require('exited normally' in text and 'DONE %d\n' % len(cases) in text, 'printer completion')
                got = [list(map(int, l.split()[1:])) for l in text.splitlines() if l.startswith('CASE ')]
                require(got == [[i, 117, c['alt'], expected] for i,c in enumerate(cases)], 'strict recognition/alternative/length ' + str(got))
                seq = [(d / ('seq-%03d.s' % i)).read_bytes() for i in range(len(cases))]
                require(all(len(s.splitlines()) == 2 for s in seq), 'two inline words')
                outputs.append((seq, sha(d / 'seed.s')))
            require(outputs[0] == outputs[1], 'printer change')
            result.update(status='PASS', cases=len(cases), sequence_hashes=[hashlib.sha256(s).hexdigest() for s in outputs[0][0]])
        except Exception as exc:
            result['error'] = str(exc)
        print('STRICT', name, result['status'], result.get('error', ''), flush=True)
        return result

    with ThreadPoolExecutor(max_workers=4) as pool:
        strict_results = list(pool.map(strict, jobs))
    natural = []
    for r in report['profiles']:
        require(r['status'] == 'PASS', 'baseline trace incomplete')
        name = r['id'].split(':', 1)[1]
        d = a.length_work / name
        require(sha(d / 'boundaries.json') == r['boundary_sha256'] and sha(d / 'oracle.s') == r['asm_sha256'], 'baseline trace evidence')
        prior = json.loads((d / 'boundaries.json').read_text())
        natural.append((name, d, [z for z in prior if z['code'] == 117]))

    def natural_test(job):
        name, prior, expected = job
        d = a.work / 'natural' / name
        d.mkdir(parents=True)
        r = {'profile': name, 'status': 'FAIL'}
        try:
            (d / 'oracle.c').write_bytes((prior / 'oracle.c').read_bytes())
            cmd = next(l for l in (prior / 'trace.gdb').read_text().splitlines() if l.startswith('run '))
            script = r'''set pagination off
set confirm off
break final.c:2604 if insn_code_number == 117
commands
silent
printf "START %d %ld %d %d\n", insn->fld[0].rtint, (long)ftell(asm_out_file), (int)insn_default_length(insn), (int)get_attr_length(insn)
continue
end
break final.c:2683 if insn_code_number == 117
commands
silent
printf "END %d %ld\n", insn->fld[0].rtint, (long)ftell(asm_out_file)
continue
end
''' + cmd + '\n'
            (d / 'trace.gdb').write_text(script)
            with (d / 'trace.log').open('wb') as log:
                subprocess.run(['gdb', '-nx', '-batch', '-x', 'trace.gdb', a.new_prefix / LIB], cwd=d, env=env, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=180)
            log = (d / 'trace.log').read_text()
            require('exited normally' in log, 'natural trace completion')
            asm = (d / 'oracle.s').read_bytes()
            # The generated anonymous pattern line numbers may differ in
            # annotations; actual instructions and encoded objects may not.
            for tag, source in (('old', prior / 'oracle.s'), ('new', d / 'oracle.s')):
                subprocess.run([a.new_prefix / 'bin/das', '-c', '-o', d / (tag + '.dobj'), source], env=env, check=True, timeout=60)
            require(sha(d / 'old.dobj') == sha(d / 'new.dobj'), 'natural encoded delta')
            actual = []
            start = None
            for line in log.splitlines():
                if line.startswith('START '):
                    start = list(map(int, line.split()[1:]))
                elif line.startswith('END ') and start:
                    uid, pos = map(int, line.split()[1:])
                    require(uid == start[0], 'trace pairing')
                    seq = asm[start[1]:pos].decode()
                    inst = [l.split(';',1)[0].strip() for l in seq.splitlines() if re.match(r'^\s*[A-Za-z][A-Za-z0-9]*\s',l)]
                    require(start[2:] == [2,2] and len(inst) == 2, 'BLT length')
                    actual.append((uid, inst))
                    start = None
            require(actual == [(z['uid'], z['instructions']) for z in expected], 'natural BLT sequence delta')
            r.update(status='PASS', calls=len(actual), object_sha256=sha(d/'new.dobj'), log_sha256=sha(d/'trace.log'))
        except Exception as exc:
            r['error'] = str(exc)
        print('NATURAL', name, r['status'], r.get('calls', r.get('error')), flush=True)
        return r

    with ThreadPoolExecutor(max_workers=4) as pool:
        natural_results = list(pool.map(natural_test, natural))
    result = {'schema': 'gcc-pdp6-blt-length-v282', 'old_cc1_sha256': OLD, 'cc1_sha256': NEW, 'script_sha256': sha(__file__), 'length_report_sha256': sha(a.length_report), 'strict': strict_results, 'natural': natural_results, 'source_complete': False, 'deployment_ready': False}
    result['strict_cases'] = sum(r.get('cases',0) for r in strict_results)
    result['natural_calls'] = sum(r.get('calls',0) for r in natural_results)
    with a.output.open('x') as out:
        json.dump(result, out, sort_keys=True, indent=2)
        out.write('\n')
    require(all(r['status'] == 'PASS' for r in strict_results + natural_results), 'test failures retained')
    require(result['strict_cases'] == 108 and result['natural_calls'] == 97, 'test extent')
    print('PASS 108 strict cases on each compiler; 97 natural BLT setup calls; 24 exact encoded outputs', flush=True)


if __name__ == '__main__':
    main()
