#!/usr/bin/env python3
"""Join all unlinked ordinary relocation forms to actual G4 links.

Read exact archived DOBJ records, use the retained G4 extraction order,
DXR section extents and map, independently calculate the RH18 relocation
and compare with actual image words. Assign conditional word timing, not
an absolute price before the link. Retain the v215 DAS source freeze.
"""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-STACK-PRICE-FINAL-20261206-V215.json'
OLD=M/'PDP6-GCC-EMITTED-PRICE-FINAL-20261206-V208.json'
LEDGER=M/'PDP6-GCC-EMITTED-PRICE-20261206-V208.json.gz'
SOURCE=ROOT/'misc/compat/test-aap-price-relocation-v216.c'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-address-price-v209.py'))
sha,require=V['sha'],V['require']
WORD,HALF=V['WORD'],V['HALF']
MODEL=ROOT/'tools/derive-pdp6-word-price-v1.py'
O=runpy.run_path(str(ROOT/'tools/audit-pdp6-gcc-price-forms-v7.py'))
G4=M/'PDP6-GCC-RUNTIME-FINAL-20261205-V171A.json'
NAMES=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-runtime-final-v171a.py'))['NAMES']
STACK=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-stack-price-v215.py'))
DIRS={'int_exec':'gcc-task-g4-integer-v167.gE1LCmQ8',
      'float_exec':'gcc-task-g4-float-v168.Zz2Zchke',
      'compat':'gcc-task-g4-remaining-v169.ycwbjYJp',
      'core':'gcc-task-g4-core-v170.bkryrf6v',
      'optional':'gcc-task-g4-optional-v171.aEGLRAAl',
      'console':'gcc-task-g4-optional-v171.aEGLRAAl'}


# DAS is independently changing during its native overlay work. The
# installed tools and the retained exact source snapshot, not this
# unqualified working tree, define the candidate under test.
CURRENT_DAS={
 'das/Makefile':'2dbadad3b2968fb58428364972c03640b4271747f1abbe823e0c9395c75b6e38',
 'das/das.c':'057b1dde830b871062a67964ea9ccd8f7db366a0d2d0d1bf2bb8bcd2d887470c',
 'das/das_native_runtime.h':'bda1ecef6b608f3254a1b33ebe4a2dbd0e94ef2718ef668403a8e91f6e7aa464'}


def source_check(root,prior,snapshot):
    delta={}
    for n,h in prior['source_sha256'].items():
        if n in CURRENT_DAS:
            saved=prior['retained_source_drift'][n]['snapshot']
            require(sha(snapshot/saved)==h,'frozen source drift '+n)
            require(sha(root/n)==CURRENT_DAS[n],'current source drift '+n)
            delta[n]=dict(retained_sha256=h,current_sha256=CURRENT_DAS[n],snapshot=saved)
        else:require(sha(root/n)==h,'source drift '+n)
    return delta


def site_inventory(forms,rt,arcs):
    sites={};counts=Counter()
    for r in rt['rows']:
        key=(r['archive'],r['offset']);obj=arcs[key[0]]['members'][key[1]]
        byoff=defaultdict(list)
        for sec,typ,target,off,sym,add in obj['relocs']:
            if sec==1:byoff[off].append((typ,target,sym,add))
        for i,op,ac,ind,x,y,rels in r['instructions']:
            f=(op,ac,ind,x,'relocation-unknown','none',1)
            if f not in forms or not rels:continue
            raw=(int(op,8)<<27)|(ac<<23)|(ind<<22)|(x<<18)|y
            require(obj['text'][i]==raw,'archive instruction identity')
            require(len(rels)==len(byoff[i])==1 and tuple(rels[0])==byoff[i][0],'RH18 record identity')
            typ,target,sym,add=byoff[i][0]
            require(typ in (1,2),'non-RH18 relocation')
            s=(*key,i)
            require(s not in sites,'duplicate site')
            sites[s]=dict(form=list(f),member=r['member'],object_sha256=r['object_sha256'],raw_word=raw,relocation=[typ,target,sym,add])
            counts[f]+=1
    require(counts==forms,'runtime form counts')
    return sites


