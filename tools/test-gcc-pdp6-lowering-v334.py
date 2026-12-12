#!/usr/bin/env python3
"""Re-execute the four historical lowering fixture matrices on installed v322.

The original test oracles and source identities are preserved. Record final
machine RTL, assembler output, actual selected libraries and guest results.
This is a bounded natural-C replay, not proof of all 104 lowering roots.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

from compiler_stdlib_prefix_v1 import prepare_script_prefix

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
ANCHORS={
 'COMPARE-LOWERING-REPLAY-20261204-V129':'d235bb6006a7b5f9ea03485d393118e9ff0242c020608faa1d535f60ce37c0b1',
 'MOVEMENT-LOWERING-REPLAY-20261204-V130':'534f637145dc30e7ea83cadf7a800a1c99ca9c6992a51801892180356eab8bce',
 'REMAINING-LOWERING-REPLAY-20261204-V132':'49fb526795898c6201fdeffafbce7676f6cde29896dcb27731563085ad81307c',
 'STACK-LOWERING-REPLAY-20261204-V132':'b669ce79ef19fc73cf8f1b45732e5708728a333f31fd8102c3c60491611416e4',
}
INST='PDP6-GCC-PHASE-G-DEPLOYMENT-20261208-V333.json'
INST_SHA='334b2edfee1483eac858ab8a68c75eed9af8fc0001b4be2eaed1c4eb5f9b5f03'


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(ok,message):
    if not ok:raise ValueError(message)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('prefix','work','output'):p.add_argument('--'+key,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=2)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir();bin=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    require(sha(M/INST)==INST_SHA,'installation manifest');inst=json.loads((M/INST).read_text())
    for k,h in inst['installed_sha256'].items():require(sha(prefix/k)==h,'installed drift '+k)
    for k,h in inst['install']['tool_sha256'].items():require(sha(bin/k)==h,'tool drift '+k)
    reports={};jobs=[];source_hashes={}
    specs=('compare','movement','remaining','stack')
    scripts=('test-gcc-pdp6-compare-lowering-v129.py','test-gcc-pdp6-movement-lowering-v130.py','test-gcc-pdp6-remaining-lowering-v132.py','test-gcc-pdp6-stack-lowering-v132.py')
    modules={}
    for group,script,(key,h) in zip(specs,scripts,ANCHORS.items()):
        f=M/('PDP6-GCC-'+key+'.json');require(sha(f)==h,'historical '+key);report=json.loads(f.read_text());reports[group]=report
        mod=runpy.run_path(str(ROOT/'tools'/script));modules[group]=mod
        if 'test_sha256' in report:require(sha(ROOT/'tools'/script)==report['test_sha256'],'old fixture driver '+script)
        for k,digest in report.get('support_sha256',{}).items():
            path=ROOT/k if k.startswith('support/') else ROOT/'support'/k
            require(sha(path)==digest,'support drift '+str(path));source_hashes[str(path.relative_to(ROOT))]=digest
        if group=='remaining':
            for k,digest in report['source_sha256'].items():
                require(sha(ROOT/k)==digest,'fixture/generator drift '+k);source_hashes[k]=digest
        for row in report['results']:require(row['status']=='PASS','historical result');jobs.append((group,row))
    require(Counter(g for g,_ in jobs)=={'compare':16,'movement':30,'remaining':68,'stack':16},'historical extent')
    gen=w/'generated';gen.mkdir();compare=gen/'compare-lowering-v129.c';compare.write_text(modules['compare']['source'](),encoding='ascii');require(sha(compare)==reports['compare']['source_sha256'],'compare fixture')
    generated={}
    for name,tool in modules['remaining']['GENERATORS']:
        f=gen/(name+'-v132.c');f.write_text(runpy.run_path(str(ROOT/'tools'/tool))['source'](),encoding='ascii');generated[name]=f
    movement={name:(crt,fail) for name,crt,fail in modules['movement']['FIXTURES']}
    remaining={name:(owns,fail) for name,bits,owns,fail in modules['remaining']['FIXTURES']}
    active=prepare_script_prefix(w/'prefix',prefix,'gcc')
    env=dict(os.environ,PDP10_PREFIX=str(active),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)

    def task(j):
        group,old=j;name=old['name'];d=w/group/name;d.mkdir(parents=True);r=dict(group=group,cell=name,status='FAIL')
        try:
            if group=='compare':
                b,arch,opt=name.split('-');b=int(b);src=compare;crt='crt0-upstream-v1.s';fail=True
            elif group=='movement':
                fixture=old['fixture'];arch,opt=name.rsplit('-',2)[1:];b=71;src=ROOT/'tests/semantic/regression'/(fixture+'.c');crt,fail=movement[fixture]
            elif group=='remaining':
                fixture=old['fixture'];b,arch,opt=(old[k] for k in ('bits','arch','opt'));src=generated.get(fixture,ROOT/'tests/semantic/regression'/(fixture+'.c'));owns,fail=remaining.get(fixture,(True,True));crt='crt0.s' if owns else 'crt0-upstream-v1.s'
            else:
                kind,b,arch,opt=name.split('-');b=int(b);src=ROOT/'tests/semantic/regression'/old['fixture'];crt='crt0-upstream-v1.s';fail=True
            require(sha(src)==old.get('source_sha256',reports['compare']['source_sha256']),'historical source identity '+name)
            local=d/src.name;local.write_bytes(src.read_bytes());asm=d/'caller-v334.s';abi='-mlong-long-%dbit'%b
            flags=['-march='+arch,abi,'-'+opt,'-da','-dP','-S']
            if group in ('movement','remaining'):flags+=['-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common')]
            with (d/'compile.log').open('wb') as log:subprocess.run([bin/'pdp10-dec-none-gcc',*flags,local.name,'-o',asm],cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
            dumps=list(d.glob('*.mach'));require(len(dumps)==1,'final RTL dump');rtl=dumps[0].read_text()
            if group=='compare':r['relations']=modules[group]['final_relations'](rtl)
            if group=='stack':
                counts=dict(dynamic_adjust=rtl.count('{ADJSP_noKL10up_reg}'),constant_adjust=rtl.count('{ADJSP_noKL10up_const}'),sibling_call=len(re.findall(r'(?m)^\(call_insn/j\b',rtl)))
                require(kind!='vla' or counts['dynamic_adjust'],'runtime stack adjustment missing');require(kind!='sibling' or opt!='O2' or counts['sibling_call'],'O2 sibling call missing');r['counts']=counts
            r.update(source_sha256=sha(local),assembly_sha256=sha(asm),rtl_sha256=sha(dumps[0]),final_patterns=dict(Counter(re.findall(r'\)\s+\d+\s+\{([^}]+)\}',rtl))),models={})
            for model in ('aap','simh'):
                out=d/model;cmd=[bin/'p10run','--machine','pdp6','--emulator',model,'--gcc-extra',abi,'--gcc-extra','-march='+arch,'--mode','deposit','--exec-mode','step','--step-limit','10000000','--timeout','120','--workdir',out,'--name','guest','--expect','__test_exit=0']
                if fail:cmd+=['--expect','fail_id=0']
                cmd += [ROOT/'support'/crt,asm,ROOT/'support/exit-v1.s',ROOT/'support/abort-v1.s']
                with (d/(model+'.log')).open('wb') as log:subprocess.run(list(map(str,cmd)),env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=140)
                report=out/'guest.report.txt';fields=dict(l.split('=',1) for l in report.read_text().splitlines() if '=' in l);require(fields['result']=='PASS' and fields['integer_abi']==str(b),'guest result or ABI');expected=lib/('raw72/freestanding/libp10c-v2.a' if b==72 else 'freestanding/libp10c-v2.a');require(Path(fields['libc']).samefile(expected),'selected libc');r['models'][model]=dict(image_sha256=sha(out/'guest.dxr'),report_sha256=sha(report),log_sha256=sha(d/(model+'.log')),libc_sha256=sha(expected))
            require(r['models']['aap']['image_sha256']==r['models']['simh']['image_sha256'],'model image mismatch');r['status']='PASS'
        except Exception as e:r['error']=str(e)
        print(group,name,r['status'],r.get('error',''),flush=True);return r
    rows=[]
    with (w/'progress-v334.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for r in pool.map(task,jobs):rows.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
    for k,h in inst['installed_sha256'].items():require(sha(prefix/k)==h,'post-run installation drift '+k)
    counts=Counter(r['status'] for r in rows);report=dict(schema='gcc-pdp6-lowering-v334',parent_sha256=ANCHORS,installed_manifest_sha256=INST_SHA,script_sha256=sha(__file__),rows=rows,counts=dict(counts),model_runs=sum(len(r.get('models',{})) for r in rows),all_lowering_roots_qualified=False)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print(dict(counts),report['model_runs'],flush=True);require(counts=={'PASS':130},'lowering replay incomplete')

if __name__=='__main__':main()
