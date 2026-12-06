#!/usr/bin/env python3
"""Direct RTL count and construction controls for v141a.

The large counts describe target arithmetic, not defined C object
arithmetic. Inspect actual compiler-generated RTL, not a copied helper.
"""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import re
import runpy
import subprocess

HERE=Path(__file__).resolve().parent
R=runpy.run_path(str(HERE/'test-gcc-pdp6-adjbp-count-v141.py'))
COUNTS, MASK, encoded, oracle, require = (R[k] for k in ('COUNTS','MASK','encoded','oracle','require'))


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def probe(prefix, work, arch, bits, old=False):
    cc1=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    name='%s-%s-%d'%('old' if old else 'new',arch,bits)
    script=work/(name+'.gdb')
    lines=['set pagination off','set confirm off','break rest_of_compilation',
           'run -quiet -march=%s -mlong-long-%dbit -munextended -O2 %s -o %s'%
           (arch,bits,work/'probe-v141a.c',work/(name+'.s')),
           'set $sym=gen_rtx_SYMBOL_REF(SImode,"probe_v141a")']
    expected={}; emissions={}
    def cint(x):return 'gen_rtx_CONST_INT(VOIDmode,%dLL)'%x
    def ptr(x):return 'gen_rtx_CONST(SImode,gen_rtx_PLUS(SImode,$sym,%s))'%cint(x)
    def check(key,expr,want=1):
        expected[key]=want;lines.append('printf "CHECK %s %%d\\n", (int)(%s)'%(key,expr))
    if old:
        lines += ['set $p='+cint(encoded(6,0,100)), 'set $a='+cint(6),
                  'set $r=pdp10_expand_addbp_units(6,0,$p,$a)']
        check('numeric_regression','rtx_equal_p($r,%s)'%cint(encoded(6,0,101)),0)
    else:
        for i,n in enumerate(COUNTS):
            lines += ['set $p='+ptr(encoded(7,3,200)),
                      'set $a=gen_rtx_CONST_DOUBLE(VOIDmode,%dLL,0)'%(n&MASK),
                      'set $x=gen_rtx_UNSPEC(SImode,gen_rtvec(2,$p,$a),UNSPEC_ADJBP)',
                      'set $r=pdp10_simplify_unspec($x,0)']
            check('double_%d'%i,'$r != 0 && rtx_equal_p($r,%s)'%ptr(oracle(7,3,200,n)))
        lines += ['set $a=gen_rtx_CONST_DOUBLE(DFmode,1,0)',
                  'set $x=gen_rtx_UNSPEC(SImode,gen_rtvec(2,$p,$a),UNSPEC_ADJBP)']
        check('reject_float','pdp10_simplify_unspec($x,0)==0')
        for i,(w,n) in enumerate(itertools.product((1,6,7,8,9,16,18),(-6,-1,0,1,6,(1<<31)+1))):
            # Exact whole-word counts, including large quotients. Keep
            # numeric addresses away from wrap for small controls; the
            # absolute raw-word contract is separate from typed wrap.
            count=n*(36//w); value=encoded(w,0,100)
            if not -(1<<35)<=count<(1<<35):continue
            for typ,pointer,want in (('numeric',cint(value),cint((value+n)&MASK)),
                                     ('symbolic',ptr(value),ptr(oracle(w,0,100,count)))):
                lines += ['set $p='+pointer,'set $a='+cint(count),
                          'set $r=pdp10_expand_addbp_units(%d,0,$p,$a)'%w]
                check('%s_%d'%(typ,i),'$r != 0 && rtx_equal_p($r,%s)'%want)
        for i,(w,n) in enumerate(itertools.product((1,6,7,9),(-(1<<35)+1,-(1<<32)-1,(1<<32)+1,(1<<35)-1))):
            q,r=divmod(n,36//w)
            if not q or not r:continue
            key='emit_%d'%i
            lines += ['set $p='+ptr(encoded(w,0,100)),'set $a='+cint(n),
                      'call start_sequence()','set $dst=gen_reg_rtx(SImode)',
                      'set $res=pdp10_expand_addbp_units(%d,$dst,$p,$a)'%w,
                      'printf "BEGIN %s\\n"'%key,'call debug_rtx_list(get_insns(),50)',
                      'printf "END %s\\n"'%key,'call end_sequence()']
            emissions[key]=(encoded(w,0,100+q),r)
    script.write_text('\n'.join(lines)+'\n',encoding='ascii')
    p=subprocess.run(['gdb','-nx','-batch','-x',script,cc1],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=120)
    (work/(name+'.log')).write_text(p.stdout)
    require(p.returncode==0,'gdb failure '+name)
    actual={k:int(v) for k,v in re.findall(r'^CHECK (\w+) (-?\d+)$',p.stdout,re.M)}
    require(actual==expected,'direct check mismatch '+name+' '+str([k for k in expected if actual.get(k)!=expected[k]][:10]))
    for key,(value,rest) in emissions.items():
        b=re.search(r'^BEGIN '+key+r'\n(.*?)^END '+key+r'$',p.stdout,re.M|re.S)
        require(b is not None,'missing emission '+key)
        s=b.group(1)
        require(re.search(r'\(const_int '+str(value)+r'\s',s) is not None and
                len(re.findall(r'\(unspec:SI\[',s))==rest and
                len(re.findall(r'\(insn ',s))==rest+1,'incorrect constant adjustment '+key)
    print(name,len(actual),'direct checks;',len(emissions),'emission checks',flush=True)
    return dict(name=name,cc1_sha256=sha(cc1),checks=actual,emissions=emissions,script_sha256=sha(script))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('rejected-prefix','prefix','work'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();work=a.work.resolve();work.mkdir(parents=True,exist_ok=False)
    (work/'probe-v141a.c').write_text('int f(int x){return x+1;}\n',encoding='ascii')
    results=[probe(a.rejected_prefix.resolve(),work,'pdp6',71,True)]
    results += [probe(a.prefix.resolve(),work,arch,bits) for arch,bits in itertools.product(('base','pdp6'),(71,72))]
    result=dict(schema='gcc-pdp6-adjbp-construct-v141a',tool_sha256=sha(Path(__file__)),profiles=results,
                oracle_tool_sha256=sha(HERE/'test-gcc-pdp6-adjbp-count-v141.py'))
    with (work/'results-v141a.json').open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')


if __name__=='__main__':main()
