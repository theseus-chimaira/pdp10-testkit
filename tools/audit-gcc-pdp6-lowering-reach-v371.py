#!/usr/bin/env python3
"""Consolidate v370 with narrowly checked volatile host debug addresses.

For the twelve annotated assembly differences, independently assemble
both outputs with the original assembler profile and require exact
qualified object identity. Normalize only the second decimal/hex field
of CONST_DOUBLE comments; never normalize executable assembly.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
RAW='c9bd1a5b4fd263f212c2d01a978f48e5281fc0bb6628db1779decadc06c2ae00'
CLEAN='32337c783672fbc4c05d3fdf545520fd2c59f9c73eaeb9de27b2f7e1d40d41e5'
PAT=re.compile(r'(\(const_double:[A-Z]+ -?\d+ \[0x[0-9a-f]+\]) -?\d+ \[0x[0-9a-f]+\]')


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(ok,message):
    if not ok:raise ValueError(message)


def normalize(t):
    return '\n'.join(PAT.sub(r'\1 <host>',l) if l.startswith(';') else l for l in t.splitlines())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','prior','work','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,w,prior=(x.resolve() for x in (a.prefix,a.work,a.prior));w.mkdir()
    def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(Path(f).read_text())
    r=load(prior/'reach.json',RAW);clean=load(M/'PDP6-GCC-PHASE-G-CLEAN-CONTEXT-20261208-V364.json',CLEAN);cw=Path(clean['work']);ctx=load(cw/'context-v362.json',clean['reports']['context-v362.json']);low=load(cw/'lowering-v364.json',clean['reports']['lowering-v364.json']);lower={x['cell']:x for x in low['rows']};meta={(x['domain'],x['cell']):x for x in ctx['rows']};groups={x['code']:x for x in r['groups']};require(len(groups)==104,'group extent')
    def bind():
        for k,h in clean['installed_sha256'].items():require(sha(prefix/k)==h,'install '+k)
        for k,h in clean['tool_sha256'].items():require(sha(prefix/'bin'/k)==h,'tool '+k)
        require(sha(cw/'build-v361/gcc/cc1')==clean['candidate_cc1_sha256']==r['candidate_cc1_sha256'],'compiler')
        require(sha(prior/'audit/observer/cc1')==r['observer_sha256'] and sha(prior/'audit/observer/insn-emit.c')==r['observer_source_sha256'] and sha(prior/'audit/observer/build-commands.json')==r['observer_commands_sha256'],'observer identity')
        require(sha(ROOT/'tools/audit-gcc-pdp6-lowering-reach-v370.py')==r['script_sha256'],'runner')
    bind();total=Counter();original=Counter();by_domain=defaultdict(Counter);rows=[];art=0
    for x in r['rows']:
        domain,n=x['domain'],x['cell'];d=prior/'audit/audit'/domain/n
        if domain=='floating':
            cell,_,name=n.rpartition('/');z=next(y for y in meta[domain,cell]['compiled'] if y['name']==name);src=Path(z['source']);out=Path(name).stem+'.s';ref=cw/'context-v362'/domain/cell/out
        else:
            z=meta[domain,n];srcs=list(d.glob('*.c'));require(len(srcs)==1,'source '+n);src=srcs[0];out='oracle.s' if domain=='natural' else 'caller-v334.s';ref=cw/'context-v362'/domain/n/out
        require(sha(src)==z['source_sha256'] and sha(ref)==z['assembly_sha256'],'reference '+n);ah=sha(d/out);log=d/'trace.log';counts=Counter()
        for line in log.read_text().splitlines():
            if line.startswith('LOWER370 '):
                m=re.fullmatch(r'LOWER370 (\d+) ([01])',line);require(m is not None,'event syntax');code,value=map(int,m.groups());require(code in groups,'event code');counts[code,value]+=1
        require(counts,'no events '+n);row=dict(domain=domain,cell=n,source_sha256=sha(src),assembly_sha256=ah,reference_assembly_sha256=sha(ref),trace_sha256=sha(log),events=sum(counts.values()),counts=[[c,v,k] for (c,v),k in sorted(counts.items())]);art+=3
        if x['status']=='PASS_OBSERVED':
            require(ah==x['assembly_sha256']==z['assembly_sha256'] and sha(log)==x['trace_sha256'] and counts==Counter({(c,v):k for c,v,k in x['counts']}),'exact result '+n);row['status']='PASS_EXACT';original.update(counts)
        else:
            require(domain=='lowering' and x['error']=='observer changed assembly','unexpected failure '+n);require(ah!=sha(ref) and normalize((d/out).read_text())==normalize(ref.read_text()),'non-debug delta '+n)
            q=w/n;q.mkdir(parents=True);hashes=[]
            for label,f in [('reference',ref),('observed',d/out)]:
                obj=q/(label+'.dobj');subprocess.run([prefix/'bin/pdp10-dec-none-as','-c','-o',obj,f],cwd=q,check=True,timeout=60,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);hashes.append(sha(obj))
            require(hashes[0]==hashes[1]==lower[n]['object_sha256'],'object identity '+n);row.update(status='PASS_DEBUG_ONLY',object_sha256=hashes[0]);art+=2
        total.update(counts);by_domain[domain].update(counts);rows.append(row)
    require(len(rows)==1354 and len({(x['domain'],x['cell']) for x in rows})==1354,'TU extent');require(Counter(x['status'] for x in rows)=={'PASS_EXACT':1342,'PASS_DEBUG_ONLY':12},'result extent');require(sum(original.values())==r['events'],'original totals');require(all(original[c,0]==g['null_returns'] and original[c,1]==g['nonnull_returns'] for c,g in groups.items()),'original group counts')
    dep=load(M/'PDP6-GCC-PHASE-G-DEPLOYMENT-20261208-V333.json','334b2edfee1483eac858ab8a68c75eed9af8fc0001b4be2eaed1c4eb5f9b5f03');inv=load(Path(dep['work'])/'inventory-v333.json',dep['reports']['inventory-v333.json']);defs={x['id']:x for x in inv['definitions']};outgroups=[]
    for code,g in sorted(groups.items()):
        definition=defs[g['definition']];require(definition['sha256']==g['definition_sha256'],'definition identity');states=Counter(definition['profiles'].values());outgroups.append(dict(**{k:v for k,v in g.items() if k not in ('null_returns','nonnull_returns','observed')},null_returns=total[code,0],nonnull_returns=total[code,1],observed=bool(total[code,0]+total[code,1]),profile_guard_states=dict(states),guard=definition['guard'],domains={k:dict(null_returns=c[code,0],nonnull_returns=c[code,1]) for k,c in sorted(by_domain.items())}))
    bind();out=dict(schema='gcc-pdp6-lowering-reach-v371',parent_sha256=r['parent_sha256'],raw_sha256=RAW,script_sha256=sha(__file__),candidate_cc1_sha256=clean['candidate_cc1_sha256'],observer_sha256=r['observer_sha256'],rows=rows,groups=outgroups,counts=dict(Counter(x['status'] for x in rows)),events=sum(total.values()),observed_generators=sum(g['observed'] for g in outgroups),nonnull_generators=sum(g['nonnull_returns']>0 for g in outgroups),by_kind=dict(Counter(g['kind'] for g in outgroups if g['observed'])),verified_artifacts=art,classification_changed=False,full_context_complete=False,acceptance_complete=False)
    with a.output.open('x') as f:json.dump(out,f,sort_keys=True,indent=2);f.write('\n')
    print({k:v for k,v in out.items() if k not in ('rows','groups','parent_sha256')})


if __name__=='__main__':main()
