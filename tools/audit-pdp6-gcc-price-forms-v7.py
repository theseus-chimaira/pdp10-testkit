#!/usr/bin/env python3
"""Consolidated Type 166 completion audit for a retained GCC run.

Verify the finite timing evidence and replay ordinary DOBJ1/DARC1
archive selection against the actual link map and relocated DXR2 image.
Text sections can contain literals, tables and unexecuted functions;
their bit patterns are candidates, never proof of instruction reachability.
The audit deliberately does not pass the deployment gate yet.
"""
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import struct
import subprocess
import sys


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


v6 = load('audit_v6', 'audit-pdp6-gcc-price-forms-v6.py')
v1 = v6.v5.v4.v3.v2.v1
coverage = load('coverage_v1', 'audit-p10perf-coverage-v1.py')
inventory_tool = load('inventory_v2', 'inventory-p10perf-source-v2.py')
REVIEW = v1.DATA / 'PDP6-GCC-REACHABILITY-20261203-V2.json'
HALF = (1 << 18) - 1
WORD = (1 << 36) - 1


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sixbit(s):
    n = 0
    for c in s:
        n = (n << 6) | (ord(c) - 32)
    return n


def words(path):
    raw = path.read_bytes()
    require(len(raw) % 8 == 0, 'unaligned object: ' + str(path))
    w = struct.unpack('<%dQ' % (len(raw)//8), raw)
    require(all(x <= WORD for x in w), 'non-36-bit word: ' + str(path))
    return w


def name(w, pos, n):
    require(0 < n <= 63 and pos+(n+3)//4 <= len(w), 'invalid symbol name')
    s = ''.join(chr((x >> k) & 511) for x in w[pos:pos+(n+3)//4]
                for k in (27,18,9,0))[:n]
    require(all(32 < ord(c) < 127 for c in s), 'invalid symbol character')
    return s, pos+(n+3)//4


def object_data(w):
    require(len(w) >= 5 and w[0] in (sixbit('DOBJ1 '),sixbit('DOBJ1A')), 'not DOBJ1')
    abi = w[3] & HALF
    require(abi in ((71,72) if w[0] == sixbit('DOBJ1A') else (0,)), 'invalid integer ABI tag')
    t, d, b = w[1] >> 18, w[1] & HALF, w[2] >> 18
    ns, nr = w[2] & HALF, w[3] >> 18
    entry = w[4]
    require(entry <= ns, 'invalid object entry symbol')
    pos = 5+t+d
    require(pos <= len(w), 'truncated object sections')
    syms = []
    for _ in range(ns):
        require(pos+2 <= len(w), 'truncated object symbol')
        h, value = w[pos] >> 18, w[pos+1]
        s, pos = name(w, pos+2, h & 63)
        kind, sec = h >> 15, (h >> 12) & 7
        require(kind in (1,2) and sec <= 3, 'unsupported symbol')
        require(kind != 1 or value <= HALF, 'unsupported symbol value')
        syms.append((s,kind,sec,value))
    require(pos+3*nr == len(w), 'object length mismatch')
    rels = []
    for i in range(pos,len(w),3):
        h, off = w[i] >> 18, w[i] & HALF
        sec, typ, target = h >> 15, (h >> 12) & 7, (h >> 9) & 7
        sym, add = w[i+1] & HALF, w[i+2]
        require(sec in (1,2) and typ in (1,2,3,4), 'unsupported relocation')
        require(off < (t if sec == 1 else d), 'relocation outside section')
        require(add <= HALF or add >= WORD-HALF//2, 'unsupported addend')
        require((typ in (1,3) and target in (1,2,3)) or
                (typ in (2,4) and 1 <= sym <= ns), 'invalid relocation target')
        rels.append((sec,typ,target,off,sym,add if add <= HALF else add-(1<<36)))
    return {'text':w[5:5+t], 'data':w[5+t:5+t+d], 'bss':b,
            'symbols':syms, 'relocs':rels, 'entry':entry, 'integer_abi':abi}


def archive(path):
    w = words(path)
    require(len(w) >= 2 and w[0] == sixbit('DARC1 '), 'not DARC1: '+str(path))
    count, ni = w[1] >> 18, w[1] & HALF
    pos = 2
    index = {}
    for _ in range(ni):
        require(pos < len(w), 'truncated archive index')
        off,n = w[pos] >> 18,w[pos] & HALF
        s,pos = name(w,pos+1,n)
        require(s not in index, 'duplicate archive symbol: '+s)
        index[s] = off
    members = {}
    while pos < len(w):
        n = w[pos]
        require(5 <= n <= HALF and pos+1+n <= len(w), 'invalid archive member length')
        members[pos] = object_data(w[pos+1:pos+1+n])
        pos += 1+n
    require(len(members) == count, 'archive member count mismatch')
    actual = {}
    for off,obj in members.items():
        for s,kind,_,_ in obj['symbols']:
            if kind == 1:
                require(s not in actual,'duplicate member definition: '+s)
                actual[s] = off
    require(index == actual, 'archive index does not match definitions')
    return {'sha256':v1.digest(path), 'members':members, 'index':index}


def definitions(objects):
    defs = {}
    for i,obj in enumerate(objects):
        for s,kind,sec,value in obj['symbols']:
            if kind == 1:
                require(s not in defs,'duplicate link definition: '+s)
                defs[s] = i,sec,value
    return defs


def resolve(objects, archives):
    """Ordinary DLINK: explicit objects first; libc before libgcc."""
    objects = list(objects)
    selected = []
    while True:
        defs = definitions(objects)
        chosen = None
        missing = set()
        for obj in objects:
            for s,kind,_,_ in obj['symbols']:
                if kind != 2 or s in defs:
                    continue
                missing.add(s)
                for key,a in archives.items():
                    if s in a['index']:
                        chosen = key,a['index'][s]
                        break
                if chosen is not None:
                    break
            if chosen is not None:
                break
        if chosen is None:
            require(not missing,'unresolved symbols: '+', '.join(sorted(missing)))
            require(len({o.get('integer_abi',0) for o in objects}-{0}) <= 1,
                    'mixed integer ABI in selected objects')
            return objects,selected,defs
        require(chosen not in selected,'repeated archive extraction')
        selected.append(chosen)
        objects.append(archives[chosen[0]]['members'][chosen[1]])


def replay_image(objects, defs, base):
    """Reconstruct ordinary fixed-base, non-folded DOBJ1 layout."""
    tw = sum(len(o['text']) for o in objects)
    dw = sum(len(o['data']) for o in objects)
    bases = []
    t,d,b = 0,tw,tw+dw
    for obj in objects:
        bases.append((0,t,d,b))
        t += len(obj['text']); d += len(obj['data']); b += obj['bss']
    addresses = {s: (base+bases[i][sec] if sec else 0)+value
                 for s,(i,sec,value) in defs.items()}
    image = [x for sec in ('text','data') for obj in objects for x in obj[sec]]
    for i,obj in enumerate(objects):
        for sec,typ,target,off,sym,add in obj['relocs']:
            loc = bases[i][sec]+off
            value = (base+bases[i][target] if typ in (1,3) else
                     addresses[obj['symbols'][sym-1][0]])+add
            require(-HALF <= value <= HALF and (value >= 0 or typ in (1,2)),
                    'relocation overflow')
            if typ in (3,4):
                image[loc] = ((value & HALF)<<18)|(image[loc]&HALF)
            else:
                image[loc] = (image[loc]&~HALF)|(value&HALF)
    return tw,dw,b-tw-dw,addresses,image


def replay_entry(objects, addresses, base, size):
    """DLINK selects the first explicit entry, including archive members."""
    for obj in objects:
        if obj['entry']:
            entry = addresses[obj['symbols'][obj['entry']-1][0]]
            require(base <= entry < base+size, 'entry outside image')
            return entry
    return base


def runtime_audit(run, libgcc, libc, sampled, cells):
    archives = {'libc':archive(libc), 'libgcc':archive(libgcc)}
    uses = Counter()
    linked_text = Counter()
    input_text = Counter()
    image_hash = hashlib.sha256()
    n = 0
    for status in sorted(run.glob('cells/*/status')):
        fields = dict(l.split('=',1) for l in status.read_text().splitlines() if '=' in l)
        require(fields['status']=='pass' and fields['compiler']=='gcc' and
                fields['machine']=='pdp6','wrong run cell: '+str(status))
        require(fields['runtime_library_sha256']==archives['libc']['sha256'],
                'different libc archive in run')
        reports = list((status.parent/'run').glob('*.report.txt'))
        require(len(reports)==1,'ambiguous run report')
        report = reports[0]
        meta = dict(l.split('=',1) for l in report.read_text().splitlines()
                    if '=' in l and l.split('=',1)[0] in ('libgcc','start','entry'))
        require(Path(meta['libgcc']).resolve()==libgcc.resolve(),'different libgcc path in run')
        base = int(meta['start'],8)
        require(base > 0,'zero-based linking outside scope')
        work = report.parent
        paths = sorted(work.glob('p10run-*.dobj'))
        require(paths,'no archived linker inputs')
        roots = [object_data(words(p)) for p in paths]
        for obj in roots:
            input_text.update(x>>27 for x in obj['text'])
        objects,selected,defs = resolve(roots,archives)
        tw,dw,bw,addresses,image = replay_image(objects,defs,base)
        mp = list(work.glob('*.map')); dx = list(work.glob('*.dxr'))
        require(len(mp)==len(dx)==1,'ambiguous link artifacts')
        actual = dict((s,int(a,8)) for s,a in (line.split() for line in mp[0].read_text().splitlines()))
        require(addresses==actual,'link map mismatch: '+str(mp[0]))
        w = words(dx[0]); iw = tw+dw
        entry = replay_entry(objects,addresses,base,iw)
        require(entry==int(meta['entry'],8) and w[0]&HALF==entry-base,
                'entry mismatch: '+str(dx[0]))
        require(len(w)==3+iw+(iw+35)//36 and w[0]>>18==sixbit('DXR') and
                w[1]>>18==iw and w[1]&HALF==bw and w[2]>>18==tw and
                w[2]&HALF==sixbit('TX2') and list(w[3:3+iw])==image and
                not any(w[3+iw:]),'linked image mismatch: '+str(dx[0]))
        image_hash.update(bytes.fromhex(v1.digest(dx[0])))
        for key,off in selected:
            uses[key,off]+=1
            linked_text.update(archives[key]['members'][off]['text'])
        n+=1
    require(n==cells,'runtime cell count mismatch')
    out = {}
    for key,a in archives.items():
        members=[]
        for off,obj in a['members'].items():
            defs=sorted(s for s,k,_,_ in obj['symbols'] if k==1)
            unknown=[{'offset_octal':'%06o'%i,'word_octal':'%012o'%w}
                     for i,w in enumerate(obj['text']) if '%03o'%(w>>27) not in sampled]
            members.append({'offset_words':off,'symbols':defs,'text_words':len(obj['text']),
                            'linked_cells':uses[key,off], 'unsampled_text_words':unknown})
        out[key]={'sha256':a['sha256'],'members':len(members),
                  'linked_members':sum(r['linked_cells']>0 for r in members),
                  'text_words':sum(r['text_words'] for r in members),
                  'member_review':members}
    return {'cells':n,'link_images_sha256':image_hash.hexdigest(), 'archives':out,
            'input_text_candidate_opcodes':sorted('%03o'%op for op in input_text),
            'linked_runtime_candidate_opcodes':sorted({'%03o'%(w>>27) for w in linked_text}),
            'scope':'Exact ordinary archive extraction, symbol map and relocated image replay. Text includes literals and tables. Neither linked membership nor a text bit pattern proves execution.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inventory',type=Path)
    parser.add_argument('--run-dir',required=True,type=Path)
    parser.add_argument('--libgcc',required=True,type=Path)
    parser.add_argument('--libc',required=True,type=Path)
    parser.add_argument('--git-root',type=Path,default=Path.home()/'git')
    parser.add_argument('--json',required=True,type=Path)
    parser.add_argument('--report-only',action='store_true')
    args=parser.parse_args()
    try:
        inv=json.loads(args.inventory.read_text(encoding='ascii'))
        review=json.loads(REVIEW.read_text(encoding='ascii'))
        # Recheck the retained assembly, not merely the inventory's count.
        table=inventory_tool.mnemonic_table(args.git_root/'das/das.c')
        fresh=inventory_tool.collect(args.git_root,table,args.run_dir)
        require(fresh==inv,'stale source or generated assembly inventory')
        result=v6.audit(inv,args.git_root,REVIEW)
        cov=coverage.audit([args.run_dir],coverage.load_analyzer(Path(os.environ['PDP10_PREFIX'])/'bin/p10perf'))
        require(not cov['errors'] and set(cov['processors'])=={'pdp6'},'incomplete execution evidence')
        row=cov['processors']['pdp6']
        require(not row['unpriced'] and row['cells']==row['complete_cells'] and
                row['cells']==inv['generated_assembly_files'],'incomplete pricing/run inventory')
        sampled,forms,_=v1.evidence()
        result.update(schema='pdp6-gcc-price-form-audit-v7',observed=row,
                      runtime=runtime_audit(args.run_dir,args.libgcc,args.libc,sampled,row['cells']),
                      cost_consumers=review['cost_consumers'],assembler_review=review['assembler_review'],
                      inventory_sha256=v1.digest(args.inventory))
        result['assembler_review']['known_unsampled_opcodes']=sorted(set(review['assembler_review']['known_rewrite_opcodes_octal'])-sampled)
        result['observed_outside_eligible_numeric']=sorted(set(row['opcodes'])-set(result['eligible'].values()))
        result['observed_unsampled_numeric']=sorted(set(row['opcodes'])-sampled)
        # Numeric evidence from the assembled execution is independent of
        # the lexical set. Retain the difference, but verify its domains.
        counts,_=v6.v5.v4.v3.v2.special_evidence()
        extra={}
        for op in result['observed_outside_eligible_numeric']:
            required=[(op,loc,ea) for loc in v1.ordinary_operands(op) for ea in v1.ADDRESS]
            names=sorted(n for n,v in table.items() if v&511==int(op,8))
            if required:
                missing=[list(k) for k in required if not forms.get(k)]
                extra[op]={'mnemonics':names,'fixed_forms':len(required),
                           'missing_forms':missing,'samples':sum(len(forms.get(k,())) for k in required)}
            else:
                extra[op]={'mnemonics':names,'special_formula_samples':counts[int(op,8)]}
        result['observed_extra_numeric_domains']=extra
        with args.json.open('x',encoding='ascii') as out:
            json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    except (OSError,ValueError,KeyError,IndexError,struct.error,subprocess.CalledProcessError) as exc:
        parser.exit(2,str(exc)+'\n')
    print('Ordinary fixed forms: %d/%d; special formulas: %d; sample-only: %d' %
          (result['ordinary_sampled'],result['ordinary_form_count'],result['special_formula_count'],result['special_sample_only_count']))
    print('Observed: %d cells, %d intervals, %d opcodes; zero unpriced' %
          (row['cells'],row['intervals'],len(row['opcodes'])))
    for key,a in result['runtime']['archives'].items():
        print('%s: %d/%d members linked in replay' % (key,a['linked_members'],a['members']))
    print('Exact link map/image replay: %d cells' % result['runtime']['cells'])
    print('Observed outside eligible numeric:',result['observed_outside_eligible_numeric'])
    print('Additional observed numeric domains:',result['observed_extra_numeric_domains'])
    print('Known assembler rewrite opcodes without samples:',result['assembler_review']['known_unsampled_opcodes'])
    print('Deployment gate: NOT READY')
    return 0 if args.report_only else 1


if __name__=='__main__':
    sys.exit(main())
