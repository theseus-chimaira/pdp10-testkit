#!/usr/bin/env python3
"""Review every V574 residual form; keep failures and gaps separate.

Reuse existing isolated timing models. Link retained DOBJ sequences
against synthetic symbol definitions solely to check RH18 resolution;
never execute these synthetic linked sequences. Each form is independent.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import json
from pathlib import Path
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
V = runpy.run_path(str(ROOT / 'tools/audit-gcc-pdp6-direct-policy-v574.py'))
sha, load, require = (V[k] for k in ('sha', 'load', 'require'))
HALF, WORD, ENTRY = (V[k] for k in ('HALF', 'WORD', 'ENTRY'))
ANCHOR = '97afa42703d7aca4f7bf0661cbdc8f8cd04f9ae0798a80c376c6f7d31eb6ad72'
NAMES = {'word': 'static-word-v231', 'control': 'control-v210',
         'byte': 'byte-v212a', 'shift': 'shift-v211', 'stack': 'stack-v215',
         'muldiv': 'muldiv-v213'}
FMT = {'word': '%d %03o %d %d %d %06o %06o %06o %012o %012o %012o',
       'control': '%d %03o %d %d %d %06o %06o %06o %012o %012o %012o %d',
       'byte': '%d %03o %d %d %06o %06o %06o %d %06o %012o %012o %012o %012o',
       'shift': '%d %03o %d %d %06o %06o %012o %012o %012o %d',
       'stack': '%d %03o %d %06o %06o %06o %012o %012o %012o %d',
       'muldiv': '%d %03o %d %d %06o %06o %d %012o %012o %012o %012o %012o %012o'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for k in ('prefix', 'work', 'output'):
        p.add_argument('--' + k, required=True, type=Path)
    a = p.parse_args(); root = ROOT.parent; w = a.work
    old = load(M / 'PDP6-GCC-PHASE-G-DIRECT-POLICY-20261209-V574.json', ANCHOR)
    depname = 'PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json'
    dep = load(M / depname, V['ANCHORS'][depname])
    for base, files in ((a.prefix, dep['installed_files']), (root / 'pdp10-gcc', dep['source_sha256'])):
        for n, h in files.items(): require(sha(base / n) == h, 'source/tool drift ' + n)
    x = load(dep['reports']['index-v567']['path'], dep['reports']['index-v567']['sha256'])
    prior = {tuple(r['form']): r for r in old['remaining_forms']}
    sites = defaultdict(list); sequences = {}
    for section in ('dynamic_sequence_evidence', 'dynamic_ap_sequence_evidence'):
        for h, r in x[section].items():
            hits = [z for z in r.get('instructions', []) if tuple(z['form']) in prior]
            if hits:
                sequences[h] = (section, r, hits)
                for z in hits: sites[tuple(z['form'])].append((h, z))
    require(set(sites) == set(prior) and len(sites) == 156, 'residual extent')
    O = runpy.run_path(str(ROOT / 'tools/audit-pdp6-gcc-price-forms-v7.py'))
    # V564--V566 retained exact assembled object and trace identities.
    base = Path(dep['reports']['index-v565']['path']).parent
    w.mkdir(); links = w / 'links'; links.mkdir()
    def link_one(item):
        h, (section, r, hits) = item
        d = links / h; d.mkdir()
        rec = dict(sequence=h, status='PASS', sites=[])
        try:
            folder = base / ('dynamic-v565' if section == 'dynamic_sequence_evidence' else 'ap-v566')
            folder /= h if section == 'dynamic_sequence_evidence' else 'encoded-' + h
            objpath = folder / 'ordinary.dobj'
            require(sha(r['source']) == h and sha(objpath) == r['object_sha256'] and sha(folder / 'trace.log') == r['trace_sha256'], 'retained identity')
            obj = O['object_data'](O['words'](objpath))
            reloc = {off: (typ, target, sym, add) for sec, typ, target, off, sym, add in obj['relocs'] if sec == 1}
            for z in hits:
                off = z['offset']; require(obj['text'][off] == int(z['word'], 8), 'encoded word')
                require(reloc.get(off) == (tuple(z['relocation']) if z['relocation'] else None), 'relocation record')
            if not any(z['relocation'] for z in hits): return rec
            # Use a separate dummy symbol object, not a purported guest.
            # The root remains the first text section at octal 2000.
            defined = {n for n, k, sec, val in obj['symbols'] if k == 1}
            imports = sorted({n for n, k, sec, val in obj['symbols'] if k == 2} - defined)
            require('__start' not in defined and '__start' not in imports, 'entry conflict')
            stub = d / 'symbols.s'; stub.write_text('.text\n.global __start\n__start:\n jrst 4,0\n' + ''.join('.global ' + n + '\n' + n + ':\n .word 0\n' for n in imports))
            with (d / 'link.log').open('wb') as log:
                subprocess.run([a.prefix / 'bin/das', '-c', '-o', d / 'symbols.dobj', stub], stdout=log, stderr=subprocess.STDOUT, check=True, timeout=15)
                subprocess.run([a.prefix / 'bin/dlink', '--integer-abi=' + str(obj['integer_abi'] or 71), '-b', '2000', '-o', d / 'test.dxr', '-M', d / 'test.map', objpath, d / 'symbols.dobj'], stdout=log, stderr=subprocess.STDOUT, check=True, timeout=15)
            mp = {n: int(v, 8) for n, v in (l.split() for l in (d / 'test.map').read_text().splitlines())}
            image = O['words'](d / 'test.dxr'); tw = image[2] >> 18; size = image[1] >> 18
            bases = (0, 0o2000, 0o2000 + tw, 0o2000 + size)
            def check_reloc(off):
                typ, target, sym, add = reloc[off]
                require(typ in (1, 2), 'not RH18')
                val = (bases[target] if typ == 1 else mp[obj['symbols'][sym-1][0]]) + add
                require(-HALF <= val <= HALF, 'relocation range')
                expected = (obj['text'][off] & ~HALF) | (val & HALF)
                require(image[3 + off] == expected, 'linked RH18 mismatch')
                return expected
            for z in hits:
                if not z['relocation']: continue
                off = z['offset']; word = check_reloc(off)
                q = dict(offset=off, form=z['form'], linked_word='%012o' % word)
                if z.get('pointer_literal'):
                    poff = z['relocation'][3]
                    pw = check_reloc(poff) if poff in reloc else obj['text'][poff]
                    require(image[3+poff] == pw, 'pointer literal link')
                    q['pointer_word'] = '%012o' % pw
                rec['sites'].append(q)
            rec['image_sha256'] = sha(d / 'test.dxr'); rec['map_sha256'] = sha(d / 'test.map')
        except Exception as e:
            rec.update(status='FAIL', error=str(e))
        return rec
    with ThreadPoolExecutor(max_workers=4) as pool:
        lr = list(pool.map(link_one, sorted(sequences.items())))
    linkmap = {r['sequence']: r for r in lr}
    print('LINK', dict(Counter(r['status'] for r in lr)), 'relocated sites', sum(len(r['sites']) for r in lr), flush=True)
    # Existing verified model/probe source identities, plus the retained
    # source and sample references for specialized families.
    manifests = ['PDP6-GCC-STATIC-WORD-20261206-V231.json','PDP6-GCC-CONTROL-PRICE-20261206-V210.json','PDP6-GCC-BYTE-PRICE-20261206-V212A.json','PDP6-GCC-SHIFT-PRICE-20261206-V211.json','PDP6-GCC-MULDIV-PRICE-20261206-V213.json','PDP6-GCC-STACK-PRICE-20261206-V215.json','PDP6-GCC-ILDB-DIRECT-20261207-V293.json','PDP6-GCC-ILDB-CARRY-20261207-V294.json']
    sources = {}; refs = {}
    for name in manifests:
        path = M / name; refs[name] = sha(path); d = json.loads(path.read_text())
        for n, h in d.get('source_sha256', {}).items():
            if n.startswith(('pdp6/', 'pdp10-testkit/')):
                require(sha(root / n) == h, 'model drift ' + n); sources[n] = h
    static = runpy.run_path(str(ROOT / 'tools/audit-gcc-pdp6-static-word-v231.py'))
    control = runpy.run_path(str(ROOT / 'tools/audit-gcc-pdp6-control-price-v210.py'))
    model = runpy.run_path(str(ROOT / 'tools/derive-pdp6-word-price-v1.py'))
    ea = runpy.run_path(str(ROOT / 'tools/derive-pdp6-ea-price-v1.py'))
    byte = runpy.run_path(str(ROOT / 'tools/audit-gcc-pdp6-byte-price-v212a.py'))
    shift = runpy.run_path(str(ROOT / 'tools/audit-gcc-pdp6-shift-price-v211.py'))
    mul = runpy.run_path(str(ROOT / 'tools/audit-gcc-pdp6-muldiv-price-v213.py'))
    stack = runpy.run_path(str(ROOT / 'tools/audit-gcc-pdp6-stack-price-v215.py'))
    with (M / 'PDP6-PRICE-BYTE-DOMAIN-MODEL-20261203-V1.tsv').open() as f:
        components = {(int(r['opcode_octal'],8),r['pointer'],r['data'],int(r['outer']),int(r['inner']),int(r['rollover'])):(int(r['width_base_ticks']),int(r['overlap_floor_ticks'])) for r in csv.DictReader(f,delimiter='\t')}
    with (M / 'PDP6-PRICE-MULDIV-MODEL-20261203-V1.tsv').open() as f:
        fixed = {(int(r['opcode_octal'],8),r['operand']):int(r['base_ticks']) for r in csv.DictReader(f,delimiter='\t') if r['address_form']=='0'}
    cpu = root / 'pdp6'; exes = {}
    for family, name in NAMES.items():
        exe = w / (family + '-probe-v575'); src = ROOT / 'misc/compat' / ('test-aap-price-' + name + '.c')
        subprocess.run(['cc','-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections','-I'+str(cpu/'emu'),str(src),str(cpu/'emu/mem.c'),str(cpu/'emu/threading.c'),str(cpu/'tools/pdp6common.c'),'-Wl,--gc-sections','-lpthread','-lm','-o',str(exe)],check=True)
        exes[family] = exe
    vals = static['VALUES']; checks = {'word':static['compare'],'control':control['check'],'byte':byte['check'],'shift':shift['check'],'stack':stack['check'],'muldiv':mul['check']}
    def review(item):
        i,(f,hits) = item; d = w / ('form-%03d'%i); d.mkdir()
        policies = set(prior[f]['policy_ids']); z = hits[0][1]; op,ac,ind,ix = int(f[0],8),f[1],f[2],f[3]
        linked = sorted({int(q['linked_word'],8)&HALF for h,t in hits for q in linkmap[h]['sites'] if q['offset']==t['offset'] and tuple(q['form'])==f})
        badlinks = sorted({h for h,t in hits if linkmap[h]['status']!='PASS'})
        rec = dict(form=list(f), policies=sorted(policies), occurrences=len(hits), sequences=len({h for h,t in hits}), linked_addresses=linked, link_failures=badlinks, status='REVIEW_REQUIRED', samples=0)
        vectors=[]; expected={}; family=None; gaps=[]
        def add(vec,taken,ticks):
            k=len(vectors);vectors.append((k,)+tuple(vec));expected[k]=(op,int(taken),ticks) if family in ('word','control','stack') else (op,ticks)
        try:
            if 'BYTE' in policies:
                family='byte'
                if op in (0o134,0o136):
                    # V212A probe implements only IBP/LDB/DPB. Do not
                    # send incrementing load/deposit to its oracle.
                    if f==('134',0,0,15,'effective-unknown','none',0) and all(t['word']=='134017000000' for h,t in hits):
                        rec.update(status='RETAINED_BOUNDED_POLICY', evidence=[n for n in manifests if 'ILDB' in n], scope='V293/V294 exact form; direct local inner pointer, no wrap; not arbitrary inner paths')
                    else:gaps.append('incrementing byte AC/X alias and carry oracle not provided by V212A; retain existing sequence semantics, exact price unresolved')
                else:
                    # Existing domain vectors keep full actual AC/X and
                    # address classes, not the prelink Y. Sample their
                    # existing parameterization without an exhaustive grid.
                    for v,inner in byte['cases']([list(f)]):
                        if v[7] or v[8]:continue
                        bp=v[9];s=(bp>>24)&63;p=(bp>>30)&63
                        if s not in (1,6,9,16,18,35,36) or p not in (0,36-s):continue
                        add(v[1:],0,byte['predict'](v,inner,components,ea))
                    if any(t.get('pointer_literal',{}).get('index') or t.get('pointer_literal',{}).get('indirect') for h,t in hits):gaps.append('literal inner index is not restricted to unit value by encoded word')
                    if any(t.get('pointer_literal') for h,t in hits):gaps.append('literal pointer concrete inner selector must be joined separately; samples are operand-class policy')
            elif 'MULDIV' in policies:
                family='muldiv'
                for v in mul['cases']([list(f)],fixed,ea):
                    k,_,_,_,y,addr,base0,h,l,b,index,q,r=v
                    if not f[6] and y!=z['y']:continue
                    if op>=0o230:
                        oq,orr,t=mul['division'](h,l,b,op>=0o234,ea['transfer'].carry_extra)
                        require((oq,orr)==(q,r),'independent division result')
                    else:t=mul['booth'](h,b,ea['transfer'].carry_extra)
                    add(v[1:],0,base0+t)
                if f[6]:gaps.append('successful arithmetic class only; actual linked literal and exceptional division not priced here')
            elif 'SHIFT' in policies:
                family='shift'
                for v,_ in shift['cases']([list(f)]):
                    k,_,_,_,y,addr,h,l,index,flags=v
                    # Preserve actual encoded Y and vary the index to
                    # obtain the same effective count, including middle bits.
                    y=z['y']; index=(index&~HALF)|((addr-y)&HALF)
                    if ix==ac:h=index
                    if ix==(ac+1)&15:l=index
                    n=V['shift_count_v574'](addr);_,t,_=ea['address_ticks']([(y,index,False)])
                    add((op,ac,ix,y,addr,h,l,index,flags),0,t-3150+5550+75*abs(n))
            elif 'STACK' in policies:
                family='stack'
                if ind:gaps.append('V215/V245 stack probes do not admit indirect PUSHJ; prior V320/V557 guest results retained, timing composition unresolved')
                elif ix==15:gaps.append('stack-pointer index alias explicitly outside V215/V245 probe admission')
                else:
                    require(op==0o260 and not ix,'remaining direct stack form')
                    for top in (0o1200,0o2000,0o37777):
                        for lh in (0,0o777700,0o777777):
                            for flags in (0,7,15):
                                v=(0,op,ix,z['y'],z['y'],z['y'],(lh<<18)|(top-1),0,0,flags)
                                taken,t=stack['predict'](v,ea);add(v[1:],taken,t)
            else:
                family='control' if 'CONTROL' in policies else 'word'
                # Resolve local/external RH18 at actual synthetic links;
                # additionally cover representative final address classes.
                if f[6]:
                    addresses=set(linked)
                    if z['operand_role']=='branch-target':addresses.update((0o1100,0o1400,0o37777))
                    else:addresses.update((0,ac,3,14,0o20,0o1200,0o37777))
                else:addresses={t['y'] for h,t in hits}
                for y in sorted(addresses):
                    q=dict(z,y=y,relocation=None)
                    if ind:
                        if family!='control':gaps.append('indirect noncontrol not admitted');continue
                        for ptr in (3,0o1200):
                            if ptr in (ac,ix):continue
                            if not ix and ptr!=y:continue
                            index=(ptr-y)&HALF if ix else 0
                            for dest in (0o1400,0o37777):
                                taken,t=control['prediction'](model,op,ac,0,0,[(y,index if ix else None,True),(dest,None,False)],0)
                                add((op,ac,ix,1,y,dest,ptr,0,0,index,0),taken,t)
                        if not ix and y<0o40000 and y not in (0,ENTRY,ENTRY+1,ENTRY+2):
                            for dest in (0o1400,0o37777):
                                if dest==y:continue
                                taken,t=control['prediction'](model,op,ac,0,0,[(y,None,True),(dest,None,False)],0)
                                add((op,ac,0,1,y,dest,y,0,0,0,0),taken,t)
                    else:
                        if z['operand_role']=='word-operand' and not ix and y>=0o40000:
                            gaps.append('operand address outside existing 16K-word fixture');continue
                        for v in V['vectors'](q,vals,static['immediate']):
                            _,_,_,_,yy,addr,_,av,bv,index=v;steps=[(yy,index if ix else None,False)]
                            if family=='control':taken,t=control['prediction'](model,op,ac,av,bv,steps,0);add(v+(0,),taken,t)
                            else:add(v,0,model['word_ticks'](op,ac,av,bv,steps))
            if vectors:
                with (d/'vectors.txt').open('x') as out:
                    for v in vectors:out.write(FMT[family]%v+'\n')
                with (d/'vectors.txt').open('rb') as inp,(d/'samples.tsv').open('wb') as out,(d/'probe.log').open('wb') as log:
                    subprocess.run([exes[family]],stdin=inp,stdout=out,stderr=log,check=True,timeout=60)
                with (d/'samples.tsv').open() as inp:rows=list(csv.DictReader(inp,delimiter='\t'))
                checks[family](rows,expected)
                rec.update(samples=len(rows),vectors_sha256=sha(d/'vectors.txt'),samples_sha256=sha(d/'samples.tsv'),probe_log_sha256=sha(d/'probe.log'))
                rec['status']='BOUNDED_POLICY_PASS' if not gaps and not badlinks else 'PARTIAL_POLICY_PASS'
            elif rec['status']!='RETAINED_BOUNDED_POLICY':gaps.append('no admitted model vectors')
        except Exception as e:
            rec.update(status='FAIL',error=str(e),generated_vectors=len(vectors))
            if (d/'probe.log').exists():rec['probe_diagnostic']=(d/'probe.log').read_text(errors='replace')[-2000:]
        rec['gaps']=sorted(set(gaps)); rec['family']=family
        return rec
    rows=[]
    with (w/'progress.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=4) as pool:
        for r in pool.map(review,enumerate(sorted(sites.items()))):
            rows.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            if len(rows)%20==0 or r['status'] not in ('BOUNDED_POLICY_PASS','RETAINED_BOUNDED_POLICY'):print(len(rows),r['form'],r['status'],r.get('error',r['gaps']),flush=True)
    require(len(rows)==156 and {tuple(r['form']) for r in rows}==set(prior),'review coverage')
    for n,h in sources.items():require(sha(root/n)==h,'model drift '+n)
    counts=dict(Counter(r['status'] for r in rows))
    report=dict(schema='gcc-pdp6-remaining-policy-v575',parent_sha256=ANCHOR,compiler_sha256=dep['compiler_sha256'],source_commit=dep['source_commit'],work=str(w),script_sha256=sha(__file__),source_sha256=sources,policy_manifests=refs,probe_sha256={k:sha(v) for k,v in exes.items()},link_results=lr,counts=counts,forms=rows,samples=sum(r['samples'] for r in rows),scope='All 156 residual forms visited independently. Synthetic relocation witnesses are not application execution or exact prelink pricing. Bounded samples do not imply whole-domain or G5 acceptance.',source_complete=False,full_phase_g_complete=False,release_ready=False)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('RESULT',counts,'samples',report['samples'],flush=True)

if __name__=='__main__':main()
