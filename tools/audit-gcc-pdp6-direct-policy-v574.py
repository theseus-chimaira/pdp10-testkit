#!/usr/bin/env python3
"""Apply existing V210/V231 models to remaining actual ordinary words.

Use the existing probes and independent result/PC and timing models.
Keep relocations, byte, stack and exceptional paths separate. Only
executive single-bank contexts are admitted; no universal timing bound.
"""
import argparse
import collections
import csv
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
ANCHORS = {
    'PDP6-GCC-PHASE-G-POLICY-REVIEW-20261209-V573.json': '3650b2aadb974b0a116da1049f54d88571583f50065de5610a690ee210f289e1',
    'PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json': 'e14c16ca7660a7f74e2dce038b1317cec7ff52f73849eaf5bd61d15586a096d4',
    'PDP6-GCC-STATIC-WORD-20261206-V231.json': 'f523d4a452183368fb91ab4f5b3b54d7e7e9f7ba1a0664ce168495628f3f0395',
    'PDP6-GCC-CONTROL-PRICE-20261206-V210.json': '7bedece744fa22807f5f46c59658315f6d9aa54091fb970e8a38b2a91ba5309b',
}
HALF = (1 << 18) - 1
WORD = (1 << 36) - 1
ENTRY = 0o1000


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(path, digest):
    require(sha(path) == digest, 'identity: ' + str(path))
    return json.loads(Path(path).read_text())


def shift_count_v574(ea):
    """Type 166 count: EA sign and low eight bits, not low nine bits."""
    return (ea & 255) - (256 if ea & 0o400000 else 0)


