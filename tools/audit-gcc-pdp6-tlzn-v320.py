#!/usr/bin/env python3
"""Isolate TLZN printer behavior with both specified branch lengths."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-control-roots-v320.py'))
sha,require=V['sha'],V['require']


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();a.work.mkdir()
    cc=a.prefix/V['T']['LIB'];require(sha(cc)==V['CC'],'compiler')
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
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
        require('BEFORE 0 390 %d'%length in t,'recognition/length context')
        r=dict(cell=d.name,arch=arch,bits=bits,branch_length=length,row=row,log_sha256=sha(log),script_sha256=sha(d/'probe.gdb'))
        if length==2:
            require(p.returncode and 'Internal compiler error in pdp10_print_operand' in t and '(code_label' in t,'long printer')
            r['status']='TARGET_PRINTER_ICE'
        else:
            require(p.returncode==0 and 'CASE 0 390' in t and 'exited normally' in t,'short printer')
            asm=d/'seq-000.s';seq=asm.read_text().strip();r['sequence_sha256']=sha(asm)
            # The RTL mask is a full 36-bit left-half mask. TLZN must
            # encode exactly the low 18 bits of mask >> 18 in Y.
            require(seq.startswith('tlzn 1,'),'short opcode')
            field=int(seq.split(',')[1],8)
            require((field&((1<<36)-1))==row['n']<<18,'full word incorrectly emitted')
            src=d/'oracle.s';src.write_text('.text\n.globl main\nmain:\n'+seq+'\n popj 17,\n')
            log=d/'assemble.log';obj=d/'oracle.dobj'
            with log.open('xb') as f:
                q=subprocess.run([a.prefix/'bin/das','-c','-o',obj,src],env=env,stdout=f,stderr=subprocess.STDOUT,timeout=30)
            r.update(status='TARGET_MASK_MISMATCH',printed_y=field,expected_y=row['n'],assembler_rc=q.returncode,assembly_log_sha256=sha(log),source_sha256=sha(src))
            if q.returncode==0:
                O=V['T']['O'];word=O['object_data'](O['words'](obj))['text'][0]
                require(word>>27==0o627 and (word&0o777777)!=row['n'],'encoded mask')
                r.update(object_sha256=sha(obj),encoded_y=word&0o777777,encoded_word='%012o'%word)
        print(d.name,r['status'],r.get('assembler_rc',''),flush=True)
        return r
    with ThreadPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(run,[(a,b,l,r) for a in ('base','pdp6') for b in (71,72) for l in (1,2) for r in rows]))
    require(len(results)==24 and sum(x['status']=='TARGET_PRINTER_ICE' for x in results)==12,'extent')
    report=dict(schema='gcc-pdp6-tlzn-v320',cc1_sha256=sha(cc),script_sha256=sha(__file__),control_script_sha256=sha(ROOT/'tools/test-gcc-pdp6-control-roots-v320.py'),results=results)
    with a.output.open('x') as out:json.dump(report,out,indent=2,sort_keys=True);out.write('\n')


if __name__=='__main__':main()
