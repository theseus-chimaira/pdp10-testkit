#!/usr/bin/env python3
"""Join actual new AC0 regression machine words to bounded timing models.

Decode the linked compiler TEXT, not the unrelocated literal addresses.
The hand-written harness is checked by exact image replay but is not a
new compiler emitter. Keep the new corpus separate from historical counts.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
F=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-floating-rebind-v219.py'))
O,T,D,sha,require=(F[k] for k in ('O','T','D','sha','require'))
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-static-word-v231.py'))
PARENT=M/'PDP6-GCC-SCALAR-PRECISION-REPAIR-FINAL-20261207-V258.json'
REGBASE=M/'PDP6-GCC-INDEX-REPAIR-FINAL-20261206-V236.json'
H=0o777777
WORD=(1<<36)-1
VALUES=(0,1,WORD,1<<35,(1<<35)-1,0o777777000001,0o123456543210,0o525252525252,0o252525252525,H)


def load(p):return json.loads(Path(p).read_text())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','regression-work','current-index-work','index-report','host-work','image-report','work','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();w=a.work;w.mkdir();prior=load(PARENT);require(sha(PARENT)=='7c698a25790285daf384b758f88da22253c6e0b57712e107af36f45c847bb9f3','parent')
    rf=M/'PDP6-GCC-INDEX-AC0-REGRESSION-20261206-V236.json';require(sha(REGBASE)=='a93cc3f094656c5f7a46799eba19b54cc8712b00e2721dc023e2fef0f0315f6b','regression anchor');require(sha(rf)==load(REGBASE)['manifests'][rf.name],'regression report');reg=load(rf)
    cc1=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';require(sha(cc1)==prior['cc1_sha256']==prior['driver_selection']['cc1'],'cc1')
    im=load(a.image_report);require(im['parent_sha256']==sha(PARENT) and im['script_sha256']==sha(ROOT/'tools/audit-gcc-pdp6-image-forms-v259.py') and im['cc1_sha256']==sha(cc1),'current image audit')
    ip=a.index_report
    ir=load(ip);require(ir['cc1_sha256']==sha(cc1) and ir['parent_sha256']==sha(PARENT) and ir['script_sha256']==sha(ROOT/'tools/audit-gcc-pdp6-index-retained-v259.py'),'index compiler')
    current={x['cell']:x for x in ir['rows']};require(len(current)==16,'current index cells')
    old={tuple(x['form']):x for x in im['forms']};require(len(old)==2254,'historical ledger');trace=a.host_work/'trace-v221';require(sha(trace)==im['trace_binary_sha256'],'trace binary');require(sha(a.prefix/'bin/das')==prior['tools_sha256']['das'],'DAS')
    forms=Counter();exact=defaultdict(set);cells=[]
    for r in reg['rows']:
        if r['tag']!='new':continue
        n='%s-%s-%d-%s-all'%(r['tag'],r['arch'],r['bits'],r['opt']);d=a.regression_work/n;out=w/(n+'.dobj');log=w/(n+'.trace')
        for f,key in (('probe.s','assembly_sha256'),('oracle.s','oracle_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')):require(sha(d/f)==r[key],'regression artifact '+n+' '+f)
        roots=[O['object_data'](O['words'](d/('%d.dobj'%i))) for i in range(3)];require([sha(d/('%d.dobj'%i)) for i in range(3)]==r['objects'],'root identity')
        src=a.current_index_work/n/'probe.s'
        require(sha(src)==current[n]['assembly_sha256']==r['assembly_sha256'] and sha(src.with_suffix('.dobj'))==current[n]['object_sha256']==r['objects'][1],'current re-emission '+n)
        with log.open('wb') as f:subprocess.run([trace,'-F','-C','-o',out,src],stdout=f,stderr=subprocess.STDOUT,check=True,timeout=60)
        require(sha(out)==r['objects'][1],'trace object');o=roots[1];k,_=T['trace'](log,o['text']+o['data']);require('I' not in k[len(o['text']):],'trace classification');objs,selected,defs=O['resolve'](roots,{});require(not selected,'unexpected archive selection');tw,dw,bw,addr,image=O['replay_image'](objs,defs,0o1000)
        want=[D['sixbit']('DXR2  ')&~D['MASK'],D['halves'](tw+dw,bw),D['halves'](tw,D['sixbit']('TX2   ')>>18),*image,*([0]*((tw+dw+35)//36))]
        require(list(O['words'](d/'guest.dxr'))==want and addr=={s:int(v,8) for s,v in (l.split() for l in (d/'guest.map').read_text().splitlines())},'linked image/map');require(O['replay_entry'](objs,addr,0o1000,tw+dw)==0o1000,'entry')
        start=len(roots[0]['text']);linked=image[start:start+len(o['text'])];fs=F['form_counts'](o,k[:len(o['text'])],linked,True);forms.update(fs);rels={off for sec,typ,target,off,sym,add in o['relocs'] if sec==1}
        for i,(word,kind) in enumerate(zip(linked,k)):
            if kind=='I':exact[F['form'](word,i in rels,True)].add(word)
        cells.append(dict(cell=n,object_sha256=sha(out),trace_sha256=sha(log),image_sha256=r['image_sha256'],map_sha256=r['map_sha256'],forms=F['pairs'](fs)))
    require(len(cells)==16 and sum(forms.values())==932,'regression corpus');new=sorted(set(forms)-set(old));require(len(new)==8,'new form domain');model=runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'));control=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-control-price-v210.py'));vectors=[];joins=[];expected={}
    for f in new:
        op=int(f[0],8);ac,ind,x=f[1:4];require(not ind and x and not f[-1] and ac!=x and op in (0o200,0o211,0o430,0o431,0o641),'unexpected shape');first=len(vectors);seen=set();imm=V['immediate'](op)
        # Actual Y fields plus selected full-word index patterns; for
        # fetched operands, also vary the resolved fast/core alias class.
        for word in sorted(exact[f]):
            y=word&H
            for k,idx in enumerate(VALUES):
                choices=(idx,) if imm else tuple(((ea-y)&H)|(idx&~H) for ea in (ac,x,3,0o1200,0o37777))
                for index in choices:
                    ea=(index+y)&H
                    for av in (VALUES[k],VALUES[(k+3)%len(VALUES)],0o525252525252):
                        bv=ea if imm else av if ea==ac else index if ea==x else VALUES[(k+5)%len(VALUES)];v=(op,ac,x,0,y,ea,0,av,bv,index)
                        if v in seen:continue
                        seen.add(v);steps=[(y,index,False)];take,t=control['prediction'](model,op,ac,av,bv,steps,0) if op>=0o600 else (False,model['word_ticks'](op,ac,av,bv,steps));expected[len(vectors)]=(op,int(take),t);vectors.append(v)
        joins.append(dict(form=list(f),instances=forms[f],actual_words=['%012o'%word for word in sorted(exact[f])],first=first,last=len(vectors)-1,samples=len(vectors)-first,status='bounded-exact-context',policy='word/EA model; selected full-word indices and data; all actual Y fields, fast/core and alias contexts where fetched'))
    vec=w/'vectors.tsv';data=w/'samples.tsv';exe=w/'probe';log=w/'probe.log';cpu=ROOT.parent/'pdp6';cc=Path(shutil.which('cc')).resolve();sources=load(M/'PDP6-GCC-STATIC-WORD-20261206-V231.json')['source_sha256'];sources[str(Path(__file__).relative_to(ROOT.parent))]=sha(Path(__file__))
    for n,h in sources.items():require(sha(ROOT.parent/n)==h,'model source '+n)
    with vec.open('x') as out:
        for k,v in enumerate(vectors):out.write(('%d %03o %d %d %d %06o %06o %06o %012o %012o %012o\n')%((k,)+v))
    subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections','-I'+str(cpu/'emu'),V['SOURCE'],cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c','-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
    for out in (data,w/'repeat.tsv'):
        with vec.open('rb') as i,out.open('xb') as o,log.open('ab') as e:subprocess.run([exe],stdin=i,stdout=o,stderr=e,check=True,timeout=120)
    require(sha(data)==sha(w/'repeat.tsv'),'sample repeat');rows=list(csv.DictReader(data.open(),delimiter='\t'));V['compare'](rows,expected)
    for bad in (rows[:-1],rows+[rows[0]],[dict(rows[0],ticks=str(int(rows[0]['ticks'])+1))]+rows[1:]):
        try:V['compare'](bad,expected)
        except ValueError:pass
        else:raise ValueError('negative accepted')
    report=dict(schema='gcc-pdp6-index-forms-v259',parent_sha256=sha(PARENT),cc1_sha256=sha(cc1),image_report_sha256=sha(a.image_report),regression_report_sha256=sha(rf),current_index_report_sha256=sha(ip),script_sha256=sha(Path(__file__)),source_sha256=sources,cells=cells,forms=F['pairs'](forms),new_joins=joins,new_forms=len(new),combined_bounded_forms=len(old)+len(new),samples=len(rows),vectors_sha256=sha(vec),samples_sha256=sha(data),repeat_identical=True,negative_controls=3,scope='Compiler TEXT of 16 positive regression cells only; harness exact linked image retained separately; sampled bounded contexts, not full source/RTL closure.',source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 16 regression cells, 932 compiler instructions, 8 new forms,',len(rows),'exact intervals',flush=True)


if __name__=='__main__':main()
