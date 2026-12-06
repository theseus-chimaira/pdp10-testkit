#!/usr/bin/env python3
"""Join emitted control forms to bounded Type 166 timing formulas.

The v1 word/EA model handles compare, skip and mask instructions.
Jump and flag-test timing follows the ET0..ET10 and ST paths; the
independent C probe checks the actual next PC, registers and JFCL flags.
"""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
PARENT = M / 'PDP6-GCC-ADDRESS-PRICE-FINAL-20261206-V209.json'
OLD = M / 'PDP6-GCC-EMITTED-PRICE-FINAL-20261206-V208.json'
LEDGER = M / 'PDP6-GCC-EMITTED-PRICE-20261206-V208.json.gz'
SOURCE = ROOT / 'misc/compat/test-aap-price-control-v210.c'
V = runpy.run_path(str(ROOT / 'tools/audit-gcc-pdp6-address-price-v209.py'))
sha, require = V['sha'], V['require']
WORD, HALF = V['WORD'], V['HALF']
SIGN = 1 << 35
MODEL = V['MODEL']
# A concurrent, documentation-only change: the old and new exact hashes
# are recorded separately. No executable source identity is waived.
MANUAL = 'das/DAS.SIXMD'
MANUAL_OLD = '957abc0240e16dc7c2f79c1014b31888dec984bb0b9c6de1508436a7847daf59'
MANUAL_NEW = '158232f111ddabdc2d86b9a3330be7e32820e98dbe22282b88d854d86e04d55b'


def signed(w):
    return w - (1 << 36) if w & SIGN else w


def test(c, r):
    return (False, r < 0, r == 0, r <= 0, True, r >= 0, r != 0, r > 0)[c]


def prediction(model, op, ac, a, b, steps, flags):
    ea, t, mem = model['ea_model'].address_ticks(steps)
    if op == 0o254:
        require(ac == 0, 'nonordinary JRST')
        return True, t + 1000
    if op == 0o255:
        taken = bool(ac & flags)
        # ET5 short path unless PC_SET; long ET6..ET10 path otherwise.
        return taken, t + (1000 if taken else 301)
    if 0o320 <= op <= 0o367 and not op & 8:
        # AC read + FT4, long execute path, AC write; increment or
        # complement/increment/complement inserts the arithmetic delay.
        extra, r = 0, a
        if op >= 0o360:
            extra = 200 + model['increment_ticks'](~a & WORD)
            r = (a - 1) & WORD
        elif op >= 0o340:
            extra = model['increment_ticks'](a)
            r = (a + 1) & WORD
        t = mem.read(t, ac) + 100 + 1000 + extra
        return test(op & 7, signed(r)), mem.write(t + 100, ac)
    if 0o300 <= op <= 0o317:
        taken = test(op & 7, signed(a) - signed(b if op & 8 else ea))
    elif 0o330 <= op <= 0o377 and op & 8:
        delta = -1 if op >= 0o370 else 1 if op >= 0o350 else 0
        taken = test(op & 7, signed((b + delta) & WORD))
    elif 0o600 <= op <= 0o677:
        mask = b if op & 8 else ea
        if op & 1:
            mask = ((mask & HALF) << 18) | (mask >> 18)
        taken = (False, not a & mask, True, bool(a & mask))[(op >> 1) & 3]
    else:
        raise ValueError('unsupported control opcode %03o' % op)
    return bool(taken), model['word_ticks'](op, ac, a, b, steps)


