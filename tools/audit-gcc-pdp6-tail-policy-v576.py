#!/usr/bin/env python3
"""Exercise all 23 V575 residual forms; no early exit on a form failure.

Use the actual encoded operands, the existing independent timing models,
physical-cell alias oracles, and exact synthetic relocation witnesses.
The two-bank SKIP cases qualify semantics, not single-bank timing.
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
sha, load, require = (V[k] for k in ('sha','load','require'))
WORD, HALF, ENTRY = (V[k] for k in ('WORD','HALF','ENTRY'))
SIGN = 1 << 35
ANCHOR = 'b6d00cee62410374da1028f8aec4e1c1bb196595a03941415c498c57c6fd2a83'
VALUES = (0,1,WORD,SIGN,SIGN-1,0o525252525252,0o123456701234)


def registers():
    return {i:(0o12345670123 + i*0o10203)&WORD for i in range(16)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','work','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();root=ROOT.parent;w=a.work;w.mkdir()
    prior=load(M/'PDP6-GCC-PHASE-G-REMAINING-POLICY-20261209-V575.json',ANCHOR)
    n='PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json';dep=load(M/n,V['ANCHORS'][n])
    for base,files in ((a.prefix,dep['installed_files']),(root/'pdp10-gcc',dep['source_sha256']),(root,prior['source_sha256'])):
        for n,h in files.items():require(sha(base/n)==h,'identity '+n)
    for n,h in prior['policy_manifests'].items():require(sha(M/n)==h,'policy '+n)
    x=load(dep['reports']['index-v567']['path'],dep['reports']['index-v567']['sha256'])
    pending={tuple(r['form']):r for r in prior['forms'] if r['status'] in ('REVIEW_REQUIRED','PARTIAL_POLICY_PASS')};require(len(pending)==23,'tail extent')
    sites=defaultdict(list);links={r['sequence']:r for r in prior['link_results']}
    for k in ('dynamic_sequence_evidence','dynamic_ap_sequence_evidence'):
        for h,r in x[k].items():
            for z in r.get('instructions',[]):
                f=tuple(z['form'])
                if f in pending:sites[f].append((h,z))
    require(set(sites)==set(pending),'missing forms')
    O=runpy.run_path(str(ROOT/'tools/audit-pdp6-gcc-price-forms-v7.py'))
    ea=runpy.run_path(str(ROOT/'tools/derive-pdp6-ea-price-v1.py'))
    word=runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'))
    mul=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-muldiv-price-v213.py'))
    stack=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-stack-price-v215.py'))
    with (M/'PDP6-PRICE-BYTE-DOMAIN-MODEL-20261203-V1.tsv').open() as f:
        components={(int(r['opcode_octal'],8),r['pointer'],r['data'],int(r['outer']),int(r['inner']),int(r['rollover'])):(int(r['width_base_ticks']),int(r['overlap_floor_ticks'])) for r in csv.DictReader(f,delimiter='\t')}
    with (M/'PDP6-PRICE-MULDIV-MODEL-20261203-V1.tsv').open() as f:
        fixed={(int(r['opcode_octal'],8),r['operand']):int(r['base_ticks']) for r in csv.DictReader(f,delimiter='\t') if r['address_form']=='0'}
    cpu=root/'pdp6'; exes={}
    for family,name in (('tail','test-aap-price-tail-v576.c'),('muldiv','test-aap-price-muldiv-v213.c')):
        exe=w/(family+'-probe-v576');src=ROOT/'misc/compat'/name
        subprocess.run(['cc','-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections','-I'+str(cpu/'emu'),str(src),str(cpu/'emu/mem.c'),str(cpu/'emu/threading.c'),str(cpu/'tools/pdp6common.c'),'-Wl,--gc-sections','-lpthread','-lm','-o',str(exe)],check=True);exes[family]=exe
    def linked(h,z):
        r=links[h];require(r['status']=='PASS','link status')
        d=Path(prior['work'])/'links'/h
        require(sha(d/'test.dxr')==r['image_sha256'] and sha(d/'test.map')==r['map_sha256'],'link witness')
        q=next(q for q in r['sites'] if q['offset']==z['offset'] and q['form']==z['form'])
        return int(q['linked_word'],8),q,d
    def byte_prediction(op,ptr,bp,addr,y,index,inner_index):
        s=(bp>>24)&63;p=(bp>>30)&63;inc=op in (0o134,0o136);roll=int(inc and p<s)
        pos=36-s if roll else p-s if inc else p
        pc='ac' if ptr<16 else 'core';dc='ac' if addr<16 else 'core'
        base,floor=components[(op,pc,dc,0,0,roll)]
        if (bp>>18)&15:base+=645+ea['transfer'].carry_extra((bp&HALF)+roll,inner_index)
        _,t,mem=ea['address_ticks']([(y,index,False)])
        delay=t-3150
        if pc=='core':delay=max(t+50,mem.ready)-max(3200,mem.ready)
        extra=word['increment_ticks'](bp&HALF)-word['increment_ticks'](0) if roll else 0
        return 75*pos+max(base+75*(s-1)+delay,floor+(delay if pc=='core' else 0))+extra
    def review(item):
        i,(f,hits)=item;d=w/('form-%02d'%i);d.mkdir();op,ac,ind,ix=int(f[0],8),f[1],f[2],f[3]
        rec=dict(form=list(f),status='FAIL',samples=0,semantic_pass=False,timing_mismatches=[],timing_unpriced=0)
        vectors=[];expected={};seen=set();family='tail';gaps=[]
        def add(kind,y,mem,ticks,taken=0,seed=0):
            require(ENTRY not in mem and ENTRY+1 not in mem and ENTRY+2 not in mem,'fixture code alias')
            ident=(kind,y,tuple(sorted(mem.items())),seed)
            if ident in seen:return
            seen.add(ident);key=len(vectors)
            vectors.append('%s %d %03o %d %d %d %06o %d %d '%(kind,key,op,ac,ix,ind,y,seed,len(mem))+' '.join('%06o %012o'%(addr,val) for addr,val in sorted(mem.items())))
            expected[key]=(int(taken),ticks)
        def byte_case(y,ptr,bp,outer_index,inner_value,pattern):
            mem=registers();mem[ac]=pattern
            if ix:mem[ix]=outer_index
            mem[ptr]=bp
            if ((y+(mem[ix] if ix else 0))&HALF)!=ptr:return
            inc=op in (0o134,0o136);s=(bp>>24)&63;p=(bp>>30)&63;roll=int(inc and p<s)
            if not (1<=s<=36 and (p<=36 if inc else p+s<=36)) or (bp>>22)&1:return
            if (bp&HALF)==HALF and roll:return
            inner=(bp>>18)&15
            if inner and inner not in (ac,ptr,ix):mem[inner]=inner_value
            nextbp=(bp&((1<<30)-1))+roll+((36-s if roll else p-s)<<30) if inc else bp
            iv=(nextbp if inner==ptr else mem[inner]) if inner else 0
            addr=((nextbp&HALF)+iv)&HALF
            if addr>=0o40000 or addr in (ENTRY,ENTRY+1,ENTRY+2) or ptr in (ENTRY,ENTRY+1,ENTRY+2):return
            if addr not in (ac,ptr,ix,inner):mem[addr]=pattern^0o123456701234
            # The existing empirical byte timing model only qualifies
            # selected inner index values. Test other actual values for
            # semantics, but do not extrapolate its price as exact.
            ticks=byte_prediction(op,ptr,bp,addr,y,mem[ix] if ix else None,iv) if not inner or iv==1 else None
            add('B',y,mem,ticks)
        try:
            if op in (0o134,0o136):
                for text in sorted({z['word'] for h,z in hits}):
                    y=int(text,8)&HALF
                    for ptr in ((3,ac,15,0o1200) if ix else (y,)):
                        if ptr<0 or ptr>=0o40000:continue
                        for s in (1,9,16,36):
                            for p0 in sorted({0,s-1,s,36}):
                                roll=int(p0<s)
                                for addr in sorted({0o1500+roll,3+roll,ac,ptr,2,0o2000}):
                                    if addr<roll:continue
                                    bp=(p0<<30)|(s<<24)|(addr-roll)
                                    for pat in (0,WORD,0o123456701234):
                                        byte_case(y,ptr,bp,(ptr-y)&HALF,0,pat)
                                if ptr==ix and ix:
                                    by=(ptr-y)&HALF;bp=(p0<<30)|(s<<24)|by
                                    byte_case(y,ptr,bp,bp,0,WORD)
            elif op in (0o135,0o137):
                concrete=set();runtime=set()
                for h,z in hits:
                    lw,q,linkdir=linked(h,z);ptr=lw&HALF
                    if 'pointer_word' in q:concrete.add((ptr,int(q['pointer_word'],8)))
                    else:runtime.add(ptr)
                for ptr,bp in sorted(concrete):
                    for iv in ((1,0o1500,0o777777001500) if (bp>>18)&15 else (0,)):
                        for pat in VALUES:byte_case(ptr,ptr,bp,0,iv,pat)
                for ptr in sorted(runtime):
                    for pos,size in ((0,9),(27,9),(0,36),(19,16)):
                        for addr in (ac,3,0o1500):
                            bp=(pos<<30)|(size<<24)|addr
                            byte_case(ptr,ptr,bp,0,0,0o123456701234)
                rec.update(concrete_pointer_pairs=len(concrete),runtime_pointer_addresses=len(runtime))
            elif op in (0o260,0o261):
                ys=sorted({linked(h,z)[0]&HALF if z['relocation'] else z['y'] for h,z in hits})
                for y in ys:
                    for end in (0o1400,0o2000,0o37775):
                        for lh in (0,0o777700,0o777777):
                            for seed in (0,7,15):
                                sp=(lh<<18)|end;top=end+1;mem=registers();mem[15]=sp;mem[top]=0
                                if op==0o260:
                                    ptr=0o1200 if ix else y;addr=0o1600
                                    if ptr in (15,ix,top,addr,ENTRY,ENTRY+1,ENTRY+2):continue
                                    if ix:mem[ix]=(ptr-y)&HALF
                                    mem[ptr]=addr
                                    steps=[(y,mem[ix] if ix else None,True),(addr,None,False)]
                                else:
                                    require(ix==15 and not ind,'SP index form');addr=(y+sp)&HALF
                                    if addr in (top,15,ENTRY,ENTRY+1,ENTRY+2):continue
                                    mem[addr]=0o123456701234
                                    steps=[(y,sp,False)]
                                v=(0,op,ix,y,addr,addr if op==0o260 else ENTRY+1,sp,mem[ix] if ix else 0,mem.get(addr,0),seed)
                                # Reuse V215 arithmetic schedule with the
                                # actual independently resolved EA chain.
                                taken,t=stack['predict'](v,dict(ea,address_ticks=lambda unused:ea['address_ticks'](steps)))
                                add('S',y,mem,t,taken,seed)
            elif op in (0o331,0o335):
                for value in VALUES:
                    mem=registers();mem[0o40000]=value
                    add('H',0o40000,mem,None,bool(value&SIGN) if op==0o331 else not bool(value&SIGN))
                gaps.append('two separate 16K banks: semantic PASS may be claimed, no single-bank timing extrapolation')
            elif op in (0o224,0o234):
                family='muldiv';actual=set()
                for h,z in hits:
                    if z['relocation']:
                        lw,q,dd=linked(h,z);addr=lw&HALF;image=O['words'](dd/'test.dxr');b=image[3+addr-0o2000];actual.add((addr,b))
                    else:actual.add((z['y'],None))
                for addr,b0 in sorted(actual):
                    for av in (0,1,-1,3,-3,17,-17,131071,-131071):
                        for bv in ((b0,) if b0 is not None else (0,1,WORD,17,0o123456701234)):
                            b=mul['signed'](bv);base=fixed[(op,'ac' if addr<16 else 'core')]
                            if op==0o224:
                                h=av&WORD;l=0o123456701234;q,r=mul['pair'](av*b);ticks=base+mul['booth'](h,bv,ea['transfer'].carry_extra)
                            else:
                                if not b:continue
                                rem=(abs(av)%abs(b))*(-1 if av*b<0 else 1);h,l=mul['pair'](av*b+rem);q,r=av&WORD,rem&WORD
                                oq,orr,t=mul['division'](h,l,bv,True,ea['transfer'].carry_extra);require((oq,orr)==(q,r),'division independent result');ticks=base+t
                            key=len(vectors);vectors.append('%d %03o %d 0 %06o %06o %d %012o %012o %012o 000000000000 %012o %012o'%(key,op,ac,addr,addr,base,h,l,bv,q,r));expected[key]=(0,ticks)
                if op==0o234:gaps.append('success domain; exceptional division uses existing policy, no new exceptional timing claim')
            else:raise ValueError('unknown residual family')
            require(vectors,'no vectors generated')
            (d/'vectors.txt').write_text('\n'.join(vectors)+'\n')
            # Run every form even when its probe aborts. A price mismatch
            # does not conceal successful semantic checks on other cases.
            with (d/'vectors.txt').open('rb') as inp,(d/'samples.tsv').open('wb') as out,(d/'probe.log').open('wb') as log:
                proc=subprocess.run([exes[family]],stdin=inp,stdout=out,stderr=log,timeout=60)
            with (d/'samples.tsv').open() as inp:rows=list(csv.DictReader(inp,delimiter='\t'))
            seenkeys=set()
            for r in rows:
                k=int(r['parameter']);require(k in expected and k not in seenkeys and int(r['opcode_octal'],8)==op,'sample identity');seenkeys.add(k)
                taken,ticks=expected[k];require(int(r['control_transfer'])==taken,'control outcome')
                if ticks is None:rec['timing_unpriced']+=1
                elif int(r['ticks'])!=ticks:rec['timing_mismatches'].append(dict(key=k,expected=ticks,observed=int(r['ticks'])))
            rec.update(samples=len(rows),generated=len(vectors),semantic_pass=proc.returncode==0 and len(seenkeys)==len(expected),returncode=proc.returncode,vectors_sha256=sha(d/'vectors.txt'),samples_sha256=sha(d/'samples.tsv'),probe_log_sha256=sha(d/'probe.log'))
            if not rec['semantic_pass']:rec.update(status='SEMANTIC_OR_HARNESS_FAILURE',error=(d/'probe.log').read_text(errors='replace')[-1000:])
            elif rec['timing_mismatches']:rec['status']='TIMING_MODEL_MISMATCH'
            elif rec['timing_unpriced']:rec['status']='SEMANTIC_PASS_CONDITIONAL_TIMING'
            else:rec['status']='BOUNDED_POLICY_PASS'
        except Exception as e:rec.update(status='FAIL',error=str(e),generated=len(vectors))
        rec['gaps']=gaps;return rec
    rows=[]
    with (w/'progress.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=4) as pool:
        for r in pool.map(review,enumerate(sorted(sites.items()))):
            rows.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            print(len(rows),r['form'],r['status'],r['samples'],'mismatch',len(r['timing_mismatches']),r.get('error',''),flush=True)
    require(len(rows)==23 and {tuple(r['form']) for r in rows}==set(pending),'complete review')
    report=dict(schema='gcc-pdp6-tail-policy-v576',parent_sha256=ANCHOR,compiler_sha256=dep['compiler_sha256'],source_commit=dep['source_commit'],work=str(w),script_sha256=sha(__file__),probe_source_sha256=sha(ROOT/'misc/compat/test-aap-price-tail-v576.c'),probe_sha256={k:sha(v) for k,v in exes.items()},forms=rows,counts=dict(Counter(r['status'] for r in rows)),samples=sum(r['samples'] for r in rows),scope='Exact encoded residual operands and synthetic linked literal values, selected aliases and independent result oracles; unresolved timing/model or semantic failures retained. Two-bank high address semantics only. No compiler or model repair.',source_complete=False,full_phase_g_complete=False,release_ready=False)
    with a.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('RESULT',report['counts'],'samples',report['samples'],flush=True)

if __name__=='__main__':main()
