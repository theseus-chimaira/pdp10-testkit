#!/usr/bin/env python3
"""Exercise the actual pre-shortening elision pass on detached RTL chains."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess

CC_HASH = '075d8ff7001339ceb99122fa21c3638b5ab26421d4d8578d0eaf476f76432356'
FORMS = [('mask',59),('zero_qi',205),('zero_hi',206),('zero_si',207),
         ('sign_qi',209),('sign_hi',211),('sign_si',212)]
CONTEXTS = ['known','unknown','label','barrier','deleted','overwrite','partial','frame','ac0','chain','jump','asm']


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def script(arch,bits,opt):
    return r'''set pagination off
set confirm off
break pdp10_elide_extensions
run -quiet -march=ARCH -mlong-long-BITSbit -OPT seed.c -o seed.s
disable 1
python
import gdb
def v(s):return gdb.parse_and_eval(s)
def cmd(s):gdb.execute(s,to_string=True)
saved=int(v('(void*)get_insns()'))
for name,code in FORMS:
    for context in CONTEXTS:
        cmd('call start_sequence()')
        reg=0 if context=='ac0' else 4
        cmd('set $r=gen_rtx_REG(SImode,%d)'%reg)
        cmd('set $unknown=gen_rtx_REG(SImode,7)')
        cmd('set $known=gen_rtx_CONST_INT(VOIDmode,1)')
        value='$unknown' if context=='unknown' else '$known'
        cmd('set $def=emit_insn(gen_rtx_fmt_ee(SET,VOIDmode,$r,%s))'%value)
        if context=='label':cmd('call emit_label(gen_label_rtx())')
        if context=='barrier':cmd('call emit_barrier()')
        if context=='jump':
            cmd('set $label=gen_label_rtx()')
            cmd('call emit_jump_insn(gen_jump($label))')
        if context=='asm':
            cmd('call emit_insn(gen_rtx_fmt_s(ASM_INPUT,VOIDmode,"jfcl"))')
        if context=='deleted':cmd('set $def->volatil=1')
        if context=='overwrite':
            cmd('call emit_insn(gen_rtx_fmt_ee(SET,VOIDmode,$r,$unknown))')
        if context=='partial':
            cmd('set $q=gen_rtx_REG(QImode,%d)'%reg)
            cmd('call emit_insn(gen_rtx_fmt_ee(SET,VOIDmode,$q,$known))')
        if name=='mask':
            cmd('set $src=gen_rtx_fmt_ee(AND,SImode,$r,gen_rtx_CONST_INT(VOIDmode,262143))')
        elif name.endswith('_si'):
            kind=13 if name.startswith('sign') else 14
            cmd('set $src=gen_rtx_fmt_Ei(UNSPEC,SImode,gen_rtvec(2,$r,gen_rtx_CONST_INT(VOIDmode,27)),%d)'%kind)
        else:
            mode='QI' if name.endswith('_qi') else 'HI'
            cmd('set $n=gen_rtx_REG(%smode,%d)'%(mode,reg))
            op='SIGN_EXTEND' if name.startswith('sign') else 'ZERO_EXTEND'
            cmd('set $src=gen_rtx_fmt_e(%s,SImode,$n)'%op)
        cmd('set $test=emit_insn(gen_rtx_fmt_ee(SET,VOIDmode,$r,$src))')
        got=int(v('(int)recog($test->fld[3].rtx,$test,(int*)0)'))
        if got!=code:raise ValueError((name,context,'unexpected code',got,code))
        if context=='frame':cmd('set $test->frame_related=1')
        if context=='chain':
            cmd('set $test2=emit_insn(gen_rtx_fmt_ee(SET,VOIDmode,$r,$src))')
        cmd('call pdp10_elide_extensions(get_insns())')
        actual=int(v('$test->volatil'))
        second=int(v('$test2->volatil')) if context=='chain' else -1
        expect=int(context in ('known','chain'))
        print('CASE',name,context,got,actual,second,expect)
        if actual!=expect or (context=='chain' and second!=1):
            raise ValueError((name,context,actual,second,expect))
        cmd('call end_sequence()')
        if int(v('(void*)get_insns()'))!=saved:raise ValueError('live chain changed')
print('DONE',len(FORMS)*len(CONTEXTS))
end
continue
'''.replace('ARCH',arch).replace('BITS',str(bits)).replace('OPT',opt).replace('FORMS',repr(FORMS)).replace('CONTEXTS',repr(CONTEXTS))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    a.work.mkdir()
    cc=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    if sha(cc)!=CC_HASH:raise ValueError('compiler identity')

    def test(profile):
        arch,bits,opt=profile
        name='%s-%d-%s'%profile
        d=a.work/name
        d.mkdir()
        (d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n')
        (d/'probe.gdb').write_text(script(arch,bits,opt))
        r=dict(profile=name,status='FAIL')
        try:
            subprocess.run([cc,'-quiet','-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'seed.c','-o','plain.s'],cwd=d,check=True,timeout=60)
            with (d/'gdb.log').open('wb') as f:
                subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
            log=(d/'gdb.log').read_text()
            rows=[l.split()[1:] for l in log.splitlines() if l.startswith('CASE ')]
            if 'exited normally' not in log or 'DONE %d'%(len(FORMS)*len(CONTEXTS)) not in log:
                raise ValueError('incomplete probe')
            if len(rows)!=len(FORMS)*len(CONTEXTS) or sha(d/'seed.s')!=sha(d/'plain.s'):
                raise ValueError('extent or seed output')
            r.update(status='PASS',cases=len(rows),rows=rows,log_sha256=sha(d/'gdb.log'))
        except Exception as e:r['error']=str(e)
        print(name,r['status'],r.get('error',''),flush=True)
        return r

    jobs=[(arch,bits,opt) for arch in ('base','pdp6') for bits in (71,72) for opt in ('O0','O2')]
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(test,jobs))
    report=dict(schema='gcc-pdp6-extension-elision-v284',cc1_sha256=CC_HASH,script_sha256=sha(__file__),profiles=rows,cases=sum(r.get('cases',0) for r in rows))
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    if not all(r['status']=='PASS' for r in rows):raise SystemExit(1)
    print('PASS',report['cases'],'cases')


if __name__=='__main__':main()
