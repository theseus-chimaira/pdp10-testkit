#!/usr/bin/env python3
"""Locate the current natural code/annotation delta against the v261 ledger.

Use the exact anchored v260 compilation commands. Reassemble changed
plain assembly with the anchored assembler, distinguishing metadata
changes from changed DOBJ files. This is a dependency scan, not a
full image, guest, producer-site or timing requalification.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
LIB = Path('lib/gcc-lib/pdp10-dec-none/3.2')
ANCHOR = 'a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986'
CURRENT = 'c22aa9014643ae2fa24df41b531de5abd300f02cab6b1ae4819f2b4c23108e64'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for key in ('prefix', 'work', 'output'):
        ap.add_argument('--' + key, type=Path, required=True)
    ap.add_argument('--jobs', type=int, default=4)
    a = ap.parse_args()
    a.work.mkdir()
    parent = M / 'PDP6-GCC-REBIND-FINAL-20261207-V261.json'
    candidate = M / 'PDP6-GCC-MEMORY-EXTRACT-LENGTH-20261207-V287.json'
    require(sha(parent) == ANCHOR and sha(candidate) == CURRENT, 'manifest anchors')
    old = load(parent)
    cur = load(candidate)
    n = 'PDP6-GCC-NARROW-NATURAL-20261207-V260.json'
    require(sha(M/n) == old['manifest_sha256'][n], 'natural commands')
    nat = load(M/n)
    n = 'PDP6-GCC-ANNOTATED-REBIND-20261207-V261.json'
    require(sha(M/n) == old['manifests'][n], 'annotated baseline')
    annotations = {r['cell']: r for r in load(M/n)['rows']}
    n = 'PDP6-GCC-IMAGE-FORMS-20261207-V261.json'
    require(sha(M/n) == old['manifests'][n], 'encoded baseline')
    images = {r['cell']: r for r in load(M/n)['natural']}
    require(len(nat['rows']) == len(annotations) == len(images) == 924, 'grid')
    oldwork = Path(old['private_prefix']).parent/'natural-v260'
    oldannotated = Path(old['private_work'])/'annotated-v261'
    cc = a.prefix/LIB/'cc1'
    oldcc = Path(old['private_prefix'])/LIB/'cc1'
    require(sha(cc) == cur['cc1_sha256'] and sha(oldcc) == old['cc1_sha256'], 'compiler')
    env = dict(os.environ, PDP10_PREFIX=str(a.prefix),
               TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for key in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):
        env.pop(key, None)

    def bind():
        require(sha(cc)==cur['cc1_sha256'] and sha(oldcc)==old['cc1_sha256'], 'compiler identity')
        for n,h in old['archive_sha256'].items():
            require(sha(a.prefix/LIB/n)==h, 'archive '+n)
        for n,h in old['tools_sha256'].items():
            if n!='kcc':
                require(sha(a.prefix/'bin'/n)==h, 'tool '+n)
        for n in ('pdp10.c','pdp10.md','pdp10-protos.h'):
            require(sha(ROOT.parent/'pdp10-gcc/gcc/config/pdp10'/n)==cur['source_delta'][n]['new'], 'target source '+n)
        # Bind every include directory used by the frozen commands,
        # even when it points to an earlier retained private prefix.
        return {str(p):sha(p) for d in sorted(include_dirs)
                for p in sorted(d.rglob('*')) if p.is_file()}

    commands={}
    include_dirs=set()
    for r in nat['rows']:
        name=r['cell']
        p=oldwork/name/'command.json'
        require(sha(p)==r['command_sha256'], 'old command '+name)
        cmd=load(p)
        require(Path(cmd[0]).resolve()==oldcc.resolve(), 'old cc1 selection')
        for i,k in enumerate(cmd[:-1]):
            if k in ('-I','-iprefix','-isystem','-idirafter','-include'):
                d=Path(cmd[i+1])
                require(d.is_absolute() and d.exists(), 'include input '+str(d))
                if d.is_dir():
                    include_dirs.add(d.resolve())
                else:
                    include_dirs.add(d.parent.resolve())
        commands[name]=cmd
    # GCC's standard internal include directory is also a possible input.
    for p in (a.prefix,Path(old['private_prefix'])):
        include_dirs.add((p/LIB/'include').resolve())
    initial=bind()
    progress=a.work/'progress-v288.jsonl'

    def task(r):
        name=r['cell']
        d=a.work/name
        d.mkdir()
        result=dict(cell=name,status='FAIL')
        try:
            src=oldwork/name
            ann=oldannotated/name/'oracle.s'
            q=annotations[name]
            im=images[name]
            require(sha(src/'oracle.c')==r['source_sha256']==q['source_sha256'], 'source')
            require(sha(src/'oracle.s')==r['assembly_sha256']==q['plain_sha256']==im['assembly_sha256'], 'plain baseline')
            require(sha(ann)==q['assembly_sha256'], 'annotated baseline')
            (d/'oracle.c').write_bytes((src/'oracle.c').read_bytes())

            def run(args,log):
                with (d/log).open('xb') as f:
                    subprocess.run(list(map(str,args)),cwd=d,env=env,stdout=f,
                                   stderr=subprocess.STDOUT,check=True,timeout=120)

            cmd=[str(cc),*commands[name][1:]]
            (d/'command.json').write_text(json.dumps(cmd)+'\n')
            run(cmd,'compile.log')
            asm=d/'oracle.s'
            current_plain=sha(asm)
            same=current_plain==r['assembly_sha256']
            if same:
                objhash=im['object_sha256']
                outcome='IDENTICAL_ASSEMBLY'
            else:
                # A changed cell must also reproduce its prior source
                # with the old compiler, to exclude changed input headers.
                oldcmd=[str(oldcc),*commands[name][1:]]
                require(oldcmd[-2:]==['-o','oracle.s'],'output argument')
                run(oldcmd[:-1]+['old.s'],'old-compile.log')
                require(sha(d/'old.s')==r['assembly_sha256'],'old compiler control')
                for tag,source in (('old',d/'old.s'),('new',asm)):
                    run([a.prefix/'bin/das','-B','-F','-C','-o',d/(tag+'.dobj'),source],tag+'-assemble.log')
                require(sha(d/'old.dobj')==im['object_sha256'],'old encoded control')
                objhash=sha(d/'new.dobj')
                outcome='IDENTICAL_OBJECT' if objhash==im['object_sha256'] else 'CHANGED_OBJECT'
            require(cmd[-2:]==['-o','oracle.s'],'output argument')
            run(cmd[:-1]+['annotated.s','-dp'],'annotated.log')
            newann=d/'annotated.s'
            result.update(status=outcome,source_sha256=r['source_sha256'],
                          command_sha256=sha(d/'command.json'),old_assembly_sha256=r['assembly_sha256'],
                          assembly_sha256=current_plain,old_object_sha256=im['object_sha256'],
                          object_sha256=objhash,old_annotation_sha256=q['assembly_sha256'],
                          annotation_sha256=sha(newann),annotation_identical=sha(newann)==q['assembly_sha256'],
                          annotation_count=len(re.findall(rb'\[length = \d+\]',newann.read_bytes())),
                          old_annotation_count=q['annotation_count'])
        except Exception as exc:
            result['error']=str(exc)
        (d/'result.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
        return result

    results=[]
    with progress.open('x') as out, ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for i,r in enumerate(pool.map(task,nat['rows']),1):
            results.append(r)
            out.write(json.dumps(r,sort_keys=True)+'\n')
            out.flush()
            if i%48==0 or r['status'] in ('FAIL','CHANGED_OBJECT'):
                print(i,r['cell'],r['status'],r.get('error',''),flush=True)
    require(bind()==initial,'input drift during scan')
    counts=dict(Counter(r['status'] for r in results))
    report=dict(schema='gcc-pdp6-natural-delta-v288',parent_sha256=ANCHOR,
                candidate_manifest_sha256=CURRENT,cc1_sha256=sha(cc),
                script_sha256=sha(__file__),include_sha256=initial,
                rows=results,counts=counts,annotation_identical=sum(r.get('annotation_identical',False) for r in results),
                annotation_count=sum(r.get('annotation_count',0) for r in results),
                archive_identity_count=len(old['archive_sha256']),kcc_requalified=False,
                source_complete=False,deployment_ready=False,guest_runs=0)
    with a.output.open('x') as f:
        json.dump(report,f,sort_keys=True,indent=2)
        f.write('\n')
    print('RESULT',counts,'exact annotations',report['annotation_identical'],flush=True)
    require(len(results)==924 and not counts.get('FAIL'),'scan failures retained')


if __name__=='__main__':
    main()
