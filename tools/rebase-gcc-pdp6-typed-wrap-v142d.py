#!/usr/bin/env python3
"""Bind typed local pointer repair to the previous G2.3 ledger and replay."""
import argparse
import copy
import hashlib
import itertools
import json
from pathlib import Path
import runpy
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
C = 'gcc/config/pdp10/pdp10.c'
MD = 'gcc/config/pdp10/pdp10.md'
ADDED = 'define_insn:pdp10_local_hrri_v142'
RENAMED = {'define_peephole2:405df17d6cd5e96d',
           'define_peephole2:db281cc6d0c9f12b'}
helpers = runpy.run_path(str(HERE/'rebase-gcc-pdp6-pop-v131.py'))
normalize, body = helpers['normalize'], helpers['body']


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def domain(old, new):
    before, after = ({r['id']: r for r in d['definitions']} for d in (old,new))
    require(len(before)==567 and len(after)==568 and set(after)-set(before)=={ADDED}
            and set(before)<=set(after), 'MD identity drift')
    for k,r in before.items():
        a,b = normalize(r),normalize(after[k])
        if k in RENAMED:
            require(b['generated'][0]['name']=='pdp10_local_hrri_v142+ordinal',
                    'unexpected generator name')
            b['generated'][0]['name']=a['generated'][0]['name']
        require(a==b,'changed surviving definition '+k)
    r=after[ADDED]
    require(r['classification']=='candidate' and r['action']=='"hrri %0,%2(%1)"'
            and r['alternatives'][0]['constraints']=={'0':'+r','1':'x','2':'I'}
            and r['guard']=="!TARGET_EXTENDED && pdp10_const_ok_for_letter_p (INTVAL (operands[2]), 'I')"
            and r['generated'][0]['code']==433,'invalid new HRRI')
    require(old['actual_cc1_states']==new['actual_cc1_states']
            and len(new['actual_cc1_states'])==64,'profile drift')
    return before,after


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','old-prefix','prefix','old-build-gcc','build-gcc',
              'old-source','old-md','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    gcc=a.git_root/'pdp10-gcc'; w=a.work
    paths=[ROOT/'manifests'/n for n in (
        'PDP6-GCC-MD-INVENTORY-20261205-V141A.json',
        'PDP6-GCC-ADJBP-COUNT-REBASE-20261205-V141A.json')]
    old,parent=[json.loads(f.read_text()) for f in paths]
    ip=w/'md-inventory-v142d.json'
    tp=w/'full-v142d/results-v142b.json'
    cp=w/'construct-v142d/results-v142c.json'
    new,test,construct=[json.loads(f.read_text()) for f in (ip,tp,cp)]
    require(sha(paths[0])==parent['refreshed_md_sha256'],'stale parent')
    before,after=domain(old,new)
    require(set(old['source_sha256'])==set(new['source_sha256']) and
            {k for k in old['source_sha256'] if old['source_sha256'][k]!=new['source_sha256'][k]}=={C,MD},'source drift')
    for k,h in parent['source_sha256'].items():
        if k not in (C,MD):require(sha(gcc/k)==h,'unreviewed source '+k)
    for k,h in new['source_sha256'].items():require(sha(gcc/k)==h,'stale source '+k)
    require(sha(a.old_source)==old['source_sha256'][C] and
            sha(a.old_md)==old['source_sha256'][MD],'old source mismatch')
    require((gcc/MD).read_text().startswith(a.old_md.read_text()),'MD not append-only')
    cc=lambda prefix: prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    h=sha(cc(a.prefix))
    require(h==new['cc1_sha256']==test['cc1_sha256']==sha(a.build_gcc/'cc1'),'new compiler mismatch')
    require(sha(cc(a.old_prefix))==old['cc1_sha256']==test['old_cc1_sha256']==sha(a.old_build_gcc/'cc1'),'old compiler mismatch')
    generated={}
    for gen,name in (('genemit','insn-emit.c'),('genrecog','insn-recog.c'),
                     ('genoutput','insn-output.c'),('gencodes','insn-codes.h'),
                     ('genpeep','insn-peep.c'),('genopinit','insn-opinit.c')):
        require(sha(a.old_build_gcc/name)==parent['generated'][name],'old generator drift '+name)
        data=(a.build_gcc/name).read_bytes()
        require(subprocess.check_output([a.build_gcc/gen,'pdp10.md'],cwd=(gcc/MD).parent)==data,'generator replay '+name)
        generated[name]=sha(a.build_gcc/name)
    out=[(b/'insn-output.c').read_text() for b in (a.old_build_gcc,a.build_gcc)]
    emit=[(b/'insn-emit.c').read_text() for b in (a.old_build_gcc,a.build_gcc)]
    codes=[]; outputs=lowerings=0; static=dynamic=0; roots=[]
    for k,r in after.items():
        for g in r.get('generated',[]):
            fmt,role=g['output_format'],g['role']
            if k!=ADDED:
                f=next(x for x in before[k]['generated'] if x['role']==role)
                i,j=f['code'],g['code']
                require(j==i+(i>=433),'unexpected code shift '+k)
                codes.append([k,role,i,j])
                if fmt==3:
                    require(body(out[0],'output_'+str(i))==body(out[1],'output_'+str(j)),'output drift '+k)
                    outputs+=1
                elif fmt==0:
                    stem='gen_split_' if role=='split' else 'gen_peephole2_'
                    names=['gen_'+r['name']]*2 if role=='define_expand' else [stem+str(i),stem+str(j)]
                    require(body(emit[0],names[0])==body(emit[1],names[1]),'lowering drift '+k)
                    lowerings+=1
            if r['classification']!='candidate':continue
            if fmt in (1,2):static+=len(r['alternatives'])
            elif fmt==3:dynamic+=len(r['alternatives'])
            elif fmt==0:roots.append(k+('/split' if role=='split' else ''))
    require((len(codes),outputs,lowerings,static,dynamic,len(roots))==(562,132,123,388,189,104),'coverage counts')
    require(set(roots)==set(parent['reviewed_lowering_roots']),'lowering root drift')
    require(test['tool_sha256']==sha(HERE/'test-gcc-pdp6-typed-wrap-v142b.py') and not test['quick'],'replay script drift')
    reg=ROOT/'tests/semantic/regression'
    require(test['probe_sha256']==sha(reg/'gcc-pdp6-typed-wrap-v142b.c'),'probe drift')
    for k,v in test['fixture_sha256'].items():require(sha(reg/k)==v,'fixture drift')
    for k,v in test['support_sha256'].items():require(sha(ROOT/'support'/k)==v,'support drift')
    for k,v in test['tools_sha256'].items():require(sha(a.prefix/'bin'/k)==v,'tool drift '+k)
    rows=test['results']
    require(len(rows)==13 and all(r['status']=='PASS' for r in rows),'synthetic replay incomplete')
    require({(r['arch'],r['bits'],r['opt']) for r in rows if r['mode']=='new'}==
            set(itertools.product(('base','pdp6'),(71,72),('O0','O2','Os'))),'profile matrix drift')
    for r in rows:
        sh=test['shards'][r['mode']]
        require(r['checks']==[dict(shard=i,emulator=e,cases=len(s['cases'])) for i,s in enumerate(sh) for e in ('aap','simh')],'shard replay incomplete')
    require(sum(len(s['cases']) for s in test['shards']['new'])==4869 and
            sum(len(s['cases']) for s in test['shards']['old'])==5,'case count drift')
    cr=test['c_results']
    require(len(cr)==72 and all(r['status']=='PASS' and r['checks']==['aap','simh'] for r in cr),'C replay incomplete')
    require({(r['fixture'],r['arch'],r['bits'],r['opt']) for r in cr}==
            set(itertools.product(test['fixture_sha256'],('base','pdp6'),(71,72),('O0','O2','Os'))),'C matrix drift')
    require(construct['tool_sha256']==sha(HERE/'test-gcc-pdp6-typed-wrap-construct-v142c.py'),'constructor script drift')
    cs=construct['profiles']
    require(len(cs)==5 and cs[0]['cc1_sha256']==old['cc1_sha256'] and len(cs[0]['checks'])==3 and not any(cs[0]['checks'].values()),'old constructor controls')
    require(all(r['cc1_sha256']==h and len(r['checks'])==588 and all(r['checks'].values()) for r in cs[1:]),'constructor replay incomplete')
    arc=runpy.run_path(str(HERE/'audit-pdp6-gcc-price-forms-v7.py'))['archive']
    base=lambda prefix:prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    archives={str(f.relative_to(base(a.prefix))):sha(f) for f in base(a.prefix).rglob('*.a')}
    require(set(archives)==set(parent['archives']) and len(archives)==20,'archive domain drift')
    changed={}
    for k,v in archives.items():
        f=base(a.old_prefix)/k; g=base(a.prefix)/k
        require(sha(f)==parent['archives'][k],'old archive drift '+k)
        if v==parent['archives'][k]:continue
        x,y=arc(f),arc(g)
        require(set(x['index'])==set(y['index']) and len(x['members'])==len(y['members']),'archive exports drift '+k)
        size=lambda d:sum(len(o['text'])+len(o['data'])+o['bss'] for o in d['members'].values())
        changed[k]=[size(x),size(y)]
    require(set(changed)=={p+'freestanding/'+n for p in ('','raw72/') for n in
            ('libp10heap-arena-v1.a','libp10stdio-v1.a','libp10stdio-v2.a','libp10stdio-v3.a')},'unexpected archive changes')
    evidence={}
    for arch in ('base','pdp6'):
        f=w/('archives-'+arch+'-v142d.log'); t=f.read_text()
        require(t.splitlines()[-1]=='40/40 archive configurations PASS (both); 20 negative links rejected','archive replay incomplete')
        for k in changed:require(archives[k] in t,'archive hash missing '+k)
        evidence[f.name]=sha(f)
    for ver,kind,n,script,fixture in (
        ('127','constant',1629,'test-gcc-pdp6-adjbp-v127.py','pdp10-byte-pointer-torture-v1.c'),
        ('128','dynamic',3407,'test-gcc-pdp6-dynamic-adjbp-v128.py','gcc-packed-logical-adjbp-signed-v128.c')):
        f=w/('raw-'+kind+'-v142d')/('results-v'+ver+'.json')
        d=json.loads(f.read_text())
        require(d['cc1_sha256']==h and d['generated_output_sha256']==generated['insn-output.c'] and
                d['test_sha256']==sha(HERE/script) and d['fixture_sha256']==sha(reg/fixture) and
                d['template_cases']==n and len(d['results'])==14 and all(r['status']=='PASS' for r in d['results']),'raw replay incomplete '+kind)
        evidence['raw-'+kind]=sha(f)
    negatives={}
    for key in ('missing-definition','bad-index','profile'):
        bad=copy.deepcopy(new)
        if key=='missing-definition':bad['definitions'].pop()
        elif key=='bad-index':bad['definitions'][-1]['alternatives'][0]['constraints']['1']='r'
        else:bad['actual_cc1_states'].pop(next(iter(bad['actual_cc1_states'])))
        try:domain(old,bad)
        except ValueError as ex:negatives[key]=str(ex)
        else:raise ValueError('accepted negative '+key)
    result=dict(schema='gcc-pdp6-typed-wrap-rebase-v142d',parents={f.name:sha(f) for f in paths},
        cc1_sha256=h,refreshed_md_sha256=sha(ip),test_result_sha256=sha(tp),construct_result_sha256=sha(cp),
        tool_sha256=sha(Path(__file__)),source_sha256=dict(parent['source_sha256'],**{C:sha(gcc/C),MD:sha(gcc/MD)}),
        generated=generated,generated_emit_sha256=generated['insn-emit.c'],generated_recog_sha256=generated['insn-recog.c'],
        generated_output_sha256=generated['insn-output.c'],generated_codes_sha256=generated['insn-codes.h'],
        unchanged_definitions=567,unchanged_generated_rows=562,added_definition=ADDED,code_map=codes,
        profile_states=64,static_paths=static,dynamic_paths=dynamic,reviewed_output_paths=static+dynamic,
        reviewed_lowering_roots=roots,remaining_lowering_roots=[],archives=archives,changed_archive_resident_words=changed,
        archive_tool_sha256=hashlib.sha256(subprocess.check_output(
            ['git','-C',str(ROOT),'cat-file','blob',
             '54b221bc85df807c121c585cea1e626d4086aacb'])).hexdigest(),replay_evidence=evidence,
        synthetic_checks=116856,old_mismatch_checks=10,constructor_checks=2352,guest_checks=144,
        identical_c_cells=sum(r['identical'] for r in cr),negative_controls=negatives,
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('568 definitions; 563 generated rows; 577 paths; 104 roots; 20 archives; 116856 repaired synthetic checks; 144 C checks')


if __name__=='__main__':main()
