#!/usr/bin/env python3
"""Rebind F floating workloads to the current GCC/host DAS candidate.

Recompile all retained F77 TUs; recompile current F115 TUs and compare
with fresh dual-emulator results. Reassemble real DOBJ and trace code
provenance, replay archive extraction and exact DXR/map. Keep new forms
separate from the completed finite v208 timing ledger; matching opcode
or operand class alone is not proof of an exact contextual price.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-DAS-HOST-REQUALIFICATION-FINAL-20261206-V218.json'
V217=M/'PDP6-GCC-PRICE-LEDGER-20261206-V217.json'
V120=M/'PDP6-GCC-FLOAT-FORMS-20261204-V120.json'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-emitted-price-v208.py'))
O,T=V['O'],V['V'];sha,require=V['sha'],V['require']
D=V['C']['T']['D'];H=0o777777
FPMODELS=('PDP6-FPADD-PRICE-20261203-V1.tsv','PDP6-PRICE-FP166-20261203-V1.tsv',
          'PDP6-PRICE-FP166-MODEL-20261203-V1.tsv','PDP6-PRICE-FLOAT-20261203-V1.tsv',
          'PDP6-PRICE-ROUND-ADDSUB-20261203-V1.tsv')


def load(p):return json.loads(p.read_text())


def form(w,relocated,linked):
    f=V['classify'](w,relocated,linked)
    if f[0] in ('145','155','165','175'):
        # Rounded immediate uses E as the left half, not an E fetch.
        return (f[0],f[1],f[2],f[3],'fp-immediate','index-ac' if f[3] and f[1]==f[3] else 'none',f[6])
    return f


def is_float(f):return 0o140<=int(f[0],8)<0o200 or f[0]=='132'


def form_counts(obj,kinds,image,linked):
    rels={off for sec,typ,target,off,sym,add in obj['relocs'] if sec==1}
    require(len(kinds)==len(obj['text'])==len(image),'TEXT provenance extent')
    for w,k in zip(image,kinds):
        if k=='I' and w>>27==0o145:require((w&((1<<23)-1))==0,'unexpected FADRI address fields')
    return Counter(form(w,i in rels,linked) for i,(w,k) in enumerate(zip(image,kinds)) if k=='I')


def pairs(c):return [[list(f),n] for f,n in sorted(c.items())]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','artifact-root','fold-root','old-composed','composed','hooks','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=4);a=p.parse_args();root=ROOT.parent;w=a.work;w.mkdir()
    prior=load(PARENT);require(sha(PARENT)=='4d8a988375a526e2f993c89d0ea97f6d9504196c14a8d86be3091d8069021193','v218 anchor')
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'v218 evidence '+n)
    for n,h in prior['source_sha256'].items():require(sha(root/n)==h,'current source drift '+n)
    for n,h in prior['tools_sha256'].items():require(sha(a.prefix/'bin'/n)==h,'tool drift '+n)
    lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';require(sha(lib/'cc1')==prior['driver_selection']['cc1'],'cc1 drift')
    for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive drift '+n)
    f120=load(V120);require(sha(V120)=='a33ad59b365c6526bc38dead9b9a47f6af0a2566126b374e7ca9ddbcc83a105a','F120 anchor')
    froot=a.artifact_root/'pdp6-task-f9-v118.pEGzwUJV';archives={}
    p10run_sha256=sha(a.prefix/'bin/p10run')
    for ver in ('118','119'):
        for n in ('pdp6-aap-batch-v1','pdp6'):
            require(sha(froot/('prefix-v'+ver)/'bin'/n)==prior['tools_sha256'][n],'retained emulator identity '+n)
        require(sha(froot/('prefix-v'+ver)/'bin/p10run')==p10run_sha256,'runner identity')
    for n in ('libgcc.a','pdp6/libgcc.a','raw72/libgcc.a','pdp6/raw72/libgcc.a'):
        for ver in ('118','119'):require(sha(froot/('prefix-v'+ver)/'lib/gcc-lib/pdp10-dec-none/3.2'/n)==prior['archive_sha256'][n],'F archive identity '+n)
        archives[n]=O['archive'](lib/n)
    g4=load(M/'PDP6-GCC-RUNTIME-FINAL-20261205-V171A.json');runtime=M/V['RUNTIME'];require(sha(runtime)==g4['evidence_sha256']['words'],'runtime provenance')
    rt={}
    for r in load(runtime)['rows']:
        if r['archive'] not in archives:continue
        key=(r['archive'],r['offset']);obj=archives[key[0]]['members'][key[1]];kinds=['?']*len(obj['text'])
        for i,op,ac,ind,x,y,rels in r['instructions']:
            require(kinds[i]=='?' and obj['text'][i]==(int(op,8)<<27|ac<<23|ind<<22|x<<18|y),'runtime instruction');kinds[i]='I'
        for i,k,v in r['noncode']:
            require(kinds[i]=='?' and obj['text'][i]==int(v,8),'runtime data');kinds[i]=k
        require('?' not in kinds,'runtime provenance gap');rt[key]=kinds
    # The current trace binary is the one qualified against 932 logs in v218.
    v218=load(M/next(iter(prior['manifests'])));trace=a.artifact_root/'gcc-das-host-v218.qWzTNH9h/new-v218/trace-v218';require(sha(trace)==v218['trace_binary_sha256'],'trace binary drift')
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6'):env.pop(n,None)
    jobs=[]
    for base in sorted(a.fold_root.iterdir()):
        if not base.is_dir():continue
        for cell in sorted(base.glob('*-O*')):
            if not cell.is_dir():continue
            bits,opt=cell.name.split('-');flags=['-std=gnu99','-march=pdp6','-mlong-long-'+bits+'bit','-'+opt]
            sources=[base/(n+'-v77.c') for n in ('case','operator')]
            jobs.append(('fold',base.name+'/'+cell.name,'pdp6',int(bits),opt,cell,sources,flags,ROOT/'support/crt0-upstream-v1.s',cell))
    require(len(jobs)==78,'F77 cell domain')
    for cell in sorted(a.composed.glob('current-*')):
        if not cell.is_dir():continue
        _,arch,bits,opt,kind=cell.name.split('-');flags=['-std=c99','-march='+arch,'-mtune=pdp6','-mlong-long-'+bits+'bit','-'+opt]
        # Original p10run input order is significant; recover from the
        # numbered archived DOBJ names instead of sorting the C files.
        names=[p.name.split('-',2)[2][:-5] for p in sorted((cell/'aap').glob('p10run-*.dobj'))][1:]
        sources=[a.composed/(bits+'-'+kind+'-sources')/(n+'.c') for n in names]
        oldcell=a.old_composed/cell.name
        require(all(sha(src)==sha(a.old_composed/(bits+'-'+kind+'-sources')/src.name) for src in sources),'composed input drift')
        jobs.append(('composed',cell.name,arch,int(bits),opt,cell,sources,flags,a.composed/'crt-v115.s',oldcell))
    require(len(jobs)==126,'F115 cell domain')
    # -B is the historical integer-only DAIMOS policy, not the Type
    # 166 ISA. Use the actual F compiler assembler mode, then inspect
    # every emitted opcode and preserve explicit unknown-form status.
    def assemble(src,out,flags):
        with out.with_suffix('.log').open('wb') as log:subprocess.run([a.prefix/'bin/das',*flags,'-o',out,src],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
        original=sha(out)
        with out.with_suffix('.trace').open('wb') as log:subprocess.run([trace,*flags,'-o',out,src],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
        require(sha(out)==original,'instrumentation changed DOBJ')
        obj=O['object_data'](O['words'](out));kinds,replacements=T['trace'](out.with_suffix('.trace'),obj['text']+obj['data'])
        require('I' not in kinds[len(obj['text']):],'instruction in DATA')
        return obj,kinds[:len(obj['text'])],dict(object_sha256=original,trace_sha256=sha(out.with_suffix('.trace')),rewrites=replacements)
    def run(job):
        group,ident,arch,bits,opt,cell,sources,flags,crt,oldcell=job;dest=w/group/ident;dest.mkdir(parents=True)
        compiled=[];asms=[]
        for src in sources:
            out=dest/(src.stem+'.s')
            with out.with_suffix('.compile.log').open('wb') as log:subprocess.run([a.prefix/'bin/pdp10-dec-none-gcc',*flags,'-S',src,'-o',out],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
            require(sha(out)==sha(cell/out.name),'current or retained assembly drift '+str(out))
            if group=='fold':require(sha(out)==sha(oldcell/out.name),'historical fold assembly drift')
            compiled.append(dict(name=src.name,source_sha256=sha(src),assembly_sha256=sha(out),old_assembly_sha256=sha(oldcell/out.name),old_equal=sha(out)==sha(oldcell/out.name)))
            asms.append(out)
        reference=sorted((cell/'aap').glob('p10run-*.dobj'));require(len(reference)==len(asms)+1,'root count')
        roots=[];kinds=[];objects=[]
        for i,(src,ref) in enumerate(zip([crt,*asms],reference)):
            require(ref.name.endswith('-'+src.stem+'.dobj'),'root order '+str(ref))
            out=dest/('%02d-v219.dobj'%i);obj,ks,row=assemble(src,out,['-c'])
            require(row['object_sha256']==sha(ref),'retained root DOBJ mismatch '+str(ref))
            roots.append(obj);kinds.append(ks);objects.append(dict(name=src.name,**row))
        arc=('pdp6/' if arch=='pdp6' else '')+('raw72/' if bits==72 else '')+'libgcc.a'
        objs,selected,defs=O['resolve'](roots,{arc:archives[arc]});tw,dw,bw,addr,image=O['replay_image'](objs,defs,0o1000)
        want=[D['sixbit']('DXR2  ')&~D['MASK'],D['halves'](tw+dw,bw),D['halves'](tw,D['sixbit']('TX2   ')>>18),*image,*([0]*((tw+dw+35)//36))]
        reports={}
        for backend in ('aap','simh'):
            rd=cell/backend;report=rd/'guest.report.txt';require('result=PASS\n' in report.read_text(),'missing guest success '+str(report))
            require(list(O['words'](rd/'guest.dxr'))==want,'exact image replay '+str(rd))
            require(addr=={s:int(v,8) for s,v in (line.split() for line in (rd/'guest.map').read_text().splitlines())},'map replay '+str(rd))
            require(O['replay_entry'](objs,addr,0o1000,tw+dw)==0o1000,'entry')
            meta=dict(line.split('=',1) for line in report.read_text().splitlines() if '=' in line and line.split('=',1)[0] in ('gcc','assembler','dlink','libgcc','backend','simh'))
            require(sha(Path(meta['libgcc']))==prior['archive_sha256'][arc],'reported archive identity')
            expected_prefix=froot/'prefix-v118' if group=='fold' else a.prefix
            for k,n in (('gcc','pdp10-dec-none-gcc'),('assembler','pdp10-dec-none-as'),('dlink','dlink')):
                require(sha(Path(meta[k]))==sha(expected_prefix/'bin'/n),'reported tool identity '+k)
            emulator=Path(meta['backend' if backend=='aap' else 'simh']);eh=sha(emulator)
            if backend=='aap' or group=='composed':require(eh==prior['tools_sha256']['pdp6-aap-batch-v1' if backend=='aap' else 'pdp6'],'reported emulator identity')
            reports[backend]=dict(report_sha256=sha(report),image_sha256=sha(rd/'guest.dxr'),map_sha256=sha(rd/'guest.map'),emulator_sha256=eh)
        ks=kinds+[rt[k] for k in selected];pos=0;allf=Counter();ccf=Counter()
        for i,(obj,k) in enumerate(zip(objs,ks)):
            fs=form_counts(obj,k,image[pos:pos+len(obj['text'])],True);allf.update(fs)
            if 0<i<len(roots):ccf.update(fs)
            pos+=len(obj['text'])
        require(pos==tw,'linked TEXT extent')
        return dict(group=group,cell=ident,arch=arch,bits=bits,opt=opt,compiled=compiled,roots=objects,selected=[list(k) for k in selected],reports=reports,linked_words=[tw,dw,bw],forms=pairs(allf),compiler_forms=pairs(ccf))
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:rows=list(ex.map(run,jobs))
    print('PASS',len(rows),'paired image/map replays',flush=True)
    hooks=load(a.hooks/'hooks-v116.json');require(len(hooks)==16 and sum(len(r['synthetic']) for r in hooks)==384,'hook domain')
    oldhooks=f120['natural_traces'];require(hooks==oldhooks,'hook results differ from F120')
    hookrows=[]
    for r in hooks:
        if r['arch']=='ka10':continue # Later CPU is not accepted by strict PDP-6 DAS.
        ident='%s-%s-%s-%d'%(r['arch'],r['tune'],r['opt'],r['bits']);src=a.hooks/ident/'natural-v116.s';dest=w/'hooks'/ident;dest.mkdir(parents=True)
        c=a.hooks/ident/'natural-v116.c';out=dest/'natural-v116.s';flags=['-march='+r['arch'],'-mtune='+r['tune'],'-'+r['opt'],'-mlong-long-%dbit'%r['bits']]
        with out.with_suffix('.compile.log').open('wb') as log:subprocess.run([a.prefix/'bin/pdp10-dec-none-gcc',*flags,'-S',c,'-o',out],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
        require(sha(out)==sha(src),'hook assembly drift')
        obj,k,meta=assemble(out,dest/'natural-v116.dobj',['-c']);fs=form_counts(obj,k,obj['text'],False)
        hookrows.append(dict(cell=ident,source_sha256=sha(c),assembly_sha256=sha(out),forms=pairs(fs),**meta))
    # Use exact original sample classes for historical price evidence,
    # not a blanket opcode-based reclassification of the new domain.
    v217=load(V217);prior_ledger=load(M/'PDP6-GCC-PRICE-LEDGER-FINAL-20261206-V217.json');require(sha(V217)==prior_ledger['manifests'][V217.name],'v217 ledger')
    old_forms={tuple(r['form']):r for r in v217['forms']};linked=Counter();compiler=Counter();unlinked=Counter()
    for r in rows:
        linked.update({tuple(f):n for f,n in r['forms']});compiler.update({tuple(f):n for f,n in r['compiler_forms']})
    for r in hookrows:unlinked.update({tuple(f):n for f,n in r['forms']})
    fps=defaultdict(set);samples=Counter();timing_hashes={}
    for n in FPMODELS:
        timing_hashes[n]=sha(M/n)
        if n.endswith('-MODEL-20261203-V1.tsv'):continue
        with (M/n).open() as f:
            for r in csv.DictReader(f,delimiter='\t'):
                op=r['opcode_octal'];af=int(r['parameter'])%4;loc=r['form'].rsplit('-',1)[-1]
                fps[op,loc,af].add(n);samples[op,loc,af]+=1
    require(timing_hashes[FPMODELS[0]]=='c9bc0d046e0057c79d0dc71f31ba0651e29e423791ed9e40b640199a0dbe85d0','FPADD identity')
    require(timing_hashes[FPMODELS[1]]=='a178f63c068156a639a1a535fe390af1fdf069a0467f963b78da161d4df6a3e4','FP166 identity')
    require(timing_hashes[FPMODELS[2]]=='e9a6deb77bd6fa64b16da62638b17d2571a70a1a1085e405ec1a1a8ab4ec849f','FP166 model identity')
    for n in FPMODELS[1:]:
        if n in f120['historical_sample_sha256']:require(timing_hashes[n]==f120['historical_sample_sha256'][n],'F120 price input')
    inventory=[]
    for f in sorted(set(linked)|set(unlinked)):
        op,ac,ind,x,loc,alias,rel=f;entry=dict(form=list(f),linked_instances=linked[f],compiler_instances=compiler[f],hook_unlinked_instances=unlinked[f],floating=is_float(f))
        if f in old_forms:entry.update(status='prior-v217-form',evidence=old_forms[f]['evidence'],policy=old_forms[f]['policy'])
        elif is_float(f):
            if op in ('145','155','165','175'):entry.update(status='immediate-sequence-context',evidence=['test-gcc-pdp6-inline-float-cost-v113.py','pdp6-inline-float-prices-v113.h'],policy='Matched conversion sequence evidence, not isolated immediate opcode price.')
            elif op=='132':entry.update(status='scaling-context',evidence=['derive-gcc-pdp6-prices-v26.py'],policy='Existing FSC domain requires exact shape join.')
            else:
                locs=('ac','core') if loc in ('effective-unknown','relocation-unknown') else (loc,);af=int(bool(x))+2*ind
                keys=[(op,k,af) for k in locs];refs=sorted(set().union(*(fps[k] for k in keys)))
                require(refs,'floating opcode without historical sample '+str(f))
                entry.update(status='floating-model-candidate',evidence=refs,historical_sample_count=sum(samples[k] for k in keys),policy='Historical fixed outer-address classes and normalized operand domain; exact current AC/X/alias/EA join pending.')
        else:entry.update(status='new-nonfloating-form',evidence=[],policy='Requires join to existing bounded family or separate evidence; not assumed covered.')
        inventory.append(entry)
    require({f['form'][0] for f in inventory}-{f[0] for f in old_forms}=={'144','145','154','164','174'},'unexpected numeric opcode')
    # New composed cost figures supersede F119 only for these exact cells.
    old=load(a.old_composed/'composed-v115.json');new=load(a.composed/'composed-v115.json')
    require(old==load(a.artifact_root/'gcc-pdp6-composed-cost-v115._txy2yom/composed-v115.json'),'F118/F119 cost parity')
    key=lambda r:(r['arch'],r['bits'],r['opt'],r['workload']);oldby={key(r):r for r in old['rows']};require(len(oldby)==48 and len(new['rows'])==48 and old['model']==new['model']==f120['model'],'composed cost domain')
    deltas=[]
    for r in new['rows']:
        oldr=oldby[key(r)];require(r['members']==oldr['members'],'archive selection changed')
        deltas.append(dict(configuration=list(key(r)),old={k:oldr[k] for k in ('text','data','bss','stack_written','ticks')},new={k:r[k] for k in ('text','data','bss','stack_written','ticks')},delta={k:r[k]-oldr[k] for k in ('text','data','bss','stack_written','ticks')}))
    for n,h in prior['source_sha256'].items():require(sha(root/n)==h,'publication drift '+n)
    evidence_sources={str(p.relative_to(root)):sha(p) for p in (Path(__file__),ROOT/'tools/test-gcc-pdp6-composed-cost-v115.py',ROOT/'tools/test-gcc-pdp6-floating-price-hooks-v116.py',ROOT/'tools/test-gcc-pdp6-fold-exec-v77.py',ROOT/'tools/audit-gcc-pdp6-emitted-price-v208.py',ROOT/'tools/audit-gcc-pdp6-runtime-words-v165.py',ROOT/'tools/audit-pdp6-gcc-price-forms-v7.py',ROOT/'tools/test-gcc-pdp6-conversion-cost-v111.py',ROOT/'tools/test-gcc-pdp6-inline-float-cost-v113.py',ROOT/'support/crt0-upstream-v1.s')}
    report=dict(schema='gcc-pdp6-floating-rebind-v219',parent_sha256=sha(PARENT),f120_sha256=sha(V120),v217_ledger_sha256=sha(V217),source_sha256=prior['source_sha256'],evidence_source_sha256=evidence_sources,cc1_sha256=prior['driver_selection']['cc1'],tools_sha256=prior['tools_sha256'],archive_sha256=prior['archive_sha256'],runtime_manifest_sha256=sha(runtime),trace_binary_sha256=sha(trace),p10run_sha256=p10run_sha256,timing_manifest_sha256=timing_hashes,rows=rows,hook_rows=hookrows,hook_results_sha256=sha(a.hooks/'hooks-v116.json'),old_composed_report_sha256=sha(a.old_composed/'composed-v115.json'),composed_report_sha256=sha(a.composed/'composed-v115.json'),composed_cost_deltas=deltas,forms=inventory,form_states=dict(Counter(r['status'] for r in inventory)),floating_forms=sum(r['floating'] for r in inventory),retained_fold_configurations=78,retained_fold_guest_results=156,new_composed_configurations=48,new_composed_guest_results=96,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',len(inventory),'supplemental forms;',report['floating_forms'],'floating;',report['form_states'])


if __name__=='__main__':main()