def cases(forms):
    # Keep actual relocation/context labels for the join. Run identical
    # decoded shapes only once; dynamic E values are explicitly supplied.
    shapes = sorted({tuple(f[:6]) for f in forms})
    key = 0
    indices = (0, 1, WORD, SIGN, 0o777777000001, 0o123456543210, 0o525252525252, HALF)
    # Carry chains, signed endpoints, equality, asymmetric mask halves.
    pairs = [(0, 0), (1, 0), (0, 1), (WORD, 0), (0, WORD),
             (SIGN, SIGN), (SIGN, SIGN-1), (SIGN-1, SIGN),
             (SIGN-1, 1), (SIGN, 1), (WORD, WORD),
             (0o123456654321, 0o765432123456), (0o525252525252, 0o252525252525)]
    pairs += [((1 << k)-1, 1) for k in range(37)]
    pairs += [(WORD ^ ((1 << k)-1), 1) for k in range(37)]
    for code, ac, ind, x, loc, alias in shapes:
        op = int(code, 8)
        fetch = (0o310 <= op <= 0o317 or 0o330 <= op <= 0o377 and bool(op & 8)
                 or op >= 0o600 and bool(op & 8))
        jump = op in (0o254, 0o255) or 0o320 <= op <= 0o367 and not op & 8
        imm = not fetch and not jump
        free = [r for r in range(16) if r != ac and (not x or r != x)]
        # All JFCL initial flag combinations; ordinary JRST only one.
        values = [(0, 0)] * (16 if op == 0o255 else 1) if op in (0o254, 0o255) else pairs
        for k, (a, b) in enumerate(values):
            index = indices[k % len(indices)] if x else 0
            if x == ac and x:
                a = index
            if jump:
                # AC-class AOJ (condition never) computes but never
                # fetches its target. Other jumps have real core targets.
                targets = [free[0]] if loc == 'ac' else [0o1100]
            elif imm:
                targets = [b & HALF]
            elif x or ind or loc == 'relocation-unknown':
                targets = sorted({0o1200, free[0], ac} | ({x} if x else set()))
            elif loc == 'core':
                targets = [0o1200]
            elif loc == 'ac':
                targets = [ac if alias == 'operand-ac' else free[0]]
            else:
                raise ValueError('unclassified address '+str((code, loc)))
            for ea in targets:
                operand = a if fetch and ea == ac else index if fetch and x and ea == x else b
                pointers = (0o2000, next(r for r in free if not fetch or r != ea)) if ind else (0,)
                for ptr in pointers:
                    y = ((ptr if ind else ea) - index) & HALF
                    steps = [(y, index if x else None, bool(ind))]
                    if ind:
                        steps.append((ea, None, False))
                    flags = k if op == 0o255 else 0
                    yield (key, op, ac, x, ind, y, ea, ptr, a, operand, index, flags), steps
                    key += 1


def check(rows, expected):
    remaining = dict(expected)
    for r in rows:
        key = int(r['parameter'])
        want = remaining.pop(key, None)
        got = (int(r['opcode_octal'], 8), int(r['control_transfer']), int(r['ticks']))
        require(r['form'] == 'control-v210' and want == got,
                'case %d: expected %r got %r' % (key, want, got))
    require(not remaining, 'missing samples: %d' % len(remaining))


