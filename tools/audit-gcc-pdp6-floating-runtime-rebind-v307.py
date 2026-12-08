#!/usr/bin/env python3
"""Bind all retained FP images and all 263 archive members on v301.

Runtime word provenance is retained by exact member body, not by archive
offset. The two changed divider members receive a new assembler trace;
their form delta is reported, not automatically priced.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
LIB=Path('lib/gcc-lib/pdp10-dec-none/3.2')
F=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-floating-rebind-v219.py'))
O,T,D=F['O'],F['T'],F['D']
sha,require=F['sha'],F['require']


def load(p):
    return json.loads(Path(p).read_text())


def digest(rows):
    return hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(',',':')).encode('ascii')).hexdigest()


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','previous-prefix','floating-report','floating-work','host-work',
              'runtime-prep','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=4)
    a=ap.parse_args();a.work.mkdir()
    p=M/'PDP6-GCC-V300-FAILURE-REPAIR-20261207-V303.json'
    require(sha(p)=='30ea36876a291acc59e47ee35ee578a52dec11daace6aa08f3933f43c2451055','repair parent')
    parent=load(p)
    p=M/'PDP6-GCC-REBIND-FINAL-20261207-V261.json'
    require(sha(p)=='a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986','historical parent')
    old=load(p)
    p=M/'PDP6-GCC-IMAGE-FORMS-20261207-V261.json'
    require(sha(p)==old['manifests'][p.name],'image evidence');images=load(p)
    p=M/'PDP6-GCC-FLOATING-GRID-20261206-V226.json'
    require(sha(p)==images['manifest_sha256'][p.name],'FP baseline');fp=load(p)
    p=M/'PDP6-GCC-HOST-REBIND-20261206-V221.json.gz'
    require(sha(p)==images['manifest_sha256'][p.name],'host evidence')
    with gzip.open(p,'rt') as f:host=json.load(f)
    require(sha(a.floating_report)=='86ba9967fe1c9585ae2ded85d951cf6551176f1e16406c0b9352912a20731446','FP replay')
    fr=load(a.floating_report)
    cc=a.prefix/LIB/'cc1'
    require(fr['cc1_sha256']==parent['cc1_sha256']==sha(cc),'compiler')
    require(fr['identical']==126 and fr['translation_units']==300,'FP extent')
    require(sha(ROOT/'tools/audit-gcc-pdp6-floating-plain-v306.py')==fr['script_sha256'],'FP script')
    expected=dict(old['archive_sha256'])
    for arch,key in (('base','libgcc.a'),('pdp6','pdp6/libgcc.a')):
        require(expected[key]==parent['archive_replacement'][arch]['old_sha256'],'old archive')
        expected[key]=parent['archive_replacement'][arch]['new_sha256']
    def bind():
        require(sha(cc)==parent['cc1_sha256'],'compiler drift')
        for k,h in expected.items():require(sha(a.prefix/LIB/k)==h,'current archive '+k)
        for k,h in old['archive_sha256'].items():require(sha(a.previous_prefix/LIB/k)==h,'old archive '+k)
        for k,h in old['tools_sha256'].items():
            if k!='kcc':require(sha(a.prefix/'bin'/k)==h,'tool '+k)
        require(sha(a.host_work/'trace-v221')==host['trace_binary_sha256'],'trace binary')
    bind()
    arcs={k:O['archive'](a.prefix/LIB/k) for k in expected}
    oldarcs={k:O['archive'](a.previous_prefix/LIB/k) for k in expected}
    offsets={}
    for k in arcs:
        u,v=oldarcs[k],arcs[k]
        require(len(u['members'])==len(v['members']) and set(u['index'])==set(v['index']),'archive extent')
        for x,y in zip(u['members'],v['members']):
            offsets[k,x]=(k,y)
            require({s for s,n in u['index'].items() if n==x}=={s for s,n in v['index'].items() if n==y},'member symbol identity')
    def traced(p,r):
        require(sha(p)==r['object_sha256'] and sha(p.with_suffix('.trace'))==r['trace_sha256'],'prior trace identity')
        o=O['object_data'](O['words'](p));k,rewrite=T['trace'](p.with_suffix('.trace'),o['text']+o['data'])
        require(rewrite==r['rewrites'] and 'I' not in k[len(o['text']):],'trace classification')
        return o,k[:len(o['text'])]
    # The fresh trace was generated with the exact source and the same
    # compiler preprocessing flags used to produce the v301 archive.
    prep=a.runtime_prep
    member=prep/'divdi3-v306.dobj';newobj=O['object_data'](O['words'](member))
    newk,rewrites=T['trace'](member.with_suffix('.trace'),newobj['text']+newobj['data'])
    require('I' not in newk[len(newobj['text']):],'new runtime DATA')
    newk=newk[:len(newobj['text'])]
    for arch in ('base','pdp6'):
        require(sha(member)==parent['archive_replacement'][arch]['member_sha256'],'new divider object')
    rt={};runtime=[];change=Counter()
    for i,r in enumerate(host['runtime_rows']):
        key=r['archive'],r['offset'];newkey=offsets[key]
        obj,k=traced(a.host_work/'runtime'/('%03d.dobj'%i),r)
        require(obj==oldarcs[key[0]]['members'][key[1]],'old runtime body')
        current=arcs[newkey[0]]['members'][newkey[1]]
        row=dict(old_key=list(key),new_key=list(newkey),old_object_sha256=r['object_sha256'])
        if current==obj:
            row.update(status='IDENTICAL_BODY',object_sha256=r['object_sha256'],trace_sha256=r['trace_sha256'])
            rt[newkey]=(obj,k)
        else:
            require(key[0] in ('libgcc.a','pdp6/libgcc.a') and oldarcs[key[0]]['index']['__udivdi3']==key[1],'unexpected member delta')
            require(current==newobj,'new member body')
            fs=F['form_counts'](current,newk,current['text'],False)
            fs.subtract(F['form_counts'](obj,k,obj['text'],False))
            change.update(fs)
            row.update(status='CHANGED_DIVIDER',object_sha256=sha(member),trace_sha256=sha(member.with_suffix('.trace')),
                       form_delta=F['pairs']({k:v for k,v in fs.items() if v}))
            rt[newkey]=(current,newk)
        runtime.append(row)
    require(len(rt)==len(runtime)==263 and Counter(x['status'] for x in runtime)=={'IDENTICAL_BODY':261,'CHANGED_DIVIDER':2},'runtime extent')
    print('PASS 263 archive member bindings; 261 exact, two newly traced',flush=True)
    refs={(r['group'],r['cell']):r for r in fp['rows']}
    plain={(r['group'],r['cell']):r for r in fr['rows']}
    oldimages={(r['group'],r['cell']):r for r in images['floating']}
    require(len(refs)==len(plain)==len(oldimages)==126,'FP domain')
    comp=Path.home()/'tmp/gcc-frame-v220.5RpypukQ/gcc-pdp6-composed-cost-v115.zi_7am_r'
    fold=Path.home()/'tmp/gcc-pdp6-fold-exec-v77.8ypu37me'
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):env.pop(n,None)
    def task(item):
        i,h=item;key=h['group'],h['cell'];r=refs[key];q=plain[key];oldimage=oldimages[key]
        d=a.work/('%03d'%i);d.mkdir()
        result=dict(group=key[0],cell=key[1],status='FAIL')
        try:
            require(q['identical'] and r['identical'],'prior/current TU identity')
            art=(comp if key[0]=='composed' else fold)/key[1]
            crt=comp/'crt-v115.s' if key[0]=='composed' else ROOT/'support/crt0-upstream-v1.s'
            roots=[];rows=[]
            actual=sorted((art/'aap').glob('p10run-*.dobj'))
            require(len(actual)==len(h['roots'])==len(r['roots']),'root extent')
            compiled={v['name']:v for v in q['compiled']}
            for j,(ref,ro) in enumerate(zip(actual,h['roots'])):
                stem=ref.name.split('-',2)[2][:-5]
                src=crt if j==0 else a.floating_work/key[0]/key[1]/(stem+'.s')
                require(sha(src)==ro['assembly_sha256'] and sha(ref)==ro['object_sha256'],'root identity')
                if j:require(compiled[stem+'.c']['assembly_sha256']==sha(src),'current TU')
                out=d/('%02d.dobj'%j)
                with (d/('%02d.log'%j)).open('xb') as log:
                    subprocess.run([a.prefix/'bin/das','-c','-o',out,src],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
                require(sha(out)==ro['object_sha256'],'assembled root identity')
                obj,k=traced(a.host_work/'floating'/d.name/out.name,ro)
                require(obj==O['object_data'](O['words'](out)),'root trace body')
                roots.append((obj,k));rows.append(dict(object_sha256=sha(out),source_sha256=sha(src)))
            name=('pdp6/' if r['arch']=='pdp6' else '')+('raw72/' if r['bits']==72 else '')+'libgcc.a'
            objs,selected,defs=O['resolve']([x[0] for x in roots],{name:arcs[name]})
            require([list(offsets[tuple(k)]) for k in r['selected']]==[list(k) for k in selected],'selection')
            require(all(oldarcs[k[0]]['members'][k[1]]==arcs[offsets[tuple(k)][0]]['members'][offsets[tuple(k)][1]] for k in r['selected']),'selected body changed')
            tw,dw,bw,addr,image=O['replay_image'](objs,defs,0o1000)
            want=[D['sixbit']('DXR2  ')&~D['MASK'],D['halves'](tw+dw,bw),D['halves'](tw,D['sixbit']('TX2   ')>>18),*image,*([0]*((tw+dw+35)//36))]
            require(O['replay_entry'](objs,addr,0o1000,tw+dw)==0o1000,'entry')
            for backend,b in r['reports'].items():
                rd=art/backend
                require(sha(rd/'guest.report.txt')==b['report_sha256'] and 'result=PASS\n' in (rd/'guest.report.txt').read_text(),'prior model')
                require(sha(rd/'guest.dxr')==b['image_sha256']==r['image_sha256'] and list(O['words'](rd/'guest.dxr'))==want,'image')
                require(sha(rd/'guest.map')==b['map_sha256']==r['map_sha256'] and addr=={s:int(v,8) for s,v in (l.split() for l in (rd/'guest.map').read_text().splitlines())},'map')
            kinds=[x[1] for x in roots]+[rt[tuple(k)][1] for k in selected]
            pos=0;forms=Counter()
            for obj,k in zip(objs,kinds):
                forms.update(F['form_counts'](obj,k,image[pos:pos+len(k)],True));pos+=len(k)
            require(pos==tw and digest(F['pairs'](forms))==oldimage['forms_sha256'],'linked forms')
            result.update(status='RETAINED_IDENTITY',roots=rows,root_count=len(roots),selected=[list(k) for k in selected],
                          image_sha256=r['image_sha256'],map_sha256=r['map_sha256'],forms_sha256=oldimage['forms_sha256'])
        except Exception as e:result['error']=str(e)
        return result
    rows=[]
    with (a.work/'progress-v307.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for i,r in enumerate(pool.map(task,enumerate(host['floating_rows'])),1):
            rows.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            if i%24==0 or r['status']!='RETAINED_IDENTITY':print(i,r['cell'],r['status'],r.get('error',''),flush=True)
    bind();counts=Counter(r['status'] for r in rows)
    report=dict(schema='gcc-pdp6-floating-runtime-rebind-v307',cc1_sha256=sha(cc),script_sha256=sha(Path(__file__)),
                floating_report_sha256=sha(a.floating_report),runtime_rows=runtime,
                runtime_form_delta=F['pairs']({k:v for k,v in change.items() if v}),
                new_runtime_trace_sha256=sha(member.with_suffix('.trace')),new_runtime_assembly_sha256=sha(prep/'divdi3-v306.s'),
                new_runtime_rewrites=rewrites,rows=rows,counts=dict(counts),
                roots=sum(r.get('root_count',0) for r in rows),retained_guest_runs=2*counts['RETAINED_IDENTITY'],
                fresh_guest_runs=0,source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('RESULT',dict(counts),report['roots'],'roots',flush=True)
    require(counts=={'RETAINED_IDENTITY':126} and report['roots']==426,'incomplete FP rebind')


if __name__=='__main__':main()
