#!/usr/bin/env python3
"""Verify two independent v169 executions, retaining raw diagnostic hashes."""
import argparse
import json
from pathlib import Path
import re
import runpy

ROOT=Path(__file__).resolve().parents[1]
T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-remaining-v169.py'))
sha,require,O=T['sha'],T['require'],T['O']


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','prefix','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    root,prefix,w=(x.resolve() for x in (a.git_root,a.prefix,a.work))
    paths=[w/'remaining-v169.json',w/'remaining-repeat-v169.json']
    first,second=[json.loads(f.read_text()) for f in paths]
    require({k:v for k,v in first.items() if k!='rows'}==
            {k:v for k,v in second.items() if k!='rows'},'report drift')
    require(first['prior_sha256']==sha(T['PRIOR']) and
            first['tool_sha256']==sha(ROOT/'tools/test-gcc-pdp6-runtime-remaining-v169.py'),
            'report ancestry')
    for k,h in first['source_sha256'].items():require(sha(root/k)==h,'source drift '+k)
    for k,h in first['tools_sha256'].items():require(sha(prefix/'bin'/k)==h,'tool drift '+k)
    prior=json.loads(T['PRIOR'].read_text())
    build=json.loads(T['T']['BUILD'].read_text())
    lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    arcs={};members={};jobs=[];static=[];tables={}
    for key,v in build['archives'].items():
        require(sha(lib/key)==v['sha256'],'archive drift '+key)
        if not key.endswith('libgcc.a'):continue
        arcs[key]=O['archive'](lib/key)
        for m in v['members']:members[key,m['offset']]=m
        T['R']['classify_compatibility'](arcs[key])
        tables[key]=T['R']['table_cases'](arcs[key])
    for bits in (71,72):
        for arch in ('base','pdp6'):
            key=('pdp6/' if arch=='pdp6' else '')+('raw72/' if bits==72 else '')+'libgcc.a'
            for name in T['STATIC']:
                off=arcs[key]['index'][name]
                static.append(dict(archive=key,offset=off,symbol=name,
                    member_sha256=members[key,off]['object_sha256'],
                    contract=('excluded-extended' if name.startswith('%BADX') else
                              'unused-division-stub' if name=='__udiv_w_sdiv' else
                              'data-validated')))
            jobs.extend((bits,arch,key,tag,name,args) for tag,name,args in
                        [('tables','',()),('compat','',()),('noop','__main',())])
            jobs.extend((bits,arch,key,'trap-%02d'%i,n,args)
                        for i,(n,args) in enumerate(T['traps'](bits)))
    require(static==first['static'],'static classification')
    require(len(jobs)==len(first['rows'])==len(second['rows'])==80,'domain')
    evidence=[];different=[]
    for job,x,y in zip(jobs,first['rows'],second['rows']):
        bits,arch,key,tag,name,args=job
        require({k:v for k,v in x.items() if k!='simh_sha256'}==
                {k:v for k,v in y.items() if k!='simh_sha256'},'execution identity')
        require((x['bits'],x['arch'],x['archive'],x['tag'])==(bits,arch,key,tag),'case identity')
        terminal=tag.startswith('trap-')
        require(x['terminal']==terminal,'terminal domain')
        if tag=='tables':
            names=T['TABLES'];text=T['R']['table_asm'](tables[key]);vectors=len(tables[key])
        elif tag=='compat':
            names=('__gcc_bcmp','__clear_cache');text=None;vectors=1
        elif tag=='noop':
            names=('__main',);text=T['T']['V']['assembly']('__main',[
                ((0o123456,0o654321),(0o123456,0o654321))]);vectors=1
        else:
            names=tuple(dict.fromkeys((name,'abort')));text=T['terminal_asm'](name,args);vectors=1
        entries=[]
        for n in names:
            off=arcs[key]['index'][n]
            entries.append(dict(symbol=n,offset=off,member_sha256=members[key,off]['object_sha256']))
        require(x['entries']==entries and x['vectors']==vectors,'provider/vector identity')
        logs=[]
        for sub,r in (('check-v169',x),('check-repeat-v169',y)):
            d=w/sub/('%d-%s-%s'%(bits,arch,tag));crt=w/sub/'crt.dobj'
            require(sha(crt)==first['crt_sha256'],'CRT')
            if text is not None:require((d/'oracle.s').read_text()==text,'oracle text')
            else:require((d/'oracle.c').read_text()==
                  (ROOT/'misc/compat/gcc-pdp6-runtime-helpers-v32.c').read_text()+
                  '\nvolatile unsigned fail_id;\n','C oracle text')
            for n,k in (('oracle.s','input_sha256'),('oracle.dobj','object_sha256'),
                        ('guest.dxr','image_sha256'),('guest.map','map_sha256')):
                require(sha(d/n)==r[k],'artifact drift '+n)
            selected,addr,image=T['verify'](d,[crt,d/'oracle.dobj'],{key:arcs[key]})
            require([list(t) for t in selected]==r['selected'] and
                    all((key,e['offset']) in selected for e in entries),'selected identity')
            if terminal:
                halts={0o1000+i for i,v in enumerate(image) if v>>23==0o254*16+4}
                require(len(halts)==2 and addr['abort'] in halts,'abort halt identity')
            ver='v169' if terminal else 'v103';want=int(terminal)
            aap=d/('aap-'+ver+'.log');simh=d/('simh-'+ver+'.log')
            require(sha(aap)==r['aap_sha256'] and sha(simh)==r['simh_sha256'],'raw evidence drift')
            al=aap.read_text().splitlines();sl=simh.read_text()
            require(bool(re.fullmatch(r'P10RUN_STOP_V1 HALT [0-7]{6} [1-9][0-9]*',al[0])),'AAP stop')
            require('HALT instruction, PC: 000000' in sl,'SIMH stop')
            for i,n in enumerate(('__test_exit','fail_id')):
                require(al[i+1]=='P10RUN_WORD_V1 %d %06o %012o'%(i,addr[n],want) and
                    bool(re.search(r'^CHECK '+n+r'\s*\n0*%o:\s+%012o\s*$'%(addr[n],want),sl,re.M)),
                    'guest result')
            logs.append(sl)
        # Compare all diagnostic lines except the disassembly of AC0
        # printed by SIMH at the already-verified post-HALT PC.
        norm=lambda s:re.sub(r'(?m)^HALT instruction, PC: 000000 \([^\n]*\)$',
                              'HALT instruction, PC: 000000',s)
        require(norm(logs[0])==norm(logs[1]),'unexpected SIMH diagnostic drift')
        if logs[0]!=logs[1]:different.append([key,tag])
        evidence.append(dict(archive=key,tag=tag,image_sha256=x['image_sha256'],
            aap_sha256=x['aap_sha256'],simh_sha256=[x['simh_sha256'],y['simh_sha256']]))
    coverage=[]
    for old in prior['coverage']:
        key,off=old['archive'],old['offset']
        tested={e['symbol'] for r in first['rows'] if r['archive']==key
                for e in r['entries'] if e['offset']==off}
        classified={r['symbol']:r['contract'] for r in static
                    if r['archive']==key and r['offset']==off}
        remaining=set(old['remaining_exports'])-tested-set(classified)
        coverage.append(dict(old,remaining_exports=sorted(remaining),
            v169_tested_exports=sorted(tested),v169_classified_exports=classified))
    require(coverage==first['coverage'],'coverage drift')
    require(all(not c['remaining_exports'] for c in coverage if c['archive'].endswith('libgcc.a')),
            'libgcc coverage')
    guest=[c for c in coverage if c['direct_integer_exports'] or c['direct_float_exports'] or c['v169_tested_exports']]
    stat=[c for c in coverage if c['v169_classified_exports']]
    rest=[c for c in coverage if c['remaining_exports']]
    def counts(rows):return [len(rows),len({c['object_sha256'] for c in rows})]
    require(counts(guest)==[195,108] and counts(stat)==[28,14] and counts(rest)==[40,28],
            'cumulative counts')
    report=dict(schema='gcc-pdp6-runtime-remaining-rebase-v169',
        prior_sha256=sha(T['PRIOR']),replay_sha256=[sha(f) for f in paths],
        tool_sha256=sha(Path(__file__)),source_sha256=first['source_sha256'],
        tools_sha256=first['tools_sha256'],coverage=coverage,evidence=evidence,
        simh_diagnostic_differences=different,guest_instances=195,guest_objects=108,
        static_instances=28,static_objects=14,remaining_instances=40,remaining_objects=28,
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('160 complete retained link replays, 320 guest executions checked')
    print('SIMH post-HALT disassembly differences:',different)
    print('220 libgcc instances accounted for; 40 optional members remain')


if __name__=='__main__':main()
