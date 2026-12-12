#!/usr/bin/env python3
"""Bind exact static and dynamic observations to current source alternatives.

Preserve each original obligation, the exact printer operand case and
the linked result-oracle membership. An observed/encoded case is not
automatically a semantic, timing or ordered-request qualification.
"""
import argparse
import ast
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-static-replay-v458.py'))
sha,load,require,markers=(V[k] for k in ('sha','load','require','markers'))
N=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-natural-witness-v334.py'))
L=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-length-rebind-v283.py'))
ANCHORS={
 'PDP6-GCC-PHASE-G-CURRENT-EVIDENCE-20261209-V457.json':'65f46933251d3bd965f43c499a1117f846dc8793d7d4033dffd4fd8b524571ce',
 'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json':'b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042',
 'PDP6-GCC-PHASE-G-WIDE-COEFFICIENT-20261209-V443.json':'c6b4ee3fd0fb001e1344bbbe8a2f0b4d68ccdd6e086e02d5d5506b5c3b362bd7',
 'PDP6-GCC-PHASE-G-STATIC-20261208-V334.json':'49d7eaa72011fd8f1144a2745a8f5f06b8eeded7e60ebaf1231bc82b0cd020a5',
 'PDP6-GCC-CONTEXT-REBIND-20261208-V309.json':'c232c80a72d7d97d32d4be7ea49977e3da91e7d8a2bc3e78d53429b9e91210fd',
 'PDP6-GCC-DYNAMIC-REBIND-20261207-V297.json':'7fab1666ec0d228730b97837ab5f9c74f4be9d41426035b6f58ab981dbbd4994',
 'PDP6-GCC-DYNAMIC-LENGTH-STACK-20261207-V298.json':'647322e0c0c8192952b840775f9d9485c1f9d899158836903384f99ee38385ac',
}
SCRIPTS={
 'static-v458':'audit-gcc-pdp6-static-replay-v458.py',
 'dynamic-v459':'audit-gcc-pdp6-dynamic-replay-v459.py',
 'integer-v460':'audit-gcc-pdp6-integer-rebind-v460.py',
 'guests-v461':'audit-gcc-pdp6-dynamic-guests-v461.py',
 'byte-v462':'test-gcc-pdp6-byte-context-v462.py',
}
def checked(p,h):
    require(sha(p)==h,'artifact '+str(p));return load(p)