def links(args,g4,arcs,sites):
    bymember=defaultdict(list)
    for k,s in sites.items():bymember[k[:2]].append((k,s))
    observed=defaultdict(set);rows=[];num=0;classes=Counter();reltypes=Counter();out_of_bank=0
    for kind,dirname in DIRS.items():
        manifest=M/NAMES[kind];require(sha(manifest)==g4['evidence_sha256'][kind],'G4 link manifest')
        report=json.loads(manifest.read_text())
        wanted=[r for r in report['rows'] if any(tuple(k) in bymember for k in r['selected'])]
        if not wanted:continue
        hashes={r['image_sha256'] for r in wanted};files=defaultdict(list)
        for p in sorted((args.artifact_root/dirname).rglob('guest.dxr')):
            h=sha(p)
            if h in hashes:files[h].append(p)
        # Some compatibility cases are retained in the companion directory.
        if kind=='compat':
            for p in sorted((args.artifact_root/'gcc-task-g4-compat-v169.vwf6PNtf').rglob('guest.dxr')):
                h=sha(p)
                if h in hashes:files[h].append(p)
        for r in wanted:
            selected=[tuple(k) for k in r['selected']];objects=[arcs[k[0]]['members'][k[1]] for k in selected]
            matches=[p for p in files[r['image_sha256']] if p.with_name('guest.map').is_file() and sha(p.with_name('guest.map'))==r['map_sha256']]
            require(matches,'missing retained G4 image/map '+kind+' '+r['image_sha256'])
            p=matches[0];w=O['words'](p);mp={s:int(v,8) for s,v in (l.split() for l in p.with_name('guest.map').read_text().splitlines())}
            # G4 independently replayed these complete images. Archive
            # members are appended in their exact recorded extraction
            # order, in each section, after all explicit root objects.
            tw=w[2]>>18;size=w[1]>>18;bw=w[1]&HALF;dw=size-tw
            require(len(w)==3+size+(size+35)//36 and tw<=size,'DXR extent')
            t=tw-sum(len(o['text']) for o in objects)
            d=tw+dw-sum(len(o['data']) for o in objects)
            b=tw+dw+bw-sum(o['bss'] for o in objects)
            require(t>=0 and d>=tw and b>=size,'member placement')
            # All retained G4 ordinary images are linked at octal 1000.
            base=0o1000;checked=0
            for key,o in zip(selected,objects):
                bases=(0,t,d,b)
                for name,kind0,sec,value in o['symbols']:
                    if kind0==1:require(mp[name]==(base+bases[sec] if sec else 0)+value,'map member placement '+name)
                for site,s in bymember.get(key,()):
                    off=site[2];typ,target,sym,add=s['relocation']
                    value=(base+bases[target] if typ==1 else mp[o['symbols'][sym-1][0]])+add
                    require(-HALF<=value<=HALF,'relocation overflow')
                    ea=value&HALF;word=(s['raw_word']&~HALF)|ea
                    require(w[3+t+off]==word,'linked RH18 word mismatch '+str(site))
                    observed[site].add(ea);checked+=1;num+=1
                    cls='alias' if ea==s['form'][1] else 'ac' if ea<16 else 'core' if ea<0o40000 else 'outside-bank'
                    classes[cls]+=1;reltypes[typ,target]+=1;out_of_bank+=ea>=0o40000
                t+=len(o['text']);d+=len(o['data']);b+=o['bss']
            require(t==tw and d==size and b==size+bw and checked,'link coverage')
            rows.append(dict(manifest=manifest.name,image_sha256=r['image_sha256'],map_sha256=r['map_sha256'],site_instances=checked))
    require(set(observed)==set(sites),'missing G4 site witnesses')
    return observed,rows,dict(linked_site_instances=num,linked_address_classes=dict(classes),outside_bank=out_of_bank)


def cases(forms,observed,sites):
    values=(0,1,WORD,1<<35,(1<<35)-1,0o525252525252,0o252525252525,0o123456701234,HALF,0o777777000001)
    key=0
    for f in sorted(forms):
        op=int(f[0],8);ac=f[1]
        # Actual G4 addresses plus every fast AC, boundaries and core.
        actual={ea for s in sites if tuple(sites[s]['form'])==f for ea in observed[s]}
        addrs=(actual|set(range(16))|{0o20,0o77,0o377,0o1200,0o37777})-{0o1000,0o1001}
        for ea in sorted(a for a in addrs if a<0o40000):
            for i,a in enumerate(values):
                for b in (a,values[(i+3)%len(values)],values[(i+7)%len(values)]):
                    if ea==ac:b=a
                    yield key,op,ac,ea,a,b
                    key+=1


def check(rows,expected):
    remaining=dict(expected)
    for r in rows:
        k=int(r['parameter']);want=remaining.pop(k,None);got=(int(r['opcode_octal'],8),int(r['ticks']))
        require(r['form']=='relocation-v216' and r['control_transfer']=='0' and got==want,'case %d: expected %r got %r'%(k,want,got))
    require(not remaining,'missing timing samples')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','snapshot','artifact-root','work','output'):p.add_argument('--'+n,type=Path,required=True)
    args=p.parse_args();root=ROOT.parent
    prior,old=(json.loads(p.read_text()) for p in (PARENT,OLD))
    require(prior['parent_sha256']==sha(M/'PDP6-GCC-BLT-PRICE-FINAL-20261206-V214.json'),'v215 lineage')
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'v215 evidence drift '+n)
    require(sha(LEDGER)==old['manifests'][LEDGER.name],'ledger hash')
    raw=gzip.decompress(LEDGER.read_bytes());require(hashlib.sha256(raw).hexdigest()==old['emitted_uncompressed_sha256'],'ledger contents')
    emitted=json.loads(raw);del raw
    delta=source_check(root,prior,args.snapshot)
    for n,h in prior['tools_sha256'].items():require(sha(args.prefix/'bin'/n)==h,'tool drift '+n)
    lib=args.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';require(sha(lib/'cc1')==emitted['cc1_sha256'],'cc1 drift')
    arcs={}
    for n,h in prior['archive_sha256'].items():
        require(sha(lib/n)==h,'archive drift '+n);arcs[n]=O['archive'](lib/n)
    for n,h in old['timing_manifest_sha256'].items():require(sha(M/n)==h,'timing drift '+n)
    forms={tuple(r['form']):r['runtime_member_instances'] for r in emitted['forms'] if r['status']=='context-relocation'}
    require(len(forms)==32 and sum(forms.values())==611,'relocation inventory')
    g4=json.loads(G4.read_text());require(g4['g4_bounded_complete'] and g4['archive_sha256']==prior['archive_sha256'],'G4 archive binding')
    rt=M/NAMES['words'];require(sha(rt)==g4['evidence_sha256']['words']==emitted['runtime_manifest_sha256'],'runtime provenance')
    sites=site_inventory(forms,json.loads(rt.read_text()),arcs)
    observed,link_rows,stats=links(args,g4,arcs,sites)
    print('PASS',len(sites),'sites;',len(link_rows),'retained links;',stats,flush=True)
    cpu=root/'pdp6';cc=Path(shutil.which('cc')).resolve()
    inputs=[SOURCE,Path(__file__),ROOT/'tools/audit-gcc-pdp6-address-price-v209.py',ROOT/'tools/audit-gcc-pdp6-stack-price-v215.py',ROOT/'tools/audit-pdp6-gcc-price-forms-v7.py',ROOT/'tools/audit-gcc-pdp6-runtime-final-v171a.py',ROOT/'misc/compat/test-aap-price-operands-v1.c',ROOT/'misc/compat/test-aap-price-control-v1.c',MODEL,ROOT/'tools/derive-pdp6-ea-price-v1.py',ROOT/'tools/derive-pdp6-transfer-price-v1.py',cpu/'emu/apr.c',cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c']
    inputs+=sorted((cpu/'emu').glob('*.h'))+sorted((cpu/'tools').glob('*.h'))
    sources={str(n.resolve().relative_to(root)):sha(n) for n in inputs}
    model=runpy.run_path(str(MODEL));args.work.mkdir();exe,vectors,data,log=[args.work/n for n in ('probe-v216','vectors-v216.txt','samples-v216.tsv','probe-v216.log')]
    expected={};tc=Counter()
    with vectors.open('x',encoding='ascii') as out:
        for v in cases(forms,observed,sites):
            key,op,ac,ea,a,b=v;expected[key]=(op,model['word_ticks'](op,ac,a,b,[(ea,None,False)]))
            out.write('%d %03o %d %06o %012o %012o\n'%v)
            tc['alias' if ea==ac else 'ac' if ea<16 else 'core']+=1
    subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections','-I'+str(cpu/'emu'),SOURCE,cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c','-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
    with vectors.open('rb') as src,data.open('xb') as out,log.open('xb') as err:subprocess.run([exe],stdin=src,stdout=out,stderr=err,check=True,timeout=240)
    with data.open() as f:rows=list(csv.DictReader(f,delimiter='\t'))
    check(rows,expected);bad=dict(rows[0]);bad['ticks']=str(int(bad['ticks'])+1)
    controls=[('missing',rows[:-1]),('duplicate',rows+[rows[0]]),('wrong-tick',[bad]+rows[1:])]
    for name,corrupted in controls:
        try:check(corrupted,expected)
        except ValueError:pass
        else:raise ValueError('negative control accepted: '+name)
    for n,h in sources.items():require(sha(root/n)==h,'probe source drift '+n)
    require(source_check(root,prior,args.snapshot)==delta,'publication source drift')
    report=dict(schema='gcc-pdp6-relocation-price-v216',parent_sha256=sha(PARENT),ledger_sha256=sha(LEDGER),g4_sha256=sha(G4),cc1_sha256=emitted['cc1_sha256'],source_sha256=sources,host_cc_sha256=sha(cc),probe_sha256=sha(exe),vectors_sha256=sha(vectors),samples_sha256=sha(data),log_sha256=sha(log),forms=[list(f) for f in sorted(forms)],sites=[dict(archive=k[0],offset=k[1],instruction_offset=k[2],linked_addresses=sorted(observed[k]),**s) for k,s in sorted(sites.items())],links=link_rows,statistics=stats,samples=len(rows),timing_classes=dict(tc),negative_controls=[n for n,_ in controls],retained_source_drift=delta,current_das_requalified=False,scope='RH18 relocation values in retained G4 images; conditional ordinary direct word price for executive core code, one 16K core bank, fast ACs, including AC alias, no interrupts; no static price before linking',source_complete=False,deployment_ready=False)
    with args.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',len(rows),'timing/result intervals;',len(forms),'forms;',dict(tc))


if __name__=='__main__':main()
