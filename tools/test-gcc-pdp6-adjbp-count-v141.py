#!/usr/bin/env python3
"""Probe actual cc1 constant ADJBP folding using an integer oracle.

The full signed count range is an RTL-level contract, not a claim that
out-of-object C pointer arithmetic is defined. The test also checks
ordinary C regressions independently in both PDP-6 emulators.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
REG = ROOT/'tests/semantic/regression'
SUPPORT = [ROOT/'support'/n for n in ('crt0-upstream-v1.s','exit-v1.s','abort-v1.s')]
FIXTURES = [REG/n for n in ('pdp10-byte-pointer-torture-v1.c',
    'gcc-packed-logical-adjbp-signed-v128.c', 'gcc-packed-logical-adjbp-exact32-v128.c',
    'gcc-packed-pointer-continuous-v60c.c','gcc-packed-pointer-words-v60c.c',
    'gcc-same-base-pointer-units-v60x.c')]
MASK = (1<<36)-1
COUNTS = (-(1<<35), -(1<<35)+1, -(1<<32)-1, -(1<<32),
          -(1<<31)-1, -(1<<31), -(1<<31)+1, -37, -6,-1,0,1,6,37,
          (1<<31)-1,1<<31,(1<<32)-1,1<<32,(1<<32)+1,(1<<35)-1)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def require(ok,message):
    if not ok: raise ValueError(message)


def encoded(width, slot, address):
    return ((36-(slot+1)*width)*64+width)*(1<<24)+(address&0o777777)


def oracle(width, slot, address, count):
    words, rest = divmod(slot+count, 36//width)
    return encoded(width,rest,address+words)


def probe(cc1, work, arch, bits, old):
    name = '%s-%s-%d'%('old' if old else 'new',arch,bits)
    script = work/(name+'.gdb'); source=work/'probe-v141.c'
    lines=['set pagination off','set confirm off','break rest_of_compilation',
           'run -quiet -march=%s -mlong-long-%dbit -munextended -O2 %s -o %s'%
           (arch,bits,source,work/(name+'.s')),
           'set $sym=gen_rtx_SYMBOL_REF(SImode,"probe_v141")']
    expected={}
    def cint(x): return 'gen_rtx_CONST_INT(VOIDmode,%dLL)'%x
    def ptr(x): return 'gen_rtx_CONST(SImode,gen_rtx_PLUS(SImode,$sym,%s))'%cint(x)
    def check(key, expr, want):
        expected[key]=want;lines.append('printf "CHECK %s %%d\\n", (int)(%s)'%(key,expr))
    # Full matrix on the primary local profile; representative slots on
    # the remaining profiles. Exercise signed and raw bit encodings.
    if old:
        cases=[(w,0,100,n) for w in (1,6,7) for n in (-(1<<32)-1,(1<<32)+1,(1<<35)-1)]
    else:
        cases=[(w,s,100,n) for w in (1,6,7,8,9,16,18)
               for s in (range(36//w) if (arch,bits)==('pdp6',71) else sorted({0,36//w-1}))
               for n in COUNTS]
    for i,(w,s,a,n) in enumerate(cases):
        lines += ['set $p='+ptr(encoded(w,s,a)), 'set $a='+cint(n),
                  'set $x=gen_rtx_UNSPEC(SImode,gen_rtvec(2,$p,$a),UNSPEC_ADJBP)',
                  'set $r=pdp10_simplify_unspec($x,0)',
                  'set $e='+ptr(oracle(w,s,a,n))]
        # Old controls record, rather than assume, the exact mismatches.
        check('fold_%d'%i,'$r != 0 && rtx_equal_p($r,$e)',1)
    if not old:
        # Integer CONST_DOUBLE is accepted on hosts that need two limbs;
        # construct it directly even on the current wide host. Raw bit
        # encodings must agree with signed ones, and zero must be identity.
        for i,n in enumerate(COUNTS):
            lines += ['set $p='+ptr(encoded(7,3,200)),
                      'set $a='+cint(n&MASK),
                      'set $x=gen_rtx_UNSPEC(SImode,gen_rtvec(2,$p,$a),UNSPEC_ADJBP)',
                      'set $r=pdp10_simplify_unspec($x,0)',
                      'set $e='+ptr(oracle(7,3,200,n))]
            check('raw_%d'%i,'$r != 0 && rtx_equal_p($r,$e)',1)
        # Reject noncanonical local slots, invalid S and a register count
        # for which no preceding instruction is available.
        for i,(ps,adj) in enumerate(((0,1),(7,1),(63,1),((30*64+6),None))):
            lines += ['set $p='+ptr(ps*(1<<24)+100),
                      'set $a='+('gen_rtx_REG(SImode,3)' if adj is None else cint(adj)),
                      'set $x=gen_rtx_UNSPEC(SImode,gen_rtvec(2,$p,$a),UNSPEC_ADJBP)']
            check('reject_%d'%i,'pdp10_simplify_unspec($x,0)==0',1)
    script.write_text('\n'.join(lines)+'\n',encoding='ascii')
    run=subprocess.run(['gdb','-nx','-batch','-x',script,cc1],stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,text=True,timeout=240)
    (work/(name+'.log')).write_text(run.stdout)
    require(run.returncode==0,'GDB failure '+name)
    actual={k:int(v) for k,v in re.findall(r'^CHECK (\w+) (-?\d+)$',run.stdout,re.M)}
    require(actual.keys()==expected.keys(),'missing probe '+name)
    mismatch=[k for k in expected if actual[k]!=expected[k]]
    if old:require(len(mismatch)>0,'old defect not reproduced')
    else:require(not mismatch,'fold mismatch '+name+' '+str(mismatch[:15]))
    print(name,len(actual),'checks;',len(mismatch),'mismatches',flush=True)
    return dict(name=name,arch=arch,bits=bits,old=old,checks=actual,mismatches=mismatch,
                case_inputs=cases,script_sha256=sha(script))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('old-prefix','prefix','work'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();old,new,work=(v.resolve() for v in (a.old_prefix,a.prefix,a.work))
    work.mkdir(parents=True,exist_ok=False)
    cc1=lambda p:p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    prior=json.loads((ROOT/'manifests/PDP6-GCC-MD-INVENTORY-20261205-V140.json').read_text())
    require(sha(cc1(old))==prior['cc1_sha256'] and sha(cc1(new))!=sha(cc1(old)),'wrong compiler pair')
    (work/'probe-v141.c').write_text('int f(int x){return x+1;}\n',encoding='ascii')
    profiles=[probe(cc1(old),work,'pdp6',71,True)]
    for arch,bits in itertools.product(('base','pdp6'),(71,72)):
        profiles.append(probe(cc1(new),work,arch,bits,False))
    def replay(task):
        src,bits,arch,opt=task;name='%s-%d-%s-%s'%(src.stem,bits,arch,opt)
        d=work/name;d.mkdir();abi='-mlong-long-%dbit'%bits;env=dict(os.environ,PDP10_PREFIX=str(new))
        result=dict(name=name,fixture=src.name,bits=bits,arch=arch,opt=opt,status='FAIL',checks=[])
        with (d/'run.log').open('w') as log:
            try:
                for tag,prefix in (('before',old),('after',new)):
                    asm=d/(tag+'.s')
                    subprocess.run([prefix/'bin/pdp10-dec-none-gcc','-march='+arch,abi,'-'+opt,
                        '-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),'-I'+str(ROOT/'support/include'),
                        '-S',src,'-o',asm],cwd=d,env=dict(os.environ,PDP10_PREFIX=str(prefix)),
                        stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
                    result[tag+'_sha256']=sha(asm)
                result['identical']=result['before_sha256']==result['after_sha256']
                for emu in ('aap','simh'):
                    subprocess.run([new/'bin/p10run','--machine','pdp6','--emulator',emu,'--gcc-extra',abi,
                        '--gcc-extra','-march='+arch,'--mode','deposit','--exec-mode','step','--step-limit','10000000',
                        '--timeout','30','--workdir',d/emu,'--name','adjcount-v141','--expect','__test_exit=0',
                        '--expect','fail_id=0',SUPPORT[0],d/'after.s',*SUPPORT[1:]],env=env,stdout=log,
                        stderr=subprocess.STDOUT,check=True,timeout=45)
                    result['checks'].append(emu)
                result['status']='PASS'
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as e:result['error']=str(e)
        print(name,result['status'],flush=True);return result
    tasks=list(itertools.product(FIXTURES,(71,72),('base','pdp6'),('O0','O2','Os')))
    with ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(replay,tasks))
    evidence=dict(schema='gcc-pdp6-adjbp-count-v141',old_cc1_sha256=sha(cc1(old)),cc1_sha256=sha(cc1(new)),
        tool_sha256=sha(Path(__file__)),fixture_sha256={f.name:sha(f) for f in FIXTURES},
        support_sha256={f.name:sha(f) for f in SUPPORT},profiles=profiles,results=results,
        tools_sha256={n:sha(new/'bin'/n) for n in ('pdp10-dec-none-gcc','pdp10-dec-none-as','p10run','dlink','pdp6','pdp6-aap','pdp6-aap-batch-v1')})
    with (work/'results-v141.json').open('x',encoding='ascii') as f:json.dump(evidence,f,indent=2,sort_keys=True);f.write('\n')
    print('%d/%d cells; %d guest checks; %d assembly identical'%(sum(r['status']=='PASS' for r in results),len(results),sum(len(r['checks']) for r in results),sum(r.get('identical',False) for r in results)))
    return 0 if all(r['status']=='PASS' for r in results) else 1


if __name__=='__main__':raise SystemExit(main())