def files(d,r,mapping):
    for f,k in mapping.items():require(sha(d/f)==r[k],'artifact '+str(d/f))
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    arg=ap.parse_args();p=arg.prefix.resolve();w=arg.work.resolve()
    ev,sys,cand,old,ctx,h297,h298=[checked(M/n,h) for n,h in ANCHORS.items()]
    cc=p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';ccsha=sys['compiler_sha256']
    def bind():
        require(sha(cc)==ccsha,'compiler')
        for k,h in sys['files'].items():require(sha(p/k)==h,'installed '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
    bind()
    cw=Path(cand['work'])
    a=checked(cw/'acceptance-v456.json',ev['reports']['acceptance-v456']['sha256'])
    inv=checked(cw/'inventory-v439.json',a['inventory_sha256'])
    defs={r['id']:r for r in inv['definitions']}
    gen={g['code']:(r,g) for r in defs.values() for g in r.get('generated',[])}
    names=defaultdict(list)
    for code,(r,g) in gen.items():
        if g['role']=='insn':names[g['name']].append(g)
    require(len(defs)==630 and len(gen)==625,'source extent')
    for f,h in inv['source_sha256'].items():require(sha(cw/'source-v429'/f)==h,'source '+f)
    for f,h in cand['generated_sha256'].items():require(sha(cw/'build-v429/gcc'/f)==h,'generated '+f)
    reports={n:load(w/(n+'.json')) for n in SCRIPTS}
    hashes={n:sha(w/(n+'.json')) for n in reports}
    for n,r in reports.items():
        require(r['script_sha256']==sha(ROOT/'tools'/SCRIPTS[n]),'script '+n)
        if n!='static-v458':require(r.get('compiler_sha256',r.get('cc1_sha256'))==ccsha,'compiler '+n)
    st,dy,it,gu,by=[reports[n] for n in SCRIPTS]
    require(st['tool_sha256'][str(cc)]==ccsha and st['counts']=={'PASS_EXACT':82,'FAIL':4},'static result')
    require(dy['counts']=={'PASS':48} and dy['cases']==5104 and dy['rejects']==80,'dynamic result')
    require(it['accepted']==540 and it['rejected']==24,'integer result')
    require(gu['replay_sha256']==by['replay_sha256']==hashes['dynamic-v459'],'current guest binding')
    require(by['counts']=={'PASS':144} and by['positive_contexts']==696 and by['positive_checks']==13056,'byte result')
    # Bind all frozen static inputs through v334, including the control
    # script remaps, and verify exact current logs/printer/objects.
    op={(r['domain'],r['family'],r['profile']):r for r in old['static_joins']['probe_inputs']}
    base=Path(ctx['private_work']);refs={}
    for domain,report,folder in (('strict','strict-v309.json','strict-v309'),('tail','tail-v309.json','tail-v309'),('focused','focused-r2-v309.json','focused-v309')):
        hist=checked(base/report,ctx['reports'][report])
        for r in hist.get('rows',hist.get('profiles',[])):
            refs[domain,r['family'],r['profile']]=(r,base/folder/r['family']/r['profile'])
    require(len(op)==len(refs)==86,'static domain')
    integers={r['profile']:r for r in it['rows']}
    seen=defaultdict(Counter);static_profiles=[];forced=0
    for r in st['rows']:
        key=tuple(r[k] for k in ('domain','family','profile'));domain,family,profile=key
        hist,s=refs[key];prior=op[key]
        d=w/'static-v458'/domain/family/profile
        script=next(f for f in ('probe.gdb','printer.gdb') if (d/f).exists())
        require(sha(d/script)==prior['probe_sha256']==sha(s/script),'frozen probe')
        require(sha(d/'seed.c')==prior['seed_sha256']==sha(s/'seed.c'),'frozen seed')
        tag=':'.join(key)
        if family=='semantic-integer':
            require(r['status']=='FAIL' and "187, -1)" in (d/'gdb.log').read_text(),'expected old DIV failure')
            z=integers[profile];q=w/'integer-v460'/profile
            files(q,z,{'probe.gdb':'script_sha256','seed.s':'seed_sha256','gdb.log':'log_sha256','printer.s':'printer_sha256','probe.dobj':'object_sha256'})
            require(z['original_script_sha256']==prior['probe_sha256'],'integer original probe')
            for case in z['accepted']:seen[case['code'],case['alternative']][tag]+=1
            static_profiles.append(dict(domain=domain,family=family,profile=profile,status='DIV_RETIREMENT_REBOUND',accepted=len(z['accepted']),rejected=z['rejected']))
            continue
        require(r['status']=='PASS_EXACT' and r['markers_identical'] and r['seed_identical'],'static profile')
        files(d,r,{script:'script_sha256','seed.c':'seed_source_sha256','seed.s':'seed_sha256','gdb.log':'log_sha256'})
        require(sha(s/'gdb.log')==hist['log_sha256'] and markers(s/'gdb.log')==markers(d/'gdb.log'),'static markers')
        if domain=='focused':
            require(not r['sequence_deltas'],'sequence delta')
            for f,h in r['sequence_sha256'].items():require(sha(d/f)==sha(s/f)==h,'focused sequence')
            for l in markers(d/'gdb.log'):
                if l.startswith('CASE '):
                    i,c,alt=map(int,l.split()[1:]);seen[c,alt][tag]+=1
        else:
            require(sha(d/'printer.s')==r['printer_sha256']==hist['printer_sha256'],'printer')
            if 'object_sha256' in r:require(sha(d/'probe.dobj')==r['object_sha256']==hist['object_sha256'],'object')
            for l in markers(d/'gdb.log'):
                z=l.split()
                if z[0] not in ('CASE','PRINT'):continue
                if domain=='strict' and family=='semantic-xor':
                    if int(z[4])!=1:continue
                    code,alt=int(z[3]),0
                elif domain=='strict' and family=='semantic-constraints':
                    if int(z[3])!=1 or int(z[2])<0 or int(z[4])<0:continue
                    code,alt=int(z[2]),int(z[4])
                elif domain=='tail' and family=='carry':
                    if int(z[3])==0:continue
                    code,alt=int(z[2]),int(z[4])
                else:code,alt=int(z[2]),int(z[3])
                if code in (168,169,170,171):
                    require(domain=='strict' and family=='special' and gen[code][0]['guard']=='0','retired guard')
                    forced+=1;continue
                seen[code,alt][tag]+=1
        static_profiles.append(dict(domain=domain,family=family,profile=profile,status='EXACT',cases=r['cases'],rejected=r['rejected']))
    require(forced==556,'forced retired count')
    # Natural-only alternatives must have actual current final evidence,
    # not just the old path classification.
    nat=checked(cw/'producer-v448.json',ev['reports']['producer-v448']['sha256'])
    for r in nat['rows']:
        for k,n in r['annotation_counts']:seen[tuple(k[:2])]['natural:'+r['cell']]+=n
    cor=checked(cw/'corpus-v432.json',cand['reports']['corpus']['sha256'])
    low=0
    for r in cor['rows']:
        if r['domain']!='lowering':continue
        f=cw/'corpus-v432/audit/lowering'/r['cell']/'system.s'
        require(sha(f)==r['assembly_sha256']['system'],'lowering assembly')
        obs,unknown=N['observations'](f,names);require(not unknown,'unresolved annotation')
        for k,n in obs.items():seen[k]['lowering:'+r['cell']]+=n;low+=n
    require(low==39761,'lowering annotations')
    previous={r['id']:r for r in old['static_joins']['static_paths']}
    states=Counter()
    for r in a['static_paths']:
        q=previous[r['original_id']];code=r['code'];d,g=gen[code]
        require(d['id']==r['definition'] and d['sha256']==r['definition_sha256'],'current definition')
        alt=r['current_alternative'] or 0
        if not r['current_id']:state='retired_DIV_negative'
        elif q['observation_disposition']=='retired_guard':
            require(d['guard']=='0','guard');state='retired_guard'
        elif q['observation_disposition']=='source_disposition':state='source_disposition'
        elif seen[code,alt]:state='bounded_current_observation'
        else:state='missing'
        # Record compact counts with exact profile/case-level artifacts
        # retained in the reports, rather than copying all natural logs.
        obs=seen[code,alt] if state=='bounded_current_observation' else {}
        r['current_static_disposition']=state
        r['current_static_observations']=dict(Counter({k:sum(n for s,n in obs.items() if s.startswith(k+':')) for k in ('strict','tail','focused','natural','lowering')}))
        states[state]+=1
    require(states=={'bounded_current_observation':440,'retired_guard':4,'source_disposition':5,'retired_DIV_negative':1},'static disposition '+str(states))
    # Bind individual guest contexts to the actual case index; old
    # report fields alone cannot establish that a new sequence executed.
    guestrefs=defaultdict(list)
    specs=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-dynamic-guests-v336.py'))['SPECS']
    oldgu={}
    for name,ver,family in specs:
        parent=h297 if ver==297 else h298
        f=Path(parent['private_work'])/name
        h=checked(f,parent['reports'][name])
        for r in h.get('guests',h.get('rows')):
            oldgu[name,r['cell']]=(r,f.with_suffix('')/r['cell'],family)
    require(len(gu['rows'])==len(oldgu)==68,'guest extent')
    for r in gu['rows']:
        z,prior,family=oldgu[r['report'],r['cell']]
        d=w/'guests-v461'/r['report'].removesuffix('.json')/r['cell']
        require(sha(d/'oracle.s')==z['source_sha256'],'regenerated source')
        files(d,r,{'guest.dxr':'image_sha256','guest.map':'map_sha256'})
        for i,h in enumerate(r['objects']):require(sha(d/('%d.dobj'%i))==h,'guest object')
        files(prior,r,{'aap.log':'aap_log_sha256','simh.log':'simh_log_sha256'})
        if family=='signed-storehi-length-v275-v297':indices=[z['row']]
        elif family=='stack':
            cases=checked(Path(h298['private_work'])/'stack-r2-v298.json',h298['reports']['stack-r2-v298.json'])['rows']
            indices=[i for i,c in enumerate(cases) if c['code']==z['code'] and c['a']==z['ac']]
        else:indices=z['indices']
        for i in indices:guestrefs[family,z['profile'],i].append(dict(report='guests-v461',cell=r['cell'],negative=z['negative']))
    for r in by['rows']:
        require(r['status']=='PASS','byte guest')
        d=w/'byte-v462'/r['cell']
        files(d,r,{'oracle.s':'source_sha256','guest.dxr':'image_sha256','guest.map':'map_sha256','aap.log':'aap_log_sha256','simh.log':'simh_log_sha256'})
        for i,h in enumerate(r['objects']):require(sha(d/('%d.dobj'%i))==h,'byte object')
        for i in r['indices']:guestrefs['byte-memory-length-v277-v297',r['profile'],i].append(dict(report='byte-v462',cell=r['cell'],negative=r['negative']))
    contexts=[];dynamic_seen=Counter();dyn_guests=Counter()
    for r in dy['rows']:
        fam,profile=r['family'],r['profile'];d=w/'dynamic-v459'/fam/profile
        files(d,r,{'probe.gdb':'script_sha256','seed.s':'seed_sha256','gdb.log':'log_sha256'})
        log=(d/'gdb.log').read_text().splitlines();cases=[l for l in log if l.startswith(('CASE ','REJECT '))]
        require(len(cases)==r['cases']+r['rejected'],'context extent')
        if fam=='extension':
            for l in cases:
                _,name,context,c,actual,second,expected=l.split();c=int(c)
                require(actual==expected and (context!='chain' or second=='1'),'extension oracle')
                contexts.append(dict(family=fam,profile=profile,operation=name,context=context,code=c,definition=gen[c][0]['id'],definition_sha256=gen[c][0]['sha256'],elided=int(actual),second_elided=int(second),status='ELISION_OBSERVED'))
            continue
        s=(d/'probe.gdb').read_text()
        line=next(l for l in s.splitlines() if l.startswith('for i,c in enumerate('))
        operands=ast.literal_eval(line[len('for i,c in enumerate('):-2])
        require(len(operands)==len(cases),'operand extent')
        for l in cases:
            z=l.split();i=int(z[1]);operand=operands[i]
            if z[0]=='REJECT':
                contexts.append(dict(family=fam,profile=profile,index=i,operand=operand,recognizer=int(z[2]),status='REJECTED'))
                continue
            c,alt,length=map(int,z[2:]);df,g=gen[c];require(g['role']=='insn' and 0<=alt<max(1,g['alternatives']),'alternative')
            f=d/('seq-%03d.s'%i);require(sha(f)==r['sequence_sha256'][f.name],'sequence')
            inst=L['instructions'](f.read_bytes());require(len(inst)==length,'inline length')
            guests=guestrefs[fam,profile,i]
            contexts.append(dict(family=fam,profile=profile,index=i,operand=operand,code=c,alternative=alt,definition=df['id'],definition_sha256=df['sha256'],inline_words=length,sequence_sha256=sha(f),instructions=inst,guests=guests,status='PRINTER_OBSERVED'))
            dynamic_seen[c,alt]+=1
            if any(not x['negative'] for x in guests):dyn_guests[c,alt]+=1
    counts=Counter(r['status'] for r in contexts)
    require(counts=={'PRINTER_OBSERVED':4432,'ELISION_OBSERVED':672,'REJECTED':80},'context totals')
    require(len(dynamic_seen)==34,'dynamic alternatives')
    require(sum(bool(r.get('guests')) for r in contexts if r['family']=='byte-memory-length-v277-v297' and r['status']=='PRINTER_OBSERVED')==696,'byte guest domain')
    for r in a['rows']:
        if r['group']=='dynamic':
            codes=set(r['current_codes'])
            r['current_strict_contexts']=sum(n for (c,alt),n in dynamic_seen.items() if c in codes)
            r['current_guest_contexts']=sum(n for (c,alt),n in dyn_guests.items() if c in codes)
    require(len(a['rows'])==508 and all(not r['qualification_complete'] for r in a['rows']),'obligation extent')
    a.update(schema='gcc-pdp6-context-joins-v463',current_context_reports=hashes,static_context_dispositions=dict(states),static_context_profiles=static_profiles,dynamic_context_counts=dict(counts),dynamic_context_alternatives=len(dynamic_seen),dynamic_guest_contexts=sum(dyn_guests.values()),context_rows=contexts,full_context_complete=False,release_ready=False)
    bind()
    with arg.output.open('x') as f:json.dump(a,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS static',dict(states),'dynamic',dict(counts),'guest contexts',sum(dyn_guests.values()),flush=True)
if __name__=='__main__':main()
