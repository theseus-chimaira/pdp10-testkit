#!/usr/bin/env python3
"""Run the native halfword alias regression with a selected staged cc1."""
import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import subprocess
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--root',type=Path,required=True)
p.add_argument('--cc1',type=Path,required=True)
p.add_argument('--source',type=Path,required=True)
p.add_argument('--work',type=Path,required=True)
a=p.parse_args();root=a.root.resolve();cc=a.cc1.resolve();src=a.source.resolve();out=a.work.resolve();out.mkdir();b=Path(os.environ['PDP10_PREFIX'])/'bin';stage='-B'+str(cc.parent)+'/'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert Path(subprocess.check_output([b/'pdp10-dec-none-gcc',stage,'-print-prog-name=cc1'],text=True).strip()).resolve()==cc
def job(j):
    arch,bits,opt=j; d=out/('%s-%d-%s'%j);d.mkdir();asm=d/'test.s';args=['-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-std=c99','-fno-builtin','-fno-common','-ffreestanding','-S'];r=dict(arch=arch,bits=bits,opt=opt,args=args)
    with (d/'compile.log').open('wb') as f:subprocess.run([b/'pdp10-dec-none-gcc',stage,*args,src,'-o',asm],stdout=f,stderr=subprocess.STDOUT,check=True,timeout=120)
    r['asm_sha256']=sha(asm);r['logs']={}
    for emu in ('aap','simh'):
        log=d/(emu+'.log')
        with log.open('wb') as f:subprocess.run([b/'p10run','--machine','pdp6','--emulator',emu,'--gcc-extra','-march='+arch,'--gcc-extra','-mlong-long-%dbit'%bits,'--mode','deposit','--exec-mode','step','--step-limit','4000000','--timeout','90','--workdir',d/emu,'--name','native18-alias-v671','--expect','__test_exit=0','--expect','fail_id=0','support/crt0.s',asm,'support/exit-v1.s','support/abort-v1.s'],cwd=root,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=120)
        assert 'PASS native18-alias-v671 on pdp6' in log.read_text();r['logs'][emu]=sha(log)
    print(j,'PASS',flush=True);return r
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as e:rows=list(e.map(job,[(a,b,o) for a in ('base','pdp6') for b in (71,72) for o in ('O0','O1','O2','Os')]))
(out/'report.json').write_text(json.dumps(dict(schema='gcc-native18-alias-v671',source_sha256=sha(src),compiler_sha256=sha(cc),rows=rows),indent=2,sort_keys=True)+'\n');print('PASS',len(rows)*2,'guest runs')