def source_check(root, prior):
    for name, digest in prior['source_sha256'].items():
        actual = sha(root / name)
        if name == MANUAL:
            require(digest == MANUAL_OLD and actual == MANUAL_NEW, 'unreviewed manual delta')
        else:
            require(actual == digest, 'source drift '+name)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('prefix', 'work', 'output'):
        p.add_argument('--'+n, type=Path, required=True)
    args = p.parse_args()
    root = ROOT.parent
    prior, old = (json.loads(p.read_text()) for p in (PARENT, OLD))
    require(prior['parent_sha256'] == sha(OLD), 'v209 lineage')
    for name, digest in prior['manifests'].items():
        require(sha(M/name) == digest, 'v209 manifest drift '+name)
    require(sha(LEDGER) == old['manifests'][LEDGER.name], 'v208 ledger identity')
    raw = gzip.decompress(LEDGER.read_bytes())
    require(hashlib.sha256(raw).hexdigest() == old['emitted_uncompressed_sha256'], 'ledger contents')
    emitted = json.loads(raw); del raw
    source_check(root, prior)
    for name, digest in prior['tools_sha256'].items():
        require(sha(args.prefix/'bin'/name) == digest, 'tool drift '+name)
    lib = args.prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    require(sha(lib/'cc1') == emitted['cc1_sha256'], 'cc1 drift')
    for name, digest in prior['archive_sha256'].items():
        require(sha(lib/name) == digest, 'archive drift '+name)
    for name, digest in old['timing_manifest_sha256'].items():
        require(sha(M/name) == digest, 'timing drift '+name)
    forms = [r['form'] for r in emitted['forms'] if r['status']=='context-family' and r['family']=='control']
    require(len(forms) == 614 and len({tuple(f) for f in forms}) == 614, 'control inventory')
    cpu = root/'pdp6'
    inputs = [SOURCE, Path(__file__), ROOT/'tools/audit-gcc-pdp6-address-price-v209.py',
              ROOT/'misc/compat/test-aap-price-operands-v1.c', ROOT/'misc/compat/test-aap-price-control-v1.c',
              MODEL, ROOT/'tools/derive-pdp6-ea-price-v1.py', ROOT/'tools/derive-pdp6-transfer-price-v1.py',
              cpu/'emu/apr.c', cpu/'emu/mem.c', cpu/'emu/threading.c', cpu/'tools/pdp6common.c']
    inputs += sorted((cpu/'emu').glob('*.h')) + sorted((cpu/'tools').glob('*.h'))
    sources = {str(n.resolve().relative_to(root)):sha(n) for n in inputs}
    model = runpy.run_path(str(MODEL))
    # Independently replay the original control branch/word samples.
    historical = 0
    with (M/'PDP6-PRICE-CONTROL-20261203-V1.tsv').open() as f:
        for row in csv.DictReader(f, delimiter='\t'):
            name = row['form']; op = int(row['opcode_octal'],8)
            if name not in ('jump','aoj','soj','jrst','jfcl-no-test'): continue
            k = int(row['parameter']); a = (k-1)&WORD if name in ('jump','aoj','soj') else 0
            taken, ticks = prediction(model, op, 1 if name in ('jump','aoj','soj') else 0,
                                      a, 0, [(0o1100,None,False)], 0)
            require((int(taken),ticks)==(int(row['control_transfer']),int(row['ticks'])), 'historical control '+str(row))
            historical += 1
    require(historical==74, 'historical branch domain')
    args.work.mkdir()
    exe,vectors,data,log = [args.work/n for n in ('probe-v210','vectors-v210.txt','samples-v210.tsv','probe-v210.log')]
    expected={}
    with vectors.open('x',encoding='ascii') as out:
        for vector,steps in cases(forms):
            key,op,ac,x,ind,y,ea,ptr,a,b,index,flags=vector
            taken,ticks=prediction(model,op,ac,a,b,steps,flags)
            expected[key]=(op,int(taken),ticks)
            out.write('%d %03o %d %d %d %06o %06o %06o %012o %012o %012o %d\n'%vector)
    cc=Path(shutil.which('cc')).resolve()
    subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections',
                    '-I'+str(cpu/'emu'),SOURCE,cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c',
                    '-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
    with vectors.open('rb') as src,data.open('xb') as out,log.open('xb') as err:
        subprocess.run([exe],stdin=src,stdout=out,stderr=err,check=True,timeout=240)
    with data.open() as f: rows=list(csv.DictReader(f,delimiter='\t'))
    check(rows,expected)
    bad=dict(rows[0]);bad['ticks']=str(int(bad['ticks'])+1)
    bad_pc=dict(rows[0]);bad_pc['control_transfer']=str(1-int(bad_pc['control_transfer']))
    controls=[('missing',rows[:-1]),('duplicate',rows+[rows[0]]),('wrong-tick',[bad]+rows[1:]),('wrong-outcome',[bad_pc]+rows[1:])]
    for name,corrupted in controls:
        try:check(corrupted,expected)
        except ValueError:pass
        else:raise ValueError('negative control accepted: '+name)
    for name,digest in sources.items():require(sha(root/name)==digest,'probe source drift '+name)
    source_check(root,prior)
    report=dict(schema='gcc-pdp6-control-price-v210',parent_sha256=sha(PARENT),ledger_sha256=sha(LEDGER),
                cc1_sha256=emitted['cc1_sha256'],source_sha256=sources,host_cc_sha256=sha(cc),probe_sha256=sha(exe),
                vectors_sha256=sha(vectors),samples_sha256=sha(data),log_sha256=sha(log),forms=forms,
                decoded_shapes=len({tuple(f[:6]) for f in forms}),samples=len(rows),historical_branch_rows=historical,
                opcodes=sorted({f[0] for f in forms}),negative_controls=[n for n,_ in controls],
                manual_delta=dict(path=MANUAL,old_sha256=MANUAL_OLD,new_sha256=MANUAL_NEW,classification='documentation only; all executable inputs identical'),
                scope='executive, core code, one 16K core bank, fast ACs; direct/indexed or one indirect hop; valid core branch targets except never-taken AC target; JFCL flags enumerated; no interrupts',
                source_complete=False,deployment_ready=False)
    with args.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',len(rows),'intervals;',len(forms),'forms;',historical,'historical branch samples')


if __name__=='__main__':main()
