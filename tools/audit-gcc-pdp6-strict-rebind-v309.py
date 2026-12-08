#!/usr/bin/env python3
"""Replay the complete bounded v279/v280 strict printer grid on v301.

Bind the original probe, all operands, recognition markers, seed and
encoded object. Retain all errors and deltas, never stop at a failed
profile. Historical semantic and cost proofs remain separate.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
OLD_INDEX='34f85a7ba9a4a6144bef007b20188f966d7dbf2cb368373fc9c4e2a2493c6136'
OLD_MD='8834679cf5bde712fc09b26d4b635aed3f4f7c0cf9732963425c7a6885ee3cdb'
NEW_MD='22c1fdb452edd21fc60a3ba958f27d89c03ddf2156e9a15d7766175c8301e7ae'
PARENT='fa2f0646dc5ad6815d117945743d7c51d1c1db9ff01405255f95d0ecdecd79e5'
SMALL='609b1e0e12e099444494f6c89f81b2d07ff42c34af37e596a189700f47890911'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok,msg):
    if not ok:raise ValueError(msg)


def markers(text):
    return [l for l in text.splitlines() if l.startswith(
        ('CASE ','PRINT ','METADATA ','REJECT ','DONE ','PRINT_DONE ','LABEL '))]


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','build','coverage','inventory','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=4)
    ap.add_argument('--family',action='append',default=[])
    a=ap.parse_args();a.work.mkdir()
    script_identity=sha(__file__)
    p=M/'PDP6-GCC-HOOK-DIVIDER-PRICE-20261207-V308.json'
    sm=M/'PDP6-GCC-COVERAGE-SMALL-20261207-V280.json'
    require(sha(p)==PARENT and sha(sm)==SMALL,'manifest anchors')
    parent=load(p);small=load(sm)
    cc=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';das=a.prefix/'bin/das'
    require(sha(cc)==sha(a.build/'cc1')==parent['cc1_sha256'],'compiler')
    require(sha(a.coverage/'artifact-hashes-v279.jsonl')==OLD_INDEX==small['parent_artifact_index_sha256'],'artifact index')
    require(sha(a.coverage/'current-md-v279.json')==OLD_MD and sha(a.inventory)==NEW_MD,'inventories')
    new=load(a.inventory)
    require(new['cc1_sha256']==sha(cc),'current inventory compiler')
    md=ROOT.parent/'pdp10-gcc/gcc/config/pdp10/pdp10.md'
    require(sha(md)==new['md_sha256'] and sha(a.build/'insn-output.c')==new['generated_sha256'],'current generated source')
    require(subprocess.check_output([a.build/'genoutput','pdp10.md'],cwd=md.parent)==(a.build/'insn-output.c').read_bytes(),'regenerated output')
    old=load(a.coverage/'current-md-v279.json')
    def codes(inv):
        result={}
        for d in inv['definitions']:
            for g in d.get('generated',[]):
                require(g['code'] not in result,'duplicate generated code')
                result[g['code']]=(d['id'],d['sha256'],g['role'])
        return result
    oc,nc=codes(old),codes(new)
    index={r['path']:r['sha256'] for r in map(json.loads,(a.coverage/'artifact-hashes-v279.jsonl').open())}
    def bind_file(p):
        require(sha(p)==index[str(p.relative_to(a.coverage))],'old artifact '+str(p))
    bind_file(a.coverage/'results-v279.jsonl')
    rows=[r for r in map(json.loads,(a.coverage/'results-v279.jsonl').open()) if r['kind']=='strict-replay']
    require(len(rows)==64 and len({r['id'] for r in rows})==64,'grid')
    if a.family:
        rows=[r for r in rows if r['id'].split(':')[1] in a.family]
        require(rows,'selected profiles')
    smallwork=Path(small['private_work'])/'small-r2-v280'
    smreport=Path(small['private_work'])/'small-r2-v280.json'
    require(sha(smreport)==small['reports']['small-r2-v280.json'],'small report')
    smrows={(r['family'],r['profile']):r for r in load(smreport)['profiles']}
    reference=load(M/'PDP6-GCC-REBIND-FINAL-20261207-V261.json')
    require(sha(das)==reference['tools_sha256']['das'],'assembler')
    gdb=Path(shutil.which('gdb')).resolve()
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','DAS_SCRATCH'):env.pop(n,None)

    def task(r):
        _,family,name=r['id'].split(':')
        d=a.work/family/name;d.mkdir(parents=True)
        s=a.coverage/'strict'/family/name
        out=dict(family=family,profile=name,status='FAIL')
        try:
            if family=='control':
                s=smallwork/family/name;q=smrows[family,name]
                require(q['status']=='PASS_REMAP','control repair')
                for file,key in (('printer.s','printer_sha256'),('probe.dobj','object_sha256'),('gdb.log','log_sha256')):
                    require(sha(s/file)==q[key],'v280 control '+file)
                # Reconstruct the exact remapped script from frozen
                # v279 bytes; verify against the successful v280 replay.
                original=a.coverage/'strict'/family/name/'printer.gdb'
                bind_file(original)
                import ast
                raw=original.read_text()
                line=next(l for l in raw.splitlines() if l.startswith('cases='))
                cases=ast.literal_eval(line[6:])
                for i,identity,prev,nxt in q['remaps']:
                    require(cases[i]['code']==prev and cases[i]['id']==identity,'control case')
                    cases[i]['code']=nxt
                require(raw.replace(line,'cases='+repr(cases),1)==(s/'printer.gdb').read_text(),'control script remap')
                original=a.coverage/'strict'/family/name/'seed.c';bind_file(original)
                require(sha(original)==sha(s/'seed.c'),'control seed')
            else:
                for file in ('seed.c','seed.s','printer.s','gdb.log'):
                    bind_file(s/file)
            script=next(f for f in ('probe.gdb','printer.gdb') if (s/f).exists())
            if family!='control':bind_file(s/script)
            oldmarks=markers((s/'gdb.log').read_text())
            require(any(l.startswith(('DONE ','PRINT_DONE ')) for l in oldmarks),'old completion')
            # XOR uses CASE ac mask code ok; constraint probes can
            # intentionally reject an operand (recognizer result -1).
            code_set={int(l.split()[3 if family=='semantic-xor' else 2])
                      for l in oldmarks if l.startswith(('CASE ','PRINT '))}
            if family in ('semantic-constraints','semantic-xor'):
                code_set.discard(-1)
            require(all(c in oc and c in nc and oc[c][0]==nc[c][0] and oc[c][2]==nc[c][2] for c in code_set),'generated identity drift '+str(code_set))
            out['changed_definition_codes']=sorted(c for c in code_set if oc[c][1]!=nc[c][1])
            # The special printer invokes templates directly, bypassing
            # recognition. Never qualify retired IMUL patterns by output.
            retired={168,169,170,171}
            out['retired_forced_printer_cases']=sum(
                l.startswith('PRINT ') and int(l.split()[2]) in retired
                for l in oldmarks)
            require(not out['retired_forced_printer_cases'] or family=='special',
                    'unexpected retired printer case')
            for file in (script,'seed.c'):shutil.copyfile(s/file,d/file)
            with (d/'gdb.log').open('xb') as f:
                subprocess.run([gdb,'-nx','-batch','-x',script,cc],cwd=d,env=env,stdout=f,
                               stderr=subprocess.STDOUT,check=True,timeout=600)
            txt=(d/'gdb.log').read_text()
            require('exited normally' in txt and 'Python Exception' not in txt and 'Traceback' not in txt,'probe completion')
            fresh=markers(txt)
            out['cases']=sum(l.startswith(('CASE ','PRINT ')) for l in fresh)
            out['old_cases']=sum(l.startswith(('CASE ','PRINT ')) for l in oldmarks)
            out['markers_identical']=fresh==oldmarks
            out['marker_deltas']=[[i,x,y] for i,(x,y) in enumerate(zip(oldmarks,fresh)) if x!=y]
            require(len(fresh)==len(oldmarks) and out['cases']==out['old_cases'],'case extent')
            out['seed_identical']=sha(d/'seed.s')==sha(s/'seed.s')
            out['printer_identical']=sha(d/'printer.s')==sha(s/'printer.s')
            out['printer_sha256']=sha(d/'printer.s')
            out['old_printer_sha256']=sha(s/'printer.s')
            out['log_sha256']=sha(d/'gdb.log')
            # Build the actual current payload, not a copied old object.
            wrapper=None
            if family in ('count','logic'):
                wrapper=a.coverage/'strict-objects'/family/name
            elif (s/'probe.dobj').exists():
                wrapper=s
            if wrapper:
                wrap=next(f for f in ('wrapped.s','assembled.s') if (wrapper/f).exists())
                if family!='control':
                    bind_file(wrapper/wrap);bind_file(wrapper/'probe.dobj')
                raw=(wrapper/wrap).read_bytes();payload=(s/'printer.s').read_bytes()
                require(raw.count(payload)==1,'wrapper payload')
                (d/'wrapped.s').write_bytes(raw.replace(payload,(d/'printer.s').read_bytes(),1))
                with (d/'assemble.log').open('xb') as f:
                    subprocess.run([das,'-c','-o',d/'probe.dobj',d/'wrapped.s'],cwd=d,env=env,stdout=f,
                                   stderr=subprocess.STDOUT,check=True,timeout=120)
                out['object_sha256']=sha(d/'probe.dobj')
                out['old_object_sha256']=sha(wrapper/'probe.dobj')
                out['object_identical']=out['object_sha256']==out['old_object_sha256']
            else:
                require(family in ('semantic-constraints','semantic-xor'),'missing object baseline')
                out['object_identical']=None
            out['status']='PASS_EXACT' if out['markers_identical'] and out['seed_identical'] and out['printer_identical'] and out['object_identical'] is not False else 'DELTA_REVIEW'
        except Exception as exc:out['error']=str(exc)
        (d/'result.json').write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')
        return out

    results=[]
    with (a.work/'progress-v309.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for i,r in enumerate(pool.map(task,rows),1):
            results.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            print(i,r['family'],r['profile'],r['status'],r.get('cases',0),r.get('error',''),flush=True)
    require(sha(cc)==parent['cc1_sha256'] and sha(md)==new['md_sha256'],'final identities')
    require(sha(__file__)==script_identity,'replay script changed during run')
    report=dict(schema='gcc-pdp6-strict-rebind-v309',parent_sha256=PARENT,
                cc1_sha256=sha(cc),script_sha256=script_identity,artifact_index_sha256=OLD_INDEX,
                inventory_sha256=NEW_MD,old_inventory_sha256=OLD_MD,
                small_manifest_sha256=SMALL,assembler_sha256=sha(das),gdb_sha256=sha(gdb),
                counts=dict(Counter(r['status'] for r in results)),rows=results,
                cases=sum(r.get('cases',0) for r in results),
                object_identical=sum(r.get('object_identical') is True for r in results),
                retired_forced_printer_cases=sum(r.get('retired_forced_printer_cases',0) for r in results),
                source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('RESULT',report['counts'],report['cases'],flush=True)


if __name__=='__main__':main()
