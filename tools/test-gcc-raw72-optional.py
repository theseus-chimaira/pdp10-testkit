#!/usr/bin/env python3
"""Run actual independently replayed archive images on AAP and SIMH.

The native and raw builds share C sources, but the object tags must match
clients. Keep optional libraries separate from default libc and libgcc.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
audit = runpy.run_path(str(ROOT/'tools/audit-pdp6-gcc-price-forms-v7.py'))
CASES = (
    ('stdio-buffer','libp10stdio-buffer.a','misc/compat/gcc-p10stdio-memory-v1.c','sprintf'),
    ('stdio-integer','libp10stdio-integer.a','misc/compat/gcc-p10stdio-memory-v1.c','sprintf'),
    ('stdio-float','libp10stdio-float.a','tests/semantic/regression/pdp10-buffer-float-oracle-v59v.c','sprintf'),
    ('math','libp10math.a','tests/semantic/regression/gcc-math-finite-v1.c','pow'),
    ('heap','libp10heap-arena.a','misc/compat/gcc-p10heap-arena-v1.c','malloc'),
)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--jobs',type=int,default=3)
    ap.add_argument('--arch',choices=('base','pdp6'),default='pdp6')
    ap.add_argument('--emulator',choices=('aap','simh','both'),default='both')
    ap.add_argument('--native-dir',type=Path,help='qualify a private staged native archive directory')
    ap.add_argument('--raw-dir',type=Path,help='qualify a private staged raw archive directory')
    args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX'])
    bin=prefix/'bin'; gcc=bin/'pdp10-dec-none-gcc'; das=bin/'das'; link=bin/'dlink'
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-raw72-optional.',dir=tmp))
    print('Evidence:',work,flush=True)
    libs={}; dirs={}; archives={}; libcs={}
    for bits in (71,72):
        lib=Path(subprocess.check_output([gcc,'-mlong-long-%dbit'%bits,'-print-libgcc-file-name'],text=True).strip())
        selected_dir = args.native_dir if bits == 71 else args.raw_dir
        dirs[bits] = selected_dir if selected_dir is not None else lib.parent/'freestanding'
        libs[bits]=Path(subprocess.check_output([gcc,'-march='+args.arch,'-mlong-long-%dbit'%bits,'-print-libgcc-file-name'],text=True).strip())
        libcs[bits]=dirs[bits]/'libp10c.a'
        archives[bits]={'libc':audit['archive'](libcs[bits]),'libgcc':audit['archive'](libs[bits])}
    for _,name,_,_ in CASES:
        a,b=(audit['archive'](dirs[bits]/name) for bits in (71,72))
        assert a['index'].keys()==b['index'].keys()
        for bits,arc in ((71,a),(72,b)):
            assert all(o['integer_abi']==bits for o in arc['members'].values())
            assert all(o['entry']==0 for o in arc['members'].values())
            print(bits,name,len(arc['members']),sum(len(o['text']) for o in arc['members'].values()),arc['sha256'],flush=True)
    crt=work/'crt.dobj'
    subprocess.run([das,'-F','-C','-O',crt,ROOT/'support/crt0-upstream-v1.s'],check=True)
    # The abort fixture records failure rather than relying on a hosted exit.
    support=work/'abort.dobj'
    subprocess.run([das,'-F','-C','-O',support,ROOT/'support/abort-v1.s'],check=True)
    def run(task):
        bits,opt,case=task;name,archive,source,symbol=case
        path=work/('%d-%s-%s'%(bits,opt,name));path.mkdir();obj=path/'client.dobj';asm=path/'client.s'
        def command(argv,log):
            with (path/log).open('w') as f:
                return subprocess.run(argv,stdout=f,stderr=subprocess.STDOUT,timeout=120).returncode
        assert command([gcc,'-std=c99','-ffreestanding','-fno-builtin','-fno-common','-march='+args.arch,'-mlong-long-%dbit'%bits,'-'+opt,'-I',prefix/'pdp10-dec-none/include','-I',ROOT/'support/include','-S',ROOT/source,'-o',asm],'compile.log')==0,path
        assert command([das,'-F','-C','-O',obj,asm],'assemble.log')==0,path
        optional=dirs[bits]/archive;libc=libcs[bits]
        roots=[crt,obj,support];dxr=path/'guest.dxr';mapping=path/'guest.map'
        def linkargs(extra,out,mapfile):
            return [link,'--integer-abi=%d'%bits,'-b','01000','-o',out,'-M',mapfile,*roots,*extra,libc,libs[bits]]
        assert command(linkargs([optional],dxr,mapping),'link.log')==0,path
        arcs={'optional':audit['archive'](optional),**archives[bits]}
        objects,selected,defs=audit['resolve']([audit['object_data'](audit['words'](p)) for p in roots],arcs)
        assert ('optional',arcs['optional']['index'][symbol]) in selected
        tw,dw,bw,addr,image=audit['replay_image'](objects,defs,0o1000)
        actual={s:int(a,8) for s,a in (line.split() for line in mapping.read_text().splitlines())}
        w=audit['words'](dxr)
        assert actual==addr and w[2]>>18==tw and w[1]>>18==tw+dw and w[1]&audit['HALF']==bw and list(w[3:3+tw+dw])==image
        entry=audit['replay_entry'](objects,addr,0o1000,tw+dw);assert entry==0o1000 and w[0]&audit['HALF']==0
        labels=['__test_exit','fail_id']
        if args.emulator in ('aap','both'):
            request=path/'batch.txt';request.write_text('P10RUN_BATCH_V1\n%s\n1000\n%o\n100000000\n%s\n'%(dxr,entry,'\n'.join('%o'%addr[s] for s in labels)),encoding='ascii')
            assert command([bin/'pdp6-aap-batch-v1',request],'guest.log')==0,path
            result=(path/'guest.log').read_text().splitlines();assert re.fullmatch(r'P10RUN_STOP_V1 HALT [0-7]{6} [1-9][0-9]*',result[0]),(path,result[:3])
            for i,s in enumerate(labels):assert 'P10RUN_WORD_V1 %d %06o 000000000000'%(i,addr[s])==result[i+1],(path,result[:3])
        if args.emulator in ('simh','both'):
            # Execute exactly the independently replayed archive image.
            # Do not reassemble a library source in place of its member.
            image=path/'guest.simh';script=path/'guest.ini'
            assert command([bin/'dxrconvert','--simh','-b','1000','--no-go',dxr,image],'convert.log')==0,path
            lines=['do '+str(image),'break 20','deposit PC 1000','step 100000000']
            for label in labels:
                lines+=['echo CHECK '+label,'examine %o'%addr[label]]
            lines+=['quit'];script.write_text('\n'.join(lines)+'\n',encoding='ascii')
            assert command([os.environ.get('SIMH_PDP6',str(bin/'pdp6')),script],'simh.log')==0,path
            output=(path/'simh.log').read_text()
            assert 'HALT instruction, PC: 000000' in output,(path,output[-500:])
            for label in labels:
                assert re.search(r'^CHECK '+label+r'\s*\n0*%o:\s+000000000000\s*$'%addr[label],output,re.M),(path,label,output[-500:])
        if opt=='O0':
            assert command(linkargs([],path/'missing.dxr',path/'missing.map'),'missing.log')!=0,path
            assert command(linkargs([dirs[143-bits]/archive],path/'wrong.dxr',path/'wrong.map'),'wrong.log')!=0,path
            assert 'ABI' in (path/'wrong.log').read_text(),path
        print('PASS',bits,opt,name,flush=True)
        return True
    tasks=[(bits,opt,case) for bits in (71,72) for opt in ('O0','O1','O2','Os') for case in CASES]
    with ThreadPoolExecutor(max_workers=args.jobs) as ex: results=list(ex.map(run,tasks))
    print('%d/%d archive configurations PASS (%s); 20 negative links rejected'%(sum(results),len(tasks),args.emulator),flush=True)
    return int(not all(results))


if __name__=='__main__':
    raise SystemExit(main())
