#!/usr/bin/env python3
"""Execute actual v412 backend-printer fragments, before and after matching.

The harness supplies initial state, independent word-value oracles and a
branch-fallthrough sentinel. Only local label names are changed in emitted
fragments. Dead registers and scalar-char padding are not observed.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[1]
MASK = (1 << 36) - 1
HALF = (1 << 18) - 1
CODES = {496,497,503,597,598,599,601,602,604,612,617,619,620,623}

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def octword(x):
    return '0%o' % (x & MASK)

def oracle(code, value):
    """Return initialization and independent result checks."""
    before = ['movei 4,slot','move 1,['+octword(value)+']',
              'move 2,[0123456701234]','move 3,[0765432107654]',
              'setzb 5,5','move 6,[%s]' % octword(value),
              'movem 6,slot']
    after = []
    def check(reg, expected):
        after.extend(['came %s,[%s]' % (reg, octword(expected)), 'jrst failure'])
    def mem(expected, low=None):
        after.append('move 6,slot')
        if low is not None:
            after.append('andi 6,'+octword(low))
        check('6',expected)
    if code == 496:
        # QI scalar slots consume nine value bits; upper padding is
        # deliberately unspecified by the backend's narrow-slot contract.
        mem(value & 511,511)
    elif code == 503:
        before.extend(['move 6,['+octword(value)+']','movem 6,1(4)',
                       'move 6,['+octword((value^511)&MASK)+']','movem 6,4(4)'])
        check('1',value&511)
    elif code == 497:
        before.extend(['move 6,[0654321123456]','movem 6,slot'])
        mem((int('654321',8)<<18)|(value & HALF))
    elif code in (597,598):
        check('1',value)
    elif code == 599:
        mem(int('123456701234',8));check('2',value)
    elif code == 601:
        check('1',(456<<18)|123)
    elif code == 602:
        check('2',(123<<18)|124)
    elif code == 604:
        before.extend(['move 7,017','hrrzi 6,(7)','addi 6,2'])
        after.extend(['came 2,6','jrst failure','came 7,017','jrst failure'])
    elif code in (612,617,619,620):
        new=(value+(-1 if code==620 else 1)) & MASK
        mem(new)
        if code==612:check('2',new)
        if code in (619,620):check('3',new)
        if code!=612:check('5',int(new==0))
    elif code == 623:
        check('1',value-1);check('5',0)
    else:
        raise ValueError(code)
    return before,after

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for key in ('prefix','probe','work','output'):
        ap.add_argument('--'+key,type=Path,required=True)
    a=ap.parse_args()
    p,probe,w=(x.resolve() for x in (a.prefix,a.probe,a.work));w.mkdir()
    cc=p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    csha=sha(cc)
    if csha!='10e98a81038651c8564a768a3d7080d9f6ed599df7b5543192dada172f589720':
        raise ValueError('wrong candidate')
    report=json.loads((probe.parent/'probe-v422.json').read_text())
    assert report['compiler_sha256']==csha
    env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','CPATH','C_INCLUDE_PATH'):
        env.pop(k,None)
    support=[ROOT/'support'/n for n in ('crt0-upstream-v1.s','exit-v1.s','abort-v1.s')]
    jobs=[]
    for row in report['rows']:
        cpu,bits=row['cpu'],row['bits']
        trace=probe/('%s-%d'%(cpu,bits))/'trace.log'
        assert sha(trace)==row['trace_sha256']
        fragments={(int(c),int(s)):body for c,s,body in re.findall(r'V410 ASM BEGIN (\d+) (\d+)\n(.*?)V410 ASM END \1 \2\n',trace.read_text(),re.S)}
        split=re.search(r'V414 SPLIT BEGIN\n(.*?)V414 SPLIT END\n',trace.read_text(),re.S)
        assert split is not None
        fragments[503,1]=split[1]
        # Independent reference word extraction, not an unsplittable
        # original instruction. The post-split body is the actual printer.
        fragments[503,0]='\tmove 1,1(4)\n\tandi 1,0777\n'
        wanted=CODES-({612} if cpu=='base' else set())
        assert set(fragments)=={(c,s) for c in wanted for s in (0,1)}
        for side in (0,1):
            d=w/('%s-%d-%d'%(cpu,bits,side));d.mkdir()
            lines=['.text','.global main','main:']
            cases=[]
            for code in sorted(wanted):
                values=(0,1,-1,1<<35,(1<<35)-1,int('654321012345',8))
                for value in values:
                    # Pointer cancellation only has a defined mathematical
                    # shift inverse when the original pointer value fits.
                    # The target's nop UNSPEC contract is tested directly.
                    num=len(cases)+1000
                    before,after=oracle(code,value)
                    lines+=['\tmovei 7,'+octword(code),'\tmovem 7,fail_id']
                    lines+=['\t'+x for x in before]
                    body=re.sub(r'%L\d+', '%L'+str(num), fragments[code,side])
                    lines+=body.splitlines()
                    lines+=['\t'+x for x in after]
                    cases.append({'code':code,'value':value&MASK,'fragment':fragments[code,side]})
            lines+=['\tsetzm fail_id','\tsetzb 1,1','\tpopj 17,','failure:',
                    '\tmove 1,fail_id','\tpopj 17,','.bss','.global fail_id',
                    'fail_id:','\t.block 1','slot:','\t.block 5']
            asm=d/'residual-v423.s';asm.write_text('\n'.join(lines)+'\n')
            jobs.append((cpu,bits,side,d,asm,cases))
    def run(job):
        cpu,bits,side,d,asm,cases=job
        row=dict(cpu=cpu,bits=bits,side=side,cases=cases,assembly_sha256=sha(asm),models={})
        for model in ('aap','simh'):
            out=d/model
            cmd=[p/'bin/p10run','--machine','pdp6','--emulator',model,'--mode','deposit','--exec-mode','step','--step-limit','1000000','--timeout','20','--workdir',out,'--name','residual-v423','--expect','__test_exit=0','--expect','fail_id=0','--gcc-extra','-march='+cpu,'--gcc-extra','-mlong-long-%dbit'%bits,support[0],asm,*support[1:]]
            proc=subprocess.run(cmd,cwd=d,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=60)
            log=d/(model+'.log');log.write_text(proc.stdout)
            rep=out/'residual-v423.report.txt'
            row['models'][model]=dict(status='PASS' if proc.returncode==0 and rep.exists() and 'result=PASS' in rep.read_text() else 'FAIL',
                 log_sha256=sha(log),report_sha256=sha(rep) if rep.exists() else None,
                 image_sha256=sha(out/'residual-v423.dxr') if (out/'residual-v423.dxr').exists() else None,diagnostic=proc.stdout)
        print(cpu,bits,side,{k:v['status'] for k,v in row['models'].items()},flush=True)
        return row
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(run,jobs))
    result=dict(schema='gcc-pdp6-residual-guest-v423',compiler_sha256=csha,probe_sha256=sha(probe.parent/'probe-v422.json'),script_sha256=sha(__file__),rows=rows)
    with a.output.open('x') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    assert all(v['status']=='PASS' for r in rows for v in r['models'].values())
if __name__=='__main__':main()
