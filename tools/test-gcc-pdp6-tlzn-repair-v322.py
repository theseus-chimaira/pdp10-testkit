#!/usr/bin/env python3
"""Check both TLZN branch layouts with exact mask and guest result oracles."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-control-roots-v320.py'))
R=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-combined-repair-v322.py'))
sha,require=V['sha'],V['require']
O=V['T']['O'];C,L,guest=V['C'],V['L'],V['guest']


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();a.work.mkdir()
    cc=a.prefix/V['T']['LIB'];require(sha(cc)==R['CC'],'compiler')
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    rows=[r for r in V['cases']() if r['code']==390]
    def run(job):
        arch,bits,length,row=job;d=a.work/('%s-%d-%d-%o'%(arch,bits,length,row['n']));d.mkdir()
        (d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n')
        s=V['script'](arch,bits,[row])
        s=s.replace("    uid=int(v('$i->fld[0].rtint'))", "    length=%d\n    uid=int(v('$i->fld[0].rtint'))"%length)
        (d/'probe.gdb').write_text(s)
        log=d/'gdb.log'
        with log.open('xb') as f:
            p=subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=60)
        t=log.read_text()
        r=dict(cell=d.name,arch=arch,bits=bits,branch_length=length,row=row,log_sha256=sha(log),script_sha256=sha(d/'probe.gdb'),status='FAIL')
        try:
            require(p.returncode==0 and 'BEFORE 0 390 %d'%length in t and 'CASE 0 390' in t and 'exited normally' in t,'recognition/length context')
            asm=d/'seq-000.s';seq=asm.read_text().strip();r['sequence_sha256']=sha(asm)
            lines=seq.splitlines();require(len(lines)==length,'word count')
            require(lines[0].split()[0]==('tlzn' if length==1 else 'tlze'),'opcode')
            require(int(lines[0].split(',')[1],8)==row['n'],'mask')
            text,n=V['harness'](row,seq,False)
            src=d/'oracle.s';src.write_text(text);objs=[]
            for j,f in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
                obj=d/('%d.dobj'%j);L['run']([a.prefix/'bin/das','-c','-o',obj,f],d/('%d-as.log'%j),env);objs.append(obj)
            words=O['object_data'](O['words'](objs[1]))['text']
            op=0o627 if length==1 else 0o623
            matches=[x for x in words if x>>27==op]
            require(len(matches)==n and all((x&0o777777)==row['n'] for x in matches),'encoded mask')
            L['run']([a.prefix/'bin/dlink','--integer-abi='+str(bits),'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objs],d/'link.log',env)
            addr,link=C['replay'](objs,{},d,(),False)
            logs=guest(a.prefix/'bin',d,addr,env,(0,0),False)
            r.update(status='PASS',checks=n,source_sha256=sha(src),objects=[sha(o) for o in objs],**link,**logs)
        except Exception as e:r['error']=str(e)
        print(d.name,r['status'],r.get('error',''),flush=True)
        return r
    with ThreadPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(run,[(a,b,l,r) for a in ('base','pdp6') for b in (71,72) for l in (1,2) for r in rows]))
    report=dict(schema='gcc-pdp6-tlzn-repair-v322',cc1_sha256=sha(cc),script_sha256=sha(__file__),results=results)
    with a.output.open('x') as out:json.dump(report,out,indent=2,sort_keys=True);out.write('\n')
    require(len(results)==24 and all(x['status']=='PASS' for x in results),'TLZN regression')


if __name__=='__main__':main()
