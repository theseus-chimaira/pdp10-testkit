#!/usr/bin/env python3
"""Reconcile static MD constraints, emitted sequences and exact lengths.

GCC -dp is an observer of final output, not proof of unobserved RTL
reachability. Remove only its exact annotation, verify original assembly
identity, and compare complete static templates (not just opcode names).
The generated attribute correction changes no output templates or RTL.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import difflib
import hashlib
import json
from pathlib import Path
import re
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
PARENT = M / 'PDP6-GCC-STATIC-SPECIAL-FINAL-20261206-V232.json'
ANN = re.compile(r'\t; (\d+)\t([^\t\n]+)\t\[length = (\d+)\]$')
TOKEN = re.compile(r'%([A-Za-z]?)(\d+)|%@')
REPAIR = {8: 2, 9: 2, 133: 2, 134: 5, 135: 6, 136: 6, 274: 2}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def tables(md):
    codes, names = {}, defaultdict(list)
    for r in md['definitions']:
        for g in r.get('generated', []):
            require(g['code'] not in codes, 'duplicate generated code')
            codes[g['code']] = (r, g)
            if g['output_format']:
                names[g['name']].append((r, g))
    require(len(codes) == 563, 'generated table size')
    return codes, names


def alt_index(p):
    a = p['id'].rsplit('/', 1)[1]
    return int(a[3:]) if a.startswith('alt') else 0


def length(r, alt):
    values = re.findall(r'\(set_attr\s+"length"\s+"([^"]+)"\)', r['source'])
    if not values:
        return 1
    require(len(values) == 1, 'nonconstant length expression ' + r['id'])
    values = values[0].split(',')
    return int(values[alt] if len(values) > 1 else values[0])


def pattern(s):
    parts, keys = [], []
    i = 0
    for a in TOKEN.finditer(s['text']):
        parts.append(re.escape(s['text'][i:a.start()]).replace(r'\ ', r'\s+'))
        i = a.end()
        if a[0] == '%@':
            parts.append(r'(?:0,)?')
            continue
        keys.append((a[1], int(a[2])))
        parts.append(r'(.*?)' if a[1] in ('V', 'Y') else r'(.+?)')
    parts.append(re.escape(s['text'][i:]).replace(r'\ ', r'\s+'))
    return re.compile(''.join(parts), re.I), keys


def match(seq, patterns, lines):
    caps = {}
    if len(seq) != len(lines):
        return None
    for (rx, keys), s, l in zip(patterns, seq, lines):
        if not l or l.split()[0].upper() not in {e['name'] for e in s['encodings']}:
            return None
        a = rx.fullmatch(l)
        if not a:
            return None
        for k, v in zip(keys, a.groups()):
            if k in caps and caps[k] != v:
                return None
            caps[k] = v
    return caps


def operand_contracts(r, p):
    out = []
    for o in r['operands']:
        if o['kind'] in ('match_dup', 'match_op_dup', 'match_par_dup'):
            out.append(dict(o, role='same-RTL-operand'))
            continue
        c = p['constraints'].get(str(o['number']), '')
        cs = o.get('constraints', [])
        if cs:
            require(c == cs[alt_index(p) if len(cs) > 1 else 0], 'constraint mismatch ' + p['id'])
        letters = c.lstrip('=+&%')
        require(re.fullmatch(r'[rxmoipIKLMNOPRFGS0-9]*', letters) is not None, 'constraint alphabet ' + c)
        # recog_data.operand_type is derived from the first constraint
        # character, not independently from every alternative.
        access = (cs[0] if cs else c)[:1]
        out.append(dict(o, selected_constraint=c, letters=letters,
                        tied_operand=int(letters) if letters.isdecimal() else None,
                        early_clobber='&' in c, commutative='%' in c,
                        output=access in ('=', '+'), read_write=access == '+'))
    return out


def check_printed(p, caps):
    checks = Counter()
    for (printer, n), value in caps.items():
        c = p['constraints'].get(str(n), '').lstrip('=+&%')
        if c in ('r', 'x') and printer in ('', 'Z'):
            require(re.fullmatch('[0-7]+', value) is not None and int(value, 8) < 16,
                    'nonregister print ' + p['id'] + ' ' + value)
            require(c != 'x' or printer == 'Z' or int(value, 8) != 0, 'AC0 index constraint ' + p['id'])
            checks['register'] += 1
        if c.isdecimal() and (printer, int(c)) in caps:
            require(value == caps[printer, int(c)], 'printed matching constraint ' + p['id'])
            checks['matching'] += 1
        if printer == 'Z' and ('', n) in caps and c in ('r', 'x'):
            require(int(value, 8) == (int(caps['', n], 8) + 1) % 16, 'pair printer ' + p['id'])
            checks['pair'] += 1
    return checks


def control(seq):
    """Possible successor edges, not a path probability or timing sum."""
    n = len(seq)
    out = []
    for i, s in enumerate(seq):
        edges = []
        for e in s['encodings']:
            op = int(e['opcode'], 8)
            target = 'external-target'
            m = re.search(r'\.([+-])([0-7]+)$', s['text'])
            if m:
                target = i + int(m[2], 8) * (1 if m[1] == '+' else -1)
                require(0 <= target <= n, 'local branch outside sequence ' + s['text'])
            fall = i + 1
            skip = i + 2 if i + 2 <= n else 'skip-next-external-word'
            if op == 0o254:
                dst = [target]
            elif op == 0o255:
                dst = [fall] if s['text'].lower() == 'jfcl' else [fall, target]
            elif op == 0o260:
                dst = ['call-target', fall]
            elif op == 0o263:
                dst = ['stack-return-target']
            elif 0o320 <= op <= 0o327 or 0o340 <= op <= 0o347 or 0o360 <= op <= 0o367:
                dst = [target] if op & 7 == 4 else [fall] if op & 7 == 0 else [fall, target]
            elif 0o300 <= op <= 0o317 or 0o330 <= op <= 0o337 or 0o350 <= op <= 0o357 or 0o370 <= op <= 0o377:
                dst = [skip] if op & 7 == 4 else [fall] if op & 7 == 0 else [fall, skip]
            elif 0o600 <= op <= 0o677:
                dst = [skip] if op & 6 == 4 else [fall] if op & 6 == 0 else [fall, skip]
            else:
                require(m is None, 'unclassified local control transfer')
                dst = [fall]
            edges.append(dict(opcode=e['opcode'], mnemonic=e['name'], successors=list(dict.fromkeys(dst))))
        out.append(dict(offset=i, text=s['text'], edges=edges))
    return out


def context(line):
    """Record emitted syntax, without pretending to resolve relocation."""
    parts = line.split(None, 1)
    e = parts[1] if len(parts) == 2 else ''
    depth = 0
    comma = None
    for i, ch in enumerate(e):
        if ch in '[(':
            depth += 1
        elif ch in '])':
            depth -= 1
        elif ch == ',' and depth == 0:
            comma = i
            break
    ac = e[:comma].strip() if comma is not None else 'implicit'
    y = e[comma+1:].strip() if comma is not None else e
    ind = y.startswith('@')
    y = y.lstrip('@')
    if y.startswith('['):
        kind = 'byte-pointer-literal' if y.upper().startswith('[POINT ') else 'value-literal'
    elif '(' in y:
        kind = 'indexed-symbolic' if re.search(r'[^0-7+\-()]', y) else 'indexed-numeric'
    elif not y or re.fullmatch(r'[-+]?[0-7]+', y):
        kind = 'numeric-E'
    else:
        kind = 'symbolic-E'
    return (parts[0].upper(), ac, int(ind), kind)


def candidates(names, label):
    n, _, a = label.rpartition('/')
    indexed = a.isdecimal()
    name = n if indexed else label
    alt = int(a)-1 if indexed else 0
    rows = [(r, g) for r, g in names[name] if (g['alternatives'] > 1) == indexed
            and alt < max(1, g['alternatives'])]
    require(rows, 'unknown annotation ' + label)
    return alt, rows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for k in ('old-prefix', 'prefix', 'old-build-gcc', 'build-gcc', 'old-md-source',
              'md', 'provenance-root', 'work', 'output'):
        ap.add_argument('--'+k, type=Path, required=True)
    ap.add_argument('--audit', action='store_true'); ap.add_argument('--jobs', type=int, default=8)
    a = ap.parse_args(); w = a.work; root = ROOT.parent
    prior = load(PARENT)
    require(sha(PARENT) == 'fdaeba86c17402d6622b1e0aa39731937349efbd0c9fc0925fa7a1484f516279', 'v232 anchor')
    ancestry = {PARENT.name: sha(PARENT)}
    for final in ('STATIC-SPECIAL-FINAL-20261206-V232', 'STATIC-WORD-FINAL-20261206-V231',
                  'SOURCE-INVENTORY-FINAL-20261206-V230', 'PROVENANCE-REBIND-FINAL-20261206-V229',
                  'RUNTIME-REBIND-FINAL-20261206-V226', 'FLOATING-JOIN-FINAL-20261206-V227'):
        f = M / ('PDP6-GCC-'+final+'.json'); ancestry[f.name] = sha(f)
        for n, h in load(f)['manifests'].items():
            require(sha(M/n) == h, 'manifest ' + n); ancestry[n] = h
    mdpath = M / 'PDP6-GCC-MD-INVENTORY-20261206-V230.json'
    oldmd, newmd = load(mdpath), load(a.md)
    inv = load(M/'PDP6-GCC-SOURCE-INVENTORY-20261206-V230.json')
    oldcodes, oldnames = tables(oldmd); newcodes, newnames = tables(newmd)
    src = root/'pdp10-gcc/gcc/config/pdp10/pdp10.md'
    mdkey = 'pdp10-gcc/gcc/config/pdp10/pdp10.md'
    source_hash = dict(prior['source_sha256']); source_hash[mdkey] = sha(src)
    require(sha(a.old_md_source) == prior['source_sha256'][mdkey], 'old source')
    require(newmd['source_sha256']['gcc/config/pdp10/pdp10.md'] == sha(src), 'new source')
    require(newmd['actual_cc1_states'] == oldmd['actual_cc1_states'] and len(newmd['actual_cc1_states']) == 64, 'profiles')
    def bind():
        drift = {}
        for n,h in source_hash.items():
            c=sha(root/n)
            if c==h:continue
            d=prior['retained_source_drift'][n];require(d['retained_sha256']==h,'retained source '+n)
            if 'snapshot' in d:require(sha(d['snapshot'])==h,'snapshot '+n)
            else:
                repo,rel=n.split('/',1);blob=subprocess.check_output(['git','-C',root/repo,'show',d['commit']+':'+rel]);require(hashlib.sha256(blob).hexdigest()==h,'committed source '+n)
            drift[n]=dict(d,current_sha256=c)
        for prefix in (a.old_prefix,a.prefix):
            for n,h in prior['tools_sha256'].items():require(sha(prefix/'bin'/n)==h,'tool '+n)
            for n,h in prior['archive_sha256'].items():require(sha(prefix/'lib/gcc-lib/pdp10-dec-none/3.2'/n)==h,'archive '+n)
        return drift
    drift=bind()
    oldcc=a.old_prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';cc=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(oldcc)==sha(a.old_build_gcc/'cc1')==oldmd['cc1_sha256']==prior['driver_selection']['cc1'],'old compiler')
    require(sha(cc)==sha(a.build_gcc/'cc1')==newmd['cc1_sha256'] and sha(cc)!=sha(oldcc),'new compiler')
    changed={code for code,(r,g) in oldcodes.items() if r['sha256']!=newcodes[code][0]['sha256']}
    require(changed==set(REPAIR),'MD definition delta')
    for code,(r,g) in oldcodes.items():
        nr,ng=newcodes[code]
        require({k:v for k,v in g.items() if k!='name'}=={k:v for k,v in ng.items() if k!='name'},'generated code delta')
        require(all(r[k]==nr[k] for k in ('action','guard','operands','profiles') if k in r),'semantic MD delta')
        if code in REPAIR:
            require(nr['source']==r['source'][:-1]+'\n  [(set_attr "length" "%d")])'%REPAIR[code], 'nonlength delta '+str(code))
    # Preserve the exact old and new generated files. The generated length
    # table must have exactly the seven new constant cases, no other change.
    generated={};old_generated={}
    for n in (*prior['generated'],'insn-attrtab.c','insn-attr.h','insn-extract.c'):
        old=a.old_build_gcc/n;new=a.build_gcc/n
        old_generated[n]=sha(old);generated[n]=sha(new)
        if n in prior['generated']:require(old_generated[n]==prior['generated'][n],'old generated '+n)
        if n in ('insn-output.c','insn-extract.c'):
            norm=lambda s:re.sub(r'\*pdp10\.md:\d+','*pdp10.md:LINE',s)
            require(norm(old.read_text())==norm(new.read_text()),'nonline generated delta '+n)
        elif n!='insn-attrtab.c':require(old.read_bytes()==new.read_bytes(),'generated delta '+n)
    oa=(a.old_build_gcc/'insn-attrtab.c').read_text();na=(a.build_gcc/'insn-attrtab.c').read_text()
    require(subprocess.check_output([a.build_gcc/'genattrtab',src])==(a.build_gcc/'insn-attrtab.c').read_bytes(),'regenerate attrtab')
    ins=[];diff=difflib.SequenceMatcher(a=oa.splitlines(),b=na.splitlines(),autojunk=False)
    for tag,i,j,k,l in diff.get_opcodes():
        if tag=='equal':continue
        require(tag=='insert','unexpected attrtab change')
        for line in na.splitlines()[k:l]:
            m=re.fullmatch(r'    case (\d+):',line);require(m is not None,'non-case attribute change');ins.append(int(m[1]))
    require(set(ins)==set(REPAIR) and len(ins)==7,'length case delta')
    for c,n in REPAIR.items():
        require(re.search(r'^    case %d:\n(?:    case \d+:\n)*      return %d;'%(c,n),na,re.M) is not None,'generated length '+str(c))
    static=defaultdict(list);paths={};seqs={};patterns={};mismatches=[];local=0;loops=0
    for p in inv['static_paths']:
        key=p['id'];r,g=oldcodes[p['code']];nr,ng=newcodes[p['code']];alt=alt_index(p)
        require(r['id']==p['definition'],'definition identity');np=nr['alternatives'][alt];require(np['constraints']==p['constraints'],'current constraint identity')
        seq=[s for s in p['sequence'] if s['kind']=='instruction'];sentinel=any(s['kind']=='split-sentinel' for s in p['sequence']);n=len(seq)
        oldlen,newlen=length(r,alt),length(nr,alt)
        if not sentinel:
            require(newlen==n,'incorrect current static length '+key)
            if oldlen!=n:mismatches.append(dict(code=p['code'],old_id=key,new_id=np['id'],old=oldlen,new=n))
        graph=control(seq);local+=sum(bool(re.search(r'\.([+-])([0-7]+)$',s['text'])) for s in seq)
        loop=any(isinstance(t,int) and t<=x['offset'] for x in graph for e in x['edges'] for t in e['successors']);loops+=loop
        paths[key]=dict(old_id=key,id=np['id'],code=p['code'],template=p['template'],guard=nr['guard'],profiles=nr['profiles'],constraints=operand_contracts(nr,p),length=newlen,words=n,split_sentinel=sentinel,control_graph=graph,has_local_loop=loop,opcodes=sorted({e['opcode'] for s in seq for e in s['encodings']}))
        static[p['code']].append(p);seqs[key]=seq;patterns[key]=[pattern(s) for s in seq]
    require(len(paths)==382 and sum(x['words'] for x in paths.values())==673 and len(mismatches)==7 and local==40 and loops==4,'static path domain')
    require({x['code']:x['new'] for x in mismatches}==REPAIR,'repair path domain')
    nat=load(M/'PDP6-GCC-NATURAL-REBIND-20261206-V226.json');require(len(nat['rows'])==924,'natural domain')
    prov={}
    for name in ('PROVENANCE-REBIND','SUPPLEMENTARY-PROVENANCE'):
        for r in load(M/('PDP6-GCC-'+name+'-20261206-V229.json'))['rows']:prov[r['cell']]=r
    require(len(prov)==924,'command domain')
    if not a.audit:
        (w/'annotated-v233').mkdir(parents=True);(w/'corrected-v233').mkdir()
    def replay(r):
        name=r['cell'];d=a.provenance_root/('run-v229' if name.startswith('main-') else 'supplement-v229')/name
        require(sha(d/'command.json')==prov[name]['command_sha256'] and sha(d/'oracle.c')==r['source_sha256'],'source and command '+name)
        command=load(d/'command.json');require(Path(command[0]).resolve()==oldcc.resolve(),'original cc1 path')
        result={}
        for tag,compiler in (('annotated-v233',oldcc),('corrected-v233',cc)):
            dest=w/tag/name
            if not a.audit:
                dest.mkdir();(dest/'oracle.c').write_bytes((d/'oracle.c').read_bytes())
                proc=subprocess.run([str(compiler),*command[1:],'-dp'],cwd=dest,capture_output=True,timeout=90,check=True)
                (dest/'compile.log').write_bytes(proc.stdout+proc.stderr)
            require(sha(dest/'oracle.c')==r['source_sha256'],'copied source '+name)
            lines=(dest/'oracle.s').read_text().splitlines(keepends=True)
            plain=''.join(ANN.sub('',l.rstrip('\n'))+'\n' for l in lines)
            require(hashlib.sha256(plain.encode('ascii')).hexdigest()==r['assembly_sha256'],'annotation changes assembly '+name)
            result[tag]=sha(dest/'oracle.s')
        return dict(cell=name,source_sha256=r['source_sha256'],assembly_sha256=r['assembly_sha256'],annotated_sha256=result['annotated-v233'],corrected_annotated_sha256=result['corrected-v233'])
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:rows=list(ex.map(replay,nat['rows']))
    print('PASS 924 original and corrected annotation-only assemblies',flush=True)
    counts=Counter();dyn=Counter();length_events=Counter();check_counts=Counter();ctx=defaultdict(Counter);samples={};total=0;percell=[]
    for row in rows:
        name=row['cell'];old=(w/'annotated-v233'/name/'oracle.s').read_text().splitlines();new=(w/'corrected-v233'/name/'oracle.s').read_text().splitlines()
        require(len(old)==len(new),'line domain '+name)
        lines=[l.split(';',1)[0].strip() for l in old];cnt=Counter();alln=0
        for i,(l,nl) in enumerate(zip(old,new)):
            x,y=ANN.search(l),ANN.search(nl);require(bool(x)==bool(y),'annotation position '+name)
            if not x:continue
            total+=1;alln+=1;require(x[1]==y[1],'RTL UID '+name)
            alt,g=candidates(oldnames,x[2]);nalt,ng=candidates(newnames,y[2]);require(alt==nalt and {z['code'] for _,z in g}=={z['code'] for _,z in ng},'selected generated code '+name)
            ps=[p for _,z in g for p in static[z['code']] if alt_index(p)==alt]
            if not ps:
                dyn[(x[2],y[2])]+=1;continue
            valid=[]
            for p in ps:
                key=p['id'];n=len(seqs[key])
                if not n or any(ANN.search(t) for t in old[i+1:i+n]):continue
                caps=match(seqs[key],patterns[key],lines[i:i+n])
                if caps is not None:valid.append((p,caps))
            require(len(valid)==1,'ambiguous or unmatched static sequence '+name+':'+str(i+1))
            p,caps=valid[0];key=p['id'];n=len(seqs[key]);require(int(x[3])==length(oldcodes[p['code']][0],alt) and int(y[3])==n,'observed length '+name)
            counts[key]+=1;cnt[key]+=1;length_events[(key,int(x[3]),int(y[3]))]+=1;check_counts.update(check_printed(p,caps))
            for j,line in enumerate(lines[i:i+n]):ctx[key][(j,*context(line))]+=1
            samples.setdefault(key,dict(cell=name,line=i+1,instructions=lines[i:i+n]))
        percell.append(dict(row,annotations=alln,static_counts=[[k,v] for k,v in sorted(cnt.items())]))
    require(total==723913 and sum(counts.values())==209778 and len(counts)==94 and sum(dyn.values())==514135,'observed annotation domain')
    require(sum(v for (k,o,n),v in length_events.items() if o!=n)==350,'old wrong length witness count')
    # Every numeric opcode has a bounded evidence reference, but this
    # is not an all-context or whole-sequence timing claim.
    observed=defaultdict(int)
    for f in load(M/'PDP6-GCC-FORM-REBIND-20261206-V227.json')['forms']:observed[f['form'][0]]+=1
    extra={}
    for ver,tag in ((231,'STATIC-WORD'),(232,'STATIC-SPECIAL')):
        fn='PDP6-GCC-%s-20261206-V%d.json'%(tag,ver)
        for j in load(M/fn)['joins']:extra[j['opcode']]=dict(manifest=fn,sample_first=j['first'],sample_last=j['last'])
    for k,r in paths.items():
        r.update(observed_events=counts[k],observed_contexts=[list(t)+[v] for t,v in sorted(ctx[k].items())],example=samples.get(k),opcode_evidence=[dict(opcode=o,observed_form_count=observed[o],additional_context=extra.get(o)) for o in r['opcodes']])
        require(all(e['observed_form_count'] or e['additional_context'] for e in r['opcode_evidence']),'opcode evidence gap')
        r['status']='natural-template-witness' if counts[k] else 'split-only' if r['split_sentinel'] else 'zero-output' if not r['words'] else 'unobserved-template-context-review'
    # A missing word, changed literal and repeated operand disagreement
    # must not be accepted by the template matcher.
    k='define_insn:316e489cd6e1e2e4/alt0';sample=samples[k]['instructions'];require(match(seqs[k],patterns[k],sample) is not None,'control baseline')
    bad=[sample[:-1],[sample[0],sample[1].replace('0400000','0400001')],[sample[0],re.sub(r'^tlc [0-7]+,','tlc 017,',sample[1])]]
    require(all(match(seqs[k],patterns[k],v) is None for v in bad),'template negative control')
    end=bind();require(set(end)|set(drift)<=set(prior['retained_source_drift']),'unreviewed drift path')
    evidence={str(Path(__file__).relative_to(root)):sha(Path(__file__)),'pdp10-gcc/gcc/final.c':sha(root/'pdp10-gcc/gcc/final.c'),'pdp10-gcc/gcc/recog.c':sha(root/'pdp10-gcc/gcc/recog.c')}
    result=dict(schema='gcc-pdp6-static-sequence-v233',parent_sha256=sha(PARENT),manifest_sha256=ancestry,md_sha256=sha(a.md),source_sha256=source_hash,evidence_source_sha256=evidence,old_cc1_sha256=sha(oldcc),cc1_sha256=sha(cc),old_generated=old_generated,generated=generated,measurement_source_drift=drift,retained_source_drift=end,repairs=mismatches,paths=list(paths.values()),cells=percell,total_annotations=total,static_annotations=sum(counts.values()),dynamic_annotations=sum(dyn.values()),dynamic_labels=[list(k)+[v] for k,v in sorted(dyn.items())],static_length_events=[list(k)+[v] for k,v in sorted(length_events.items())],printed_checks=dict(check_counts),local_branches=local,loop_paths=loops,negative_controls=['missing-word','changed-literal','different-repeated-operand'],source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 382 static contracts; seven length repairs; 94 natural alternatives, 209778 complete sequence matches; 350 old length errors corrected',flush=True)


if __name__=='__main__':main()
