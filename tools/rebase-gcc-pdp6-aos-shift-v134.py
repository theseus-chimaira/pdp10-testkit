#!/usr/bin/env python3
"""Reconcile the ten changed MD definitions with the v133 inventory."""
import argparse
import json
from pathlib import Path
import runpy
import subprocess

HERE=Path(__file__).resolve().parent
R=runpy.run_path(str(HERE/'rebase-gcc-pdp6-pop-v131.py'))
sha,require=R['sha'],R['require']
CHANGED={227,491,553,554,555,556,557,558,559,560}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('git-root','old-build-gcc','build-gcc','md-inventory','test-result','output'):
        p.add_argument('--'+arg,type=Path,required=True)
    a=p.parse_args();gcc=a.git_root/'pdp10-gcc';m=HERE.parent/'manifests';old=a.old_build_gcc;new=a.build_gcc
    paths=[m/n for n in ('PDP6-GCC-MD-INVENTORY-20261204-V133.json','PDP6-GCC-REPACK-REBASE-20261204-V133.json')]
    md,parent=[json.loads(f.read_text()) for f in paths];latest=json.loads(a.md_inventory.read_text());test=json.loads(a.test_result.read_text())
    require(sha(paths[0].read_bytes())==parent['refreshed_md_sha256'],'stale MD parent')
    require(md['actual_cc1_states']==latest['actual_cc1_states'] and len(latest['actual_cc1_states'])==64,'profile drift')
    require({k for k,h in md['source_sha256'].items() if latest['source_sha256'][k]!=h}=={'gcc/config/pdp10/pdp10.md'},'unexpected source change')
    for k,h in latest['source_sha256'].items():require(sha((gcc/k).read_bytes())==h,'source drift '+k)
    require(sha((old/'cc1').read_bytes())==md['cc1_sha256']==parent['cc1_sha256']==test['tool_sha256']['before']['cc1'],'old compiler mismatch')
    require(sha((new/'cc1').read_bytes())==latest['cc1_sha256']==test['tool_sha256']['after']['cc1'],'new compiler mismatch')
    require(test['test_sha256']==sha((HERE/'test-gcc-pdp6-aos-shift-v134.py').read_bytes()),'test tool drift')
    require(len(test['results'])==48 and all(r['status']=='PASS' and len(r['checks'])==2 for r in test['results']),'missing test evidence')
    require(sum(not r['identical'] for r in test['results'])==10 and all(r['identical'] for r in test['results'] if r['fixture']!='clamp'),'unexpected assembly delta')
    for build,ledger in ((old,md),(new,latest)):
        for f,k in (('insn-output.c','generated_output_sha256'),('insn-codes.h','generated_codes_sha256')):require(sha((build/f).read_bytes())==ledger[k],'generated table mismatch '+f)
    e1=(old/'insn-emit.c').read_bytes();e2=(new/'insn-emit.c').read_bytes()
    require(sha(e1)==parent['generated_emit_sha256'],'old generated emit drift')
    require(subprocess.check_output([new/'genemit','pdp10.md'],cwd=gcc/'gcc/config/pdp10')==e2,'genemit replay mismatch')
    require(len(md['definitions'])==len(latest['definitions'])==570,'definition count drift')
    o1=(old/'insn-output.c').read_text();o2=(new/'insn-output.c').read_text();changed=[];mapping={};output=lowering=0;static=dynamic=0;roots=[]
    for u,v in zip(md['definitions'],latest['definitions']):
        require(R['normalize'](u).get('generated')==R['normalize'](v).get('generated') and [g['code'] for g in u.get('generated',[])]==[g['code'] for g in v.get('generated',[])] and u['classification']==v['classification'],'generated row or scope drift')
        if u['sha256']!=v['sha256']:
            code=u['generated'][0]['code'];require(code in CHANGED,'unexpected changed definition')
            if 553<=code<=556:
                require(u['source'].replace('>= -1 || INTVAL','>= -1 && INTVAL')==v['source'],'clamp guard delta')
            if 557<=code<=560:
                require('!MEM_VOLATILE_P (operands[0])' in v['source'],'volatile guard missing')
            changed.append(dict(code=code,old_id=u['id'],new_id=v['id'],old_sha256=u['sha256'],new_sha256=v['sha256'],old_source=u['source'],new_source=v['source']))
        else:require(R['normalize'](u)==R['normalize'](v),'unchanged definition drift')
        mapping[u['id']]=v['id']
        for g in v.get('generated',[]):
            code=g['code'];fmt=g['output_format'];role=g['role']
            if fmt==3:
                b=R['body'](o1,'output_'+str(code));c=R['body'](o2,'output_'+str(code));require((b!=c)==(code==227),'dynamic body delta');output+=1
            elif fmt==0:
                f='gen_'+v['name'] if role=='define_expand' else ('gen_split_' if role=='split' else 'gen_peephole2_')+str(code)
                b=R['body'](e1.decode('ascii'),f);c=R['body'](e2.decode('ascii'),f);require((b!=c)==(code==491),'lowering body delta');lowering+=1
            if v['classification']!='candidate':continue
            if fmt in (1,2):static+=len(v['alternatives'])
            elif fmt==3:dynamic+=len(v['alternatives'])
            elif fmt==0:roots.append(v['id']+('/split' if role=='split' else ''))
    require({x['code'] for x in changed}==CHANGED and len(changed)==10,'incomplete changed domain')
    require((output,lowering,static,dynamic,len(roots))==(132,122,391,189,103),'coverage count drift')
    require(set(roots)=={mapping.get(k,k) for k in parent['reviewed_lowering_roots']},'lowering domain drift')
    result=dict(schema='gcc-pdp6-aos-shift-rebase-v134',parents={f.name:sha(f.read_bytes()) for f in paths},refreshed_md_sha256=sha(a.md_inventory.read_bytes()),test_result_sha256=sha(a.test_result.read_bytes()),tool_sha256=sha(Path(__file__).read_bytes()),cc1_sha256=latest['cc1_sha256'],source_sha256=latest['source_sha256'],generated_emit_sha256=sha(e2),generated_output_sha256=latest['generated_output_sha256'],generated_codes_sha256=latest['generated_codes_sha256'],changed=changed,id_map=mapping,reviewed_output_paths=static+dynamic,reviewed_lowering_roots=sorted(roots),remaining_lowering_roots=[],profile_states=64,unchanged_dynamic_bodies=output-1,unchanged_lowering_bodies=lowering-1,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('10 changed definitions; 560 unchanged; 580 output paths; 103 lowering roots; 64 profiles')


if __name__=='__main__':main()
