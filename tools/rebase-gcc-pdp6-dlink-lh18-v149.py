#!/usr/bin/env python3
"""Bind G3c1 to the actual integrated linker, not the retired standalone source."""
import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import runpy
import struct
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-DAS-MIXED-REBASE-20261205-V148C.json'
T=runpy.run_path(str(ROOT/'tools/test-dlink-lh18-dxr-v149.py'))
sha,require=T['sha'],T['require']
HOST_GUARD='''                /* DXR's one-bit load map can relocate only the RH.
                 * Fixed-base and absolute-symbol LH relocations need
                 * no load fixup; MRES has a separate two-bit map. */
                if (relative && relmap != NULL) {
                    fprintf(stderr, "dlink: LH18 relocation needs fixed-base DXR linking\\n");
                    return -1;
                }
'''
NATIVE_GUARD='''                /* DXR has no load-time left-half relocation bit. */
                if (relative)
                        return -1;
'''


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    root=a.git_root.resolve();w=a.work.resolve();prefix=w/'prefix-v149'
    parent=json.loads(PARENT.read_text())
    source=dict(parent['source_sha256'])
    for k,h in source.items():require(sha(root/k)==h,'prior source drift '+k)
    before={}
    for k,backup,guard in (
        ('DAIMOS/tools/host/dlink.c','dlink-host-before-v149.c',HOST_GUARD),
        ('DAIMOS/userland/toolchain/dlink.c','dlink-native-before-v149.c',NATIVE_GUARD)):
        old=(w/backup).read_text();new=(root/k).read_text()
        require(new.count(guard)==1 and new.replace(guard,'',1)==old,'unexpected source change '+k)
        before[k]=sha(w/backup);source[k]=sha(root/k)
    for k in ('DAIMOS/tools/host/dobj.c','DAIMOS/tools/host/dobj.h',
              'DAIMOS/tools/host/darc.c','DAIMOS/userland/toolchain/dobj.c',
              'DAIMOS/userland/toolchain/dobj.h'):
        source[k]=sha(root/k)
    replay=w/'lh-replay-r3-v149/results-v149.json';r=json.loads(replay.read_text())
    require(r['parent_sha256']==sha(PARENT) and
            r['tool_sha256']==sha(ROOT/'tools/test-dlink-lh18-dxr-v149.py'),
            'replay provenance')
    require(r['host_source_sha256']==source['DAIMOS/tools/host/dlink.c'] and
            r['native_source_sha256']==source['DAIMOS/userland/toolchain/dlink.c'],'replay source mismatch')
    require(r['old_link_sha256']==sha(w/'dlink-old-v149')==parent['native_build_tool_sha256']['dlink']
            and r['link_sha256']==sha(prefix/'bin/dlink'),'linker binary mismatch')
    for k,h in r['tools_sha256'].items():require(sha(prefix/'bin'/k)==h,'tool drift '+k)
    for k,h in r['oracle_sha256'].items():require(sha(ROOT/'tools'/k)==h,'oracle drift '+k)
    expected={(f'{abi}-{loc}-{kind}-{target}',base) for abi,loc,kind,target,base in itertools.product(
        (0,71,72),('text','data'),('rh','lh','both'),
        ('local-text','local-data','local-bss','symbol-text','symbol-data','symbol-bss','symbol-abs'),
        (0,0o20,0o1000))}
    require(len(r['records'])==378 and {(x['case'],x['base']) for x in r['records']}==expected,
            'matrix domain')
    require(sum(not x['expected_accepted'] for x in r['records'])==72,'matrix rejects')
    for x in r['records']:
        require(x['old']['accepted'] and x['new']['accepted']==x['expected_accepted']
                and x['expected_accepted']==(x['relative_lh']==0),'decision drift')
        if x['expected_accepted']:
            require(x['old']['sha256']==x['new']['sha256']==x['oracle_sha256'],'word mismatch')
    require(r['guest']['actual']==r['guest']['expected'] and len(r['guest']['actual'])==3,'guest oracle')
    require(r['mres']['old']==r['mres']['new'] and r['mres']['both-new'].startswith('rejected:'),
            'MRES companion guard')
    env=dict(os.environ,PDP10_PREFIX=str(prefix));gcc=prefix/'bin/pdp10-dec-none-gcc'
    selected={}
    for k in ('cc1','as','dlink'):
        path=Path(subprocess.check_output([gcc,'-print-prog-name='+k],env=env,text=True).strip())
        selected[k]=sha(path)
    require(selected==dict(parent['driver_selection'],dlink=r['link_sha256']),'driver selection')
    for k,h in parent['archives'].items():
        require(sha(prefix/'lib/gcc-lib/pdp10-dec-none/3.2'/k)==h,'archive drift '+k)
    # Bind the actual artifact files retained by the independently replayed
    # optional-library suite. The suite itself checks every linked word,
    # entry, symbol address and actual AAP/SIMH result.
    libraries={}
    for arch in ('base','pdp6'):
        log=w/('archives-'+arch+'-v149.log');lines=log.read_text().splitlines()
        require(lines[-1]=='40/40 archive configurations PASS (both); 20 negative links rejected',
                'incomplete archive replay '+arch)
        path=Path(lines[0].removeprefix('Evidence: '))
        rows={}
        for bits,opt,case in itertools.product((71,72),('O0','O1','O2','Os'),
               ('stdio-v1','stdio-v2','stdio-v3','math','heap')):
            name=f'{bits}-{opt}-{case}';d=path/name
            require(f'PASS {bits} {opt} {case}' in lines,'missing archive replay '+name)
            rows[name]={k:sha(d/k) for k in ('client.dobj','guest.dxr','guest.map','guest.log',
                                             'simh-v101.log')}
            if opt=='O0':
                rows[name].update({k:sha(d/k) for k in ('missing.log','wrong.log')})
        libraries[arch]=dict(log_sha256=sha(log),cells=rows,
            startup_sha256=sha(path/'crt-v46.dobj'),abort_sha256=sha(path/'abort-v46.dobj'))
    markers={'link':'DAS DOBJ/DARC/DLINK integration passed',
        'reloc-kinds':'PASS: 53 host DOBJ1 consumer checks',
        'word36':'PASS: 58 DOBJ3 consumer checks and exact linked words',
        'rh18':'PASS: negative RH18 displacement and positive overflow guard',
        'driver':'PASS relocated assembler, linker, cc1, explicit -B, and all four architecture/ABI links'}
    suites={}
    for k,marker in markers.items():
        path=w/(k+'-v149.log')
        require(marker in path.read_text(),'incomplete suite '+k);suites[k]=sha(path)
    native={}
    for tag,path in (('old',w/'native-old-v149.dxr'),
                     ('new',w/'native-build-v149/userland/dlink.dxr')):
        subprocess.run([prefix/'bin/dxrcheck','-q',path],check=True)
        _,s,m=struct.unpack('<QQQ',path.read_bytes()[:24])
        native[tag]=dict(text=m>>18,image=s>>18,bss=s&0o77777,sha256=sha(path))
    require((native['old']['image'],native['new']['image'])==(6727,6731) and
            native['old']['bss']==native['new']['bss']==2803,'native image drift')
    # Preserve the next independently demonstrated producer failure.
    dot=w/'dot-probe-v149.dxr'
    require(T['O']['words'](dot)[7]==0o1000 and
            'before_data                      001004' in (w/'dot-probe-v149.map').read_text(),
            'dot boundary reproduction drift')
    record=dict(schema='gcc-pdp6-dlink-lh18-g3c1-v149',parent_sha256=sha(PARENT),
        tool_sha256=sha(Path(__file__)),source_sha256=source,previous_linker_source_sha256=before,
        replay_sha256=sha(replay),driver_selection=selected,archives=parent['archives'],
        gcc_objects=parent['gcc_objects'],gcc_object_evidence='unchanged parent compiler and assembler; no new 72-cell compilation',
        archive_replay_tool_sha256=hashlib.sha256(subprocess.check_output(
            ['git','-C',str(ROOT),'cat-file','blob',
             '54b221bc85df807c121c585cea1e626d4086aacb'])).hexdigest(),
        library_replays=libraries,suite_sha256=suites,native_linker_images=native,
        native_log_sha256={k:sha(w/k) for k in ('native-v149.log','native-old-v149.log')},
        next_dot_probe_sha256={k:sha(w/k) for k in ('dot-data-v149.s','dot-data-v149.dobj',
             'dot-pad-v149.dobj','dot-probe-v149.dxr','dot-probe-v149.map')},
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(record,f,sort_keys=True,indent=2);f.write('\n')
    print('G3c1: 378 link cells, 80 archive cells, actual driver selection and native image binding PASS')


if __name__=='__main__':main()