def vectors(z, values, immediate):
    """Keep the encoded word; vary only initial AC and memory state."""
    op, ac, x, y = int(z['opcode'], 8), z['ac'], z['index'], z['y']
    jump = z['operand_role'] == 'branch-target'
    if 0o300 <= op <= 0o317:
        imm = not op & 8
    elif 0o320 <= op <= 0o377 or jump:
        imm = False
    else:
        imm = immediate(op)
    if x:
        targets = (0o1100, 0o1400, 0o37777) if jump else (
            (0, 1, HALF, y) if imm else tuple(sorted({ac, x, 3, 0o1200, 0o37777})))
    else:
        targets = (y,)
    for ea in targets:
        if not imm and (ea >= 0o40000 or ENTRY <= ea <= ENTRY + 2):
            continue
        if jump and ea < 16:
            continue
        for k, a in enumerate(values):
            index = (((ea - y) & HALF) | (values[k] & ~HALF)) if x else 0
            if x and ac == x:
                a = index
            b = ea if imm else a if ea == ac else index if x and ea == x else values[(k + 3) % len(values)]
            yield (op, ac, x, 0, y, ea, 0, a, b, index)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('prefix', 'work', 'output'):
        parser.add_argument('--' + name, required=True, type=Path)
    arg = parser.parse_args()
    prior, deploy, static, control = [load(M / n, h) for n, h in ANCHORS.items()]
    root = ROOT.parent
    for n, h in deploy['installed_files'].items():
        require(sha(arg.prefix / n) == h, 'installation: ' + n)
    for n, h in deploy['source_sha256'].items():
        require(sha(root / 'pdp10-gcc' / n) == h, 'compiler source: ' + n)
    sources = {}
    for report in (static, control):
        for n, h in report['source_sha256'].items():
            if n.startswith(('pdp6/', 'pdp10-testkit/')):
                require(sha(root / n) == h, 'probe/model: ' + n)
                sources[n] = h
    index = load(deploy['reports']['index-v567']['path'], prior['index_sha256'])
    forms = {tuple(r['form']): r for r in prior['forms'] if r['status'].endswith('REQUIRED')}
    selected = collections.defaultdict(dict)
    allowed = {'ADDRESS', 'CONTROL', 'fixed', 'alias'}
    for section in ('dynamic_sequence_evidence', 'dynamic_ap_sequence_evidence'):
        for record in index[section].values():
            for z in record.get('instructions', []):
                f = tuple(z['form'])
                if f in forms and not z['relocation'] and not z['indirect'] and set(z['policy_ids']) <= allowed:
                    selected[f][z['word']] = z
    require(len(selected) == 128, 'selected form extent')
    v = runpy.run_path(str(ROOT / 'tools/audit-gcc-pdp6-static-word-v231.py'))
    c = runpy.run_path(str(ROOT / 'tools/audit-gcc-pdp6-control-price-v210.py'))
    model = runpy.run_path(str(ROOT / 'tools/derive-pdp6-word-price-v1.py'))
    values = v['VALUES']
    # Check every sign/ignored-middle combination, using V211's definition.
    require(all(shift_count_v574((0o400000 if n < 0 else 0) | (n & 255) | m) == n
                for n in range(-256, 256) for m in (0, 0o400, 0o125400, 0o377400)), 'shift decoder')
    arg.work.mkdir(parents=True, exist_ok=False)
    records = {}
    batches = {'word': [], 'control': []}
    for f, words in sorted(selected.items()):
        for word, z in sorted(words.items()):
            family = 'control' if 'CONTROL' in z['policy_ids'] else 'word'
            op = int(z['opcode'], 8)
            if family == 'control' and not (0o300 <= op <= 0o377 or 0o600 <= op <= 0o677 or op in (0o254, 0o255)):
                raise ValueError('unsupported control ' + word)
            if family == 'word' and not (0o200 <= op <= 0o217 or 0o270 <= op <= 0o277 or 0o400 <= op <= 0o577):
                raise ValueError('unsupported word ' + word)
            vs = list(vectors(z, values, v['immediate']))
            rec = dict(form=list(f), word=word, family=family, samples=len(vs), status='PENDING' if vs else 'OUTSIDE_FIXTURE')
            records[f, word] = rec
            for vec in vs:
                batches[family].append((rec, vec))
    cpu = root / 'pdp6'
    reports = {}
    for family, batch in batches.items():
        d = arg.work / family
        d.mkdir()
        source = ROOT / 'misc/compat' / ('test-aap-price-static-word-v231.c' if family == 'word' else 'test-aap-price-control-v210.c')
        exe = d / 'probe-v574'
        subprocess.run(['cc', '-std=c99', '-D_DEFAULT_SOURCE', '-O2', '-ffunction-sections', '-fdata-sections', '-I' + str(cpu / 'emu'), str(source), str(cpu / 'emu/mem.c'), str(cpu / 'emu/threading.c'), str(cpu / 'tools/pdp6common.c'), '-Wl,--gc-sections', '-lpthread', '-lm', '-o', str(exe)], check=True)
        expected = {}
        vecfile, data, log = (d / n for n in ('vectors.txt', 'samples.tsv', 'probe.log'))
        with vecfile.open('x') as out:
            for k, (rec, vec) in enumerate(batch):
                op, ac, x, ind, y, ea, ptr, a, b, ix = vec
                steps = [(y, ix if x else None, False)]
                if family == 'control':
                    taken, ticks = c['prediction'](model, op, ac, a, b, steps, 0)
                else:
                    taken, ticks = False, model['word_ticks'](op, ac, a, b, steps)
                expected[k] = (op, int(taken), ticks)
                out.write(('%d %03o %d %d %d %06o %06o %06o %012o %012o %012o' % ((k,) + vec)) + (' 0' if family == 'control' else '') + '\n')
        with vecfile.open('rb') as i, data.open('xb') as o, log.open('xb') as e:
            subprocess.run([str(exe)], stdin=i, stdout=o, stderr=e, check=True, timeout=180)
        with data.open() as inp:
            rows = list(csv.DictReader(inp, delimiter='\t'))
        (v['compare'] if family == 'word' else c['check'])(rows, expected)
        for rec, vec in batch:
            rec['status'] = 'BOUNDED_MODEL_PASS'
        reports[family] = dict(samples=len(rows), vectors_sha256=sha(vecfile), samples_sha256=sha(data), probe_sha256=sha(exe), log_sha256=sha(log))
        print('PASS', family, len(rows), flush=True)
    reviewed = []
    for f, words in sorted(selected.items()):
        rr = [records[f, w] for w in sorted(words)]
        status = 'BOUNDED_MODEL_PASS' if all(r['status'] == 'BOUNDED_MODEL_PASS' for r in rr) else 'PARTIAL_FIXTURE'
        reviewed.append(dict(form=list(f), status=status, words=rr))
    counts = collections.Counter(r['status'] for r in reviewed)
    for n, h in sources.items():
        require(sha(root / n) == h, 'model changed: ' + n)
    result = dict(schema='gcc-pdp6-direct-policy-v574', parents=ANCHORS, compiler_sha256=deploy['compiler_sha256'], source_commit=deploy['source_commit'], sources=sources, script_sha256=sha(__file__), work=str(arg.work), shift_decoder_checks=2048, reports=reports, forms=reviewed, counts=dict(counts), scope='Exact nonrelocated ordinary words, selected data and final EA/alias classes in existing single-bank models. Outside-fixture words retained, no universal timing or full context claim.', source_complete=False, full_phase_g_complete=False, release_ready=False)
    with arg.output.open('x') as f:
        json.dump(result, f, sort_keys=True, indent=2)
        f.write('\n')
    print('RESULT', dict(counts), 'words', len(records), 'samples', sum(q['samples'] for q in reports.values()), flush=True)


if __name__ == '__main__':
    main()
