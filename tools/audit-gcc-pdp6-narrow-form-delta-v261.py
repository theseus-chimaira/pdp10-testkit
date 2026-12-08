#!/usr/bin/env python3
"""Measure the two newly observed MOVEI forms from actual linked TEXT."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
F=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-floating-rebind-v219.py'))
O,T,sha,require=F['O'],F['T'],F['sha'],F['require']
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-static-word-v231.py'))
PARENT=M/'PDP6-GCC-NARROW-REPAIR-FINAL-20261207-V260.json'
ANCHOR='fa48be6caec9792cd0c385b646be8e76c80c53571bae16d51327ade7c6a46055'
WORD=(1<<36)-1
HALF=(1<<18)-1
def load(p):return json.loads(Path(p).read_text())
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('image-report','image-work','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work;w.mkdir()
    require(sha(PARENT)==ANCHOR,'parent')
    p=load(PARENT);im=load(a.image_report)
    require(im['parent_sha256']==ANCHOR and im['cc1_sha256']==p['cc1_sha256'] and im['script_sha256']==sha(ROOT/'tools/audit-gcc-pdp6-image-forms-v261.py'),'current image report')
    require(sha(Path(p['private_prefix'])/'lib/gcc-lib/pdp10-dec-none/3.2/cc1')==p['cc1_sha256'],'compiler')
    new={tuple(f) for f in im['new_forms']}
    require(new=={('201',1,0,4,'immediate','none',0),('201',9,0,3,'immediate','none',0)},'new form domain')
    delta=M/'PDP6-GCC-NARROW-NATURAL-REPLAY-20261207-V260.json'
    require(sha(delta)==p['manifests'][delta.name],'delta report')
    base=Path(p['private_work'])/'natural-replay-v260'
    refs={r['cell']:r for r in load(delta)['rows']}
    roots={(r['assembly_sha256'],r['object_sha256']):r for r in im['changed_roots']}
    start=len(O['object_data'](O['words'](base/'crt.dobj'))['text'])
    exact=defaultdict(set);counts=Counter();cells=[]
    for r in im['natural']:
        if not r['changed']:continue
        n=r['cell'];q=refs[n];root=roots[(r['assembly_sha256'],r['object_sha256'])]
        obj=a.image_work/root['file'];tr=obj.with_suffix('.trace');d=base/n
        require(sha(obj)==root['object_sha256']==sha(d/'oracle.dobj') and sha(tr)==root['trace_sha256'],'root identity')
        require(sha(d/'guest.dxr')==r['image_sha256']==q['image_sha256'],'linked image')
        o=O['object_data'](O['words'](obj));k,rewrites=T['trace'](tr,o['text']+o['data'])
        require(rewrites==root['rewrites'] and 'I' not in k[len(o['text']):],'trace classification')
        linked=O['words'](d/'guest.dxr')[3+start:3+start+len(o['text'])]
        require(len(linked)==len(o['text']),'root extent')
        rels={off for sec,typ,target,off,sym,add in o['relocs'] if sec==1}
        seen=Counter()
        for i,(word,kind) in enumerate(zip(linked,k)):
            if kind!='I':continue
            f=F['form'](word,i in rels,True)
            if f in new:exact[f].add(word);seen[f]+=1
        counts.update(seen);cells.append(dict(cell=n,object_sha256=sha(obj),image_sha256=sha(d/'guest.dxr'),forms=F['pairs'](seen)))
    require(len(cells)==12 and set(exact)==new and counts==Counter({f:4 for f in new}),'actual linked forms')
    model=runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'))
    vectors=[];expected={};joins=[]
    values=(0,1,WORD,1<<35,(1<<35)-1,0o777777000001,0o123456543210,0o525252525252,0o252525252525,HALF)
    for f in sorted(new):
        op=int(f[0],8);ac,ind,x=f[1:4];first=len(vectors);seen=set()
        require(op==0o201 and ac!=x and x and not ind,'MOVEI operands')
        for word in sorted(exact[f]):
            y=word&HALF
            # Include every carry-run length at the actual Y as well as
            # selected dirty high halves and wrap/boundary effective addresses.
            indices=set(values)
            for ea in (0,1,HALF,0o400000,0o377777):
                for high in (0,1<<35,WORD^HALF):
                    indices.add(((ea-y)&HALF)|high)
            for run in range(37):
                indices.add((1<<run)-1)
                indices.add(WORD^((1<<run)-1))
            for idx in sorted(indices):
                ea=(idx+y)&HALF
                for av in (0,WORD,0o525252525252):
                    v=(op,ac,x,0,y,ea,0,av,ea,idx)
                    if v in seen:continue
                    seen.add(v);expected[len(vectors)]=(op,0,model['word_ticks'](op,ac,av,ea,[(y,idx,False)]));vectors.append(v)
        joins.append(dict(form=list(f),instances=counts[f],actual_words=['%012o'%word for word in sorted(exact[f])],first=first,last=len(vectors)-1,samples=len(vectors)-first,status='bounded-exact-context',policy='MOVEI word/EA model; actual Y fields, selected full-word indices and AC values'))
    vec=w/'vectors.tsv';data=w/'samples.tsv';exe=w/'probe';log=w/'probe.log'
    with vec.open('x') as out:
        for i,v in enumerate(vectors):out.write(('%d %03o %d %d %d %06o %06o %06o %012o %012o %012o\n')%((i,)+v))
    cpu=ROOT.parent/'pdp6';cc=Path(shutil.which('cc')).resolve()
    sources=load(M/'PDP6-GCC-STATIC-WORD-20261206-V231.json')['source_sha256']
    sources[str(Path(__file__).relative_to(ROOT.parent))]=sha(Path(__file__))
    for n,h in sources.items():require(sha(ROOT.parent/n)==h,'model source '+n)
    subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections','-I'+str(cpu/'emu'),V['SOURCE'],cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c','-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
    for out in (data,w/'repeat.tsv'):
        with vec.open('rb') as i,out.open('xb') as o,log.open('ab') as e:
            subprocess.run([exe],stdin=i,stdout=o,stderr=e,check=True,timeout=120)
    require(sha(data)==sha(w/'repeat.tsv'),'sample repeat')
    rows=list(csv.DictReader(data.open(),delimiter='\t'));V['compare'](rows,expected)
    for bad in (rows[:-1],rows+[rows[0]],[dict(rows[0],ticks=str(int(rows[0]['ticks'])+1))]+rows[1:]):
        try:V['compare'](bad,expected)
        except ValueError:pass
        else:raise ValueError('negative accepted')
    result=dict(schema='gcc-pdp6-narrow-form-delta-v261',parent_sha256=ANCHOR,
                cc1_sha256=p['cc1_sha256'],script_sha256=sha(Path(__file__)),source_sha256=sources,
                image_report_sha256=sha(a.image_report),delta_report_sha256=sha(delta),cells=cells,
                joins=joins,samples=len(rows),vectors_sha256=sha(vec),samples_sha256=sha(data),
                repeat_identical=True,negative_controls=3,source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',len(joins),'new MOVEI forms;',len(rows),'exact timing intervals')
if __name__=='__main__':main()
