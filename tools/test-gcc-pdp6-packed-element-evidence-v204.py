#!/usr/bin/env python3
"""Check old failure controls and retain exact previous pulse evidence."""
import argparse
import json
import os
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-PACKED-WIDE-FINAL-20261206-V203A.json'
MID=M/'PDP6-GCC-PACKED-SCALAR-FINAL-20261206-V202A.json'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-wide-transactions-v203.py'))
C,O,sha,require,L,guest=(V[k] for k in ('C','O','sha','require','L','guest'))
D=runpy.run_path(str(ROOT/'tools/derive-gcc-pdp6-packed-pair-v204.py'))
ADDR='gcc-pdp6-packed-element-address-v204.c'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','old-prefix','semantic','semantic-work','v202-work',
              'v203-work','v202-watch','v203-watch','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    prior=json.loads(PARENT.read_text())
    mid=json.loads(MID.read_text())
    sem=json.loads(a.semantic.read_text())
    require(prior['parent_sha256']==sha(MID) and sem['parent_sha256']==sha(PARENT),
            'parent chain')
    for n,h in sem['source_sha256'].items():
        require(sha(ROOT.parent/n)==h,'source drift '+n)
    for ver,prefix in (('candidate',a.prefix),('old',a.old_prefix)):
        lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
        require(sha(lib/'cc1')==sem['cc1_sha256'][ver],'cc1 identity')
        for n,h in prior['tools_sha256'].items():
            require(sha(prefix/'bin'/n)==h,'tool drift '+n)
        for n,h in prior['archive_sha256'].items():
            require(sha(lib/n)==h,'archive drift '+n)
    a.work.mkdir()
    rows={(r['bits'],r['arch'],r['opt'],r['fixture']):r for r in sem['rows']}
    kept=[]
    for parent,report_name,source_work,watch_work,fixture,inspect in (
        (mid,'PDP6-GCC-PACKED-TRANSACTIONS-20261206-V202A.json',
         a.v202_work,a.v202_watch,'gcc-pdp6-packed-transactions-v202.c',
         lambda p,d:V['V']['inspect'](p,d,False)),
        (prior,'PDP6-GCC-PACKED-WIDE-TRANSACTIONS-20261206-V203A.json',
         a.v203_work,a.v203_watch,'gcc-pdp6-packed-wide-transactions-v203.c',
         V['inspect'])):
        path=M/report_name
        require(sha(path)==parent['manifests'][report_name],'pulse manifest identity')
        report=json.loads(path.read_text())
        require(report['cc1_sha256']['candidate']==parent['driver_selection']['cc1'],
                'pulse compiler binding')
        for n,h in report['observer']['input_sha256'].items():
            require(sha(ROOT.parent/n)==h,'observer input drift '+n)
        require(len(report['rows'])==16,'pulse grid')
        for r in report['rows']:
            bits,arch,opt=(r[k] for k in ('bits','arch','opt'))
            row=rows[bits,arch,opt,fixture]
            d=source_work/('candidate-%d-%s-%s-%s'%(bits,arch,opt,Path(fixture).stem))
            log=watch_work/('candidate-%d-%s-%s.log'%(bits,arch,opt))
            require(row['evidence']=='retained-identical-assembly'
                    and row['image_sha256']==r['image_sha256']==sha(d/'guest.dxr'),
                    'changed pulse image')
            require(row['map_sha256']==sha(d/'guest.map')
                    and r['log_sha256']==sha(log),'pulse artifacts')
            addr={s:int(v,8) for s,v in (l.split() for l in (d/'guest.map').read_text().splitlines())}
            groups=inspect(log,addr)
            require([[list(x) for x in group] for group in groups]==r['groups'],'pulse group drift')
            kept.append(dict(bits=bits,arch=arch,opt=opt,fixture=fixture,
                             image_sha256=row['image_sha256'],log_sha256=sha(log),
                             origin_sha256=sha(path)))
    require(len(kept)==32,'retained pulse domain')

    env=dict(os.environ,PDP10_PREFIX=str(a.old_prefix),
             TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','P10_AAP_INTERLEAVE_V1'):
        env.pop(n,None)
    bin=a.old_prefix/'bin';lib=a.old_prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    controls=[]
    for bits in (71,72):
        for name,expected in ((ADDR,(1,11)),(D['NAMES'][0],(2,2))):
            d=a.work/('old-%d-pdp6-O2-%s'%(bits,Path(name).stem));d.mkdir()
            f=d/'oracle.c'
            f.write_text(D['source'](name) if name in D['NAMES'] else
                         (ROOT/'tests/semantic/regression'/name).read_text(),encoding='ascii')
            require(sha(f)==rows[bits,'pdp6','O2',name]['input_sha256'],'control source')
            cmd=[bin/'pdp10-dec-none-gcc','-march=pdp6','-mlong-long-%dbit'%bits,'-O2',
                 '-std=c99','-fno-builtin','-fno-common','-ffreestanding','-S',
                 f,'-o',d/'oracle.s']
            L['run'](cmd,d/'compile.log',env)
            L['run']([bin/'das','-F','-C','-O',d/'oracle.dobj',d/'oracle.s'],d/'assemble.log',env)
            objs=[a.semantic_work/'crt.dobj',d/'oracle.dobj',a.semantic_work/'abort.dobj']
            raw='raw72/' if bits==72 else ''
            keys=(raw+'freestanding/libp10c-v2.a','pdp6/'+raw+'libgcc.a')
            L['run']([bin/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',d/'guest.dxr',
                      '-M',d/'guest.map',*objs,*[lib/n for n in keys]],d/'link.log',env)
            addr,link=C['replay'](objs,{n:O['archive'](lib/n) for n in keys},d,(),False)
            logs=guest(bin,d,addr,env,expected,False)
            controls.append(dict(bits=bits,fixture=name,expected=list(expected),
                                 input_sha256=sha(f),assembly_sha256=sha(d/'oracle.s'),
                                 object_sha256=sha(d/'oracle.dobj'),**link,**logs))
    report=dict(schema='gcc-pdp6-packed-element-evidence-v204c',
                parent_sha256=sha(PARENT),semantic_sha256=sha(a.semantic),
                script_sha256=sha(Path(__file__)),cc1_sha256=sem['cc1_sha256'],
                retained_traces=kept,retained_intervals=512,
                old_controls=controls,old_guest_runs=2*len(controls))
    with a.output.open('x',encoding='ascii') as f:
        json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 512 retained intervals, eight expected old failures')


if __name__=='__main__':
    main()
