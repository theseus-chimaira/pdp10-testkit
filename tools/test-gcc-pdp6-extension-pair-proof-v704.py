#!/usr/bin/env python3
"""Exercise the actual pre-shortening elision pass on detached RTL chains."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess

CC_HASH = '5ee58ccf291cc24f70fc3a1b5e88eb48d9551e35eaecdefd418bc8d041d23df3'
FORMS = [('pair',212)]
CONTEXTS = ['adjacent','notes','label','barrier','jump','asm','intervening','other_dst','other_src','frame_first','frame_second','deleted_second','ac0','different_width']


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def script(arch,bits,opt,ka10=None):
    active = arch != 'ka10' or ka10 == 'after'
    forms = "[('pair', int(v('CODE_FOR_sign_extendsi')))]" if ka10 else repr(FORMS)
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
        cmd('set $u=gen_rtx_REG(SImode,7)')
        cmd('set $def=emit_insn(gen_rtx_fmt_ee(SET,VOIDmode,$r,$u))')
        width=27 if context=='different_width' else 18
        cmd('set $src=gen_rtx_fmt_Ei(UNSPEC,SImode,gen_rtvec(2,$r,gen_rtx_CONST_INT(VOIDmode,%d)),13)'%width)
        cmd('set $test=emit_insn(gen_rtx_fmt_ee(SET,VOIDmode,$r,$src))')
        got=int(v('(int)recog($test->fld[3].rtx,$test,(int*)0)'))
        if got!=code:raise ValueError(('unexpected sign code',got))
        cmd('set $test->fld[4].rtint=%d'%got)
        actual_length=int(v('(int)get_attr_length($test)'))
        expect_length=1 if width==18 and int(v('optimize')) else 2
        if actual_length!=expect_length:raise ValueError(('length',actual_length,expect_length))
        if context=='notes':cmd('call emit_note(0,-1)')
        if context=='label':cmd('call emit_label(gen_label_rtx())')
        if context=='barrier':cmd('call emit_barrier()')
        if context=='jump':
            cmd('set $label=gen_label_rtx()')
            cmd('call emit_jump_insn(gen_jump($label))')
        if context=='asm':cmd('call emit_insn(gen_rtx_fmt_s(ASM_INPUT,VOIDmode,"jfcl"))')
        if context=='intervening':cmd('call emit_insn(gen_rtx_fmt_ee(SET,VOIDmode,$u,$r))')
        if context=='frame_first':cmd('set $test->frame_related=1')
        cmd('set $h=gen_rtx_REG(HImode,%d)'%(6 if context=='other_src' else reg))
        cmd('set $dst=gen_rtx_REG(SImode,%d)'%(6 if context=='other_dst' else reg))
        cmd('set $second=emit_insn(gen_rtx_fmt_ee(SET,VOIDmode,$dst,gen_rtx_fmt_e(ZERO_EXTEND,SImode,$h)))')
        if context=='frame_second':cmd('set $second->frame_related=1')
        if context=='deleted_second':cmd('set $second->volatil=1')
        cmd('call pdp10_elide_extensions(get_insns())')
        actual=int(v('$test->volatil'))
        expect=int(ACTIVE and int(v('optimize'))>0 and context in ('adjacent','notes'))
        print('CASE',name,context,got,actual,expect,actual_length)
        if actual!=expect:raise ValueError((name,context,actual,expect))
        if context!='deleted_second' and int(v('$second->volatil')):raise ValueError(('lost required zero extension',context))
        cmd('call end_sequence()')
        if int(v('(void*)get_insns()'))!=saved:raise ValueError('live chain changed')
print('DONE',len(FORMS)*len(CONTEXTS))
end
continue
'''.replace('ARCH',arch).replace('BITS',str(bits)).replace('OPT',opt).replace('FORMS',forms).replace('CONTEXTS',repr(CONTEXTS)).replace('ACTIVE',repr(active))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('cc1','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--ka10',choices=('before','after'),
                   help='include KA10, with adjacent-pair elimination disabled or enabled')
    p.add_argument('--expected-sha256',default=CC_HASH,
                   help='expected cc1 hash (historical compiler by default)')
    a=p.parse_args()
    a.work.mkdir()
    cc=a.cc1.resolve()
    if sha(cc)!=a.expected_sha256:raise ValueError('compiler identity')

    def test(profile):
        arch,bits,opt=profile
        name='%s-%d-%s'%profile
        d=a.work/name
        d.mkdir()
        (d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n')
        (d/'probe.gdb').write_text(script(arch,bits,opt,a.ka10))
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

    arches=('base','pdp6','ka10') if a.ka10 else ('base','pdp6')
    jobs=[(arch,bits,opt) for arch in arches for bits in (71,72) for opt in ('O0','O1','O2','Os')]
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(test,jobs))
    report=dict(schema='gcc-pdp6-extension-pair-proof-v704',cc1_sha256=a.expected_sha256,script_sha256=sha(__file__),profiles=rows,cases=sum(r.get('cases',0) for r in rows))
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    if not all(r['status']=='PASS' for r in rows):raise SystemExit(1)
    print('PASS',report['cases'],'cases')


if __name__=='__main__':main()
