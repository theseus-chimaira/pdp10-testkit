#!/usr/bin/env python3
"""Check pattern 30 lengths, including real packed-field metadata.

Both compilers must recognize the same RTL and print identical sequences.
The independent length oracle covers direct, indexed, pointer, indirect
and static packed fragment forms. No target assembly is emitted by the
length query itself.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[1]
T = runpy.run_path(str(ROOT / 'tools/test-gcc-pdp6-loadhi-context-r2-v263.py'))
V = runpy.run_path(str(ROOT / 'tools/audit-gcc-pdp6-length-rebind-v283.py'))
LIB = T['LIB']
OLD = '06592d1f89f43349701a12cbf3d855edc2042499e80d5391d9448c5f88686d97'
NEW = '20dde6e79feda5cbcbd9f182c45021613b4f5cb074261b43e2a5e0891470fc75'
POSITIONS = (1,8,9,17,18,27,35)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def cases():
    rows=[]
    for vol in (0,1):
        for align in (9,18,36):
            for shift in (1,9,17,19,27,35):
                rows.append(dict(code=30,shape='reg',a=4,align=align,shift=shift,vol=vol))
        for align in (9,36):
            for off in (-1,0,1,2,3):
                for shift in (19,27):
                    rows.append(dict(code=30,shape='indexed',a=4,align=align,off=off,shift=shift,vol=vol))
        for shape in ('constant','byteptr','history'):
            rows.append(dict(code=30,shape=shape,a=4,align=18,shift=27,vol=vol))
        for pos in POSITIONS:
            for frag in range(4):
                rows.append(dict(code=30,shape='packed',a=4,align=9,shift=27,vol=vol,pos=pos,frag=frag))
        for shape in ('component','indirect'):
            for off in ((0,) if shape=='component' else (-1,0,1)):
                rows.append(dict(code=30,shape=shape,a=4,align=9,shift=27,vol=vol,off=off))
    return rows


def expected(c):
    shape=c['shape']
    if shape=='packed':
        return 4 if (c['pos']+9*c['frag'])%36+9>36 else 1
    if shape=='indirect':
        return 3+int(c['off']!=0)
    if shape in ('component','byteptr','history'):
        return 1
    if c['shift']==27 and (shape=='reg' or (shape=='indexed' and c['off']==0)) and c['align'] in (9,36):
        return 1
    pos=0
    width=36-c['shift']
    if shape=='indexed' and c['align']==9:
        p=(c['off']%4)*9
        if p+width<=36:
            pos=p
    return 2 if pos==0 or pos+width==36 else 3


def source():
    s=[]
    for pos in POSITIONS:
        s.append(('struct layout_%d { unsigned before:%d; unsigned long word:36 '
                  '__attribute__((packed)); } __attribute__((packed)); '
                  'volatile struct layout_%d object_%d;')%(pos,pos,pos,pos))
    s.append('struct bytes { unsigned before:9; unsigned char byte; } __attribute__((packed)); volatile struct bytes byte_object;')
    s.append('unsigned f(unsigned x) { return x << 3; }')
    return '\n'.join(s)+'\n'


def script(arch,bits,rows):
    s=T['script'](arch,bits,rows)
    a=s.index("    cmd('set $a=gen_rtx_REG")
    b=s.index("    cmd('set $i=make_insn_raw",a)
    s=s[:a]+"""    cmd('set $a=gen_rtx_REG(SImode,%d)'%c['a'])
    shape=c['shape']
    cmd('set $addr=gen_rtx_REG(SImode,5)')
    if shape=='indexed':
        cmd('set $addr=plus_constant_wide($addr,%d)'%c['off'])
    elif shape=='constant':
        cmd('set $addr=gen_rtx_CONST_INT(VOIDmode,2560)')
    elif shape=='byteptr':
        cmd('set $sym=gen_rtx_fmt_s(SYMBOL_REF,SImode,(const char*)get_identifier("byte_object")->identifier.id.str)')
        cmd('set $addr=plus_constant_wide($sym,%d)'%((27<<30)|(9<<24)))
    elif shape=='packed':
        pos=c['pos']
        cmd('set $decl=lookup_name(get_identifier("object_%d"))'%pos)
        cmd('set $field=$decl->common.type->type.values->common.chain')
        actual=int(v('(long)int_bit_position($field)'))
        if actual!=pos:raise ValueError(('frontend position',pos,actual))
        cmd('set $sym=gen_rtx_fmt_s(SYMBOL_REF,SImode,(const char*)get_identifier("object_%d")->identifier.id.str)'%pos)
        cmd('set $addr=plus_constant_wide($sym,%d)'%((pos+8)//9+c['frag']))
    elif shape=='indirect':
        cmd('set $addr=gen_rtx_MEM(SImode,$addr)')
        if c['off']:cmd('set $addr=plus_constant_wide($addr,%d)'%c['off'])
    cmd('set $m=gen_rtx_MEM(SImode,$addr)')
    cmd('call set_mem_alias_set($m,1)')
    cmd('call set_mem_align($m,%d)'%c['align'])
    if int(v('$m->fld[1].rtmem->align'))!=c['align']:raise ValueError('alignment not represented')
    cmd('set $m->volatil=%d'%c['vol'])
    if shape=='packed':
        cmd('call set_mem_expr($m,$decl)')
        if int(v('(int)pdp10_static_packed_si_fragment($m,(long*)0,(int*)0,(rtx*)0)'))!=1:
            raise ValueError(('packed fragment not selected',c))
    elif shape in ('component','indirect'):
        cmd('set $decl=lookup_name(get_identifier("byte_object"))')
        cmd('set $field=$decl->common.type->type.values->common.chain')
        cmd('set $ref=build(COMPONENT_REF,$field->common.type,$decl,$field)')
        cmd('call set_mem_expr($m,$ref)')
    cmd('set $x=gen_rtx_fmt_ee(LSHIFTRT,SImode,$m,gen_rtx_CONST_INT(VOIDmode,%d))'%c['shift'])
    cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$a,$x)')
"""+s[b:]
    s=s.replace("    got=int(v('(int)recog", """    cmd('set $i->fld[1].rtx=(rtx)0')
    cmd('set $i->fld[2].rtx=(rtx)0')
    if shape=='history':
        cmd('set $sym=gen_rtx_fmt_s(SYMBOL_REF,SImode,(const char*)get_identifier("byte_object")->identifier.id.str)')
        cmd('set $known=plus_constant_wide($sym,%d)'%((27<<30)|(9<<24)))
        cmd('set $prev=make_insn_raw(gen_rtx_fmt_ee(SET,VOIDmode,$addr,$known))')
        cmd('set $prev->fld[1].rtx=(rtx)0')
        cmd('set $prev->fld[2].rtx=$i')
        cmd('set $i->fld[1].rtx=$prev')
    got=int(v('(int)recog""")
    # Open a file before asking for the length. Verify that asking twice
    # does not emit any text and does not change the actual RTL operands.
    s=s.replace("    cmd('set $t=get_insn_template", """    before=[int(v('(void*)recog_data.operand[%d]'%j)) for j in range(3)]
    length=int(v('(int)insn_default_length($i)'))
    if length!=int(v('(int)insn_default_length($i)')):raise ValueError('unstable length')
    if before!=[int(v('(void*)recog_data.operand[%d]'%j)) for j in range(3)]:raise ValueError('operand change')
    if int(v('(long)ftell($out)'))!=0:raise ValueError('length emitted text')
    cmd('set $t=get_insn_template""")
    s=s.replace("print('CASE',i,got,int(v('which_alternative')))","print('CASE',i,got,int(v('which_alternative')),length)")
    return s


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('old-prefix','new-prefix','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args()
    a.work.mkdir()
    require(sha(a.old_prefix/LIB)==OLD and sha(a.new_prefix/LIB)==NEW,'compiler identity')
    rows=cases()
    env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6'):env.pop(k,None)

    def task(profile):
        arch,bits=profile
        name='%s-%d'%profile
        r=dict(profile=name,status='FAIL')
        try:
            outputs=[]
            for tag,prefix in (('old',a.old_prefix),('new',a.new_prefix)):
                d=a.work/name/tag
                d.mkdir(parents=True)
                (d/'seed.c').write_text(source())
                (d/'probe.gdb').write_text(script(arch,bits,rows))
                with (d/'gdb.log').open('wb') as log:
                    subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',prefix/LIB],
                                   cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=300)
                log=(d/'gdb.log').read_text()
                require('exited normally' in log and 'DONE %d\n'%len(rows) in log,'probe incomplete')
                got=[list(map(int,l.split()[1:])) for l in log.splitlines() if l.startswith('CASE ')]
                rejected=[list(map(int,l.split()[1:])) for l in log.splitlines() if l.startswith('REJECT ')]
                require(len(got)+len(rejected)==len(rows),'probe extent')
                seq=[]
                for i,code,alt,length in got:
                    c=rows[i]
                    n=expected(c)
                    require(code==30 and alt==0 and length==(2 if tag=='old' else n),'length: '+str((i,c,length,n)))
                    x=(d/('seq-%03d.s'%i)).read_bytes()
                    require(len(V['instructions'](x))==n,'emitted length: '+str((i,c,x,n)))
                    seq.append((i,x))
                outputs.append((seq,rejected,sha(d/'seed.s')))
            require(outputs[0]==outputs[1],'printer or recognition changed')
            seq,rejected,_=outputs[0]
            accepted=[rows[i] for i,_ in seq]
            require(any(c['shape']=='packed' and expected(c)==4 for c in accepted),'no crossing packed case')
            require(any(c['shape']=='packed' and expected(c)==1 for c in accepted),'no contained packed case')
            r.update(status='PASS',cases=len(seq),rejected=rejected,shapes=sorted(set(c['shape'] for c in accepted)),crossing_cases=sum(c['shape']=='packed' and expected(c)==4 for c in accepted),length_counts={str(n):sum(expected(c)==n for c in accepted) for n in (1,2,3,4)},sequence_hashes=[hashlib.sha256(x).hexdigest() for i,x in seq])
        except Exception as exc:
            r['error']=str(exc)
        print(name,r['status'],r.get('cases',r.get('error')),flush=True)
        return r

    jobs=[(arch,bits) for arch in ('base','pdp6') for bits in (71,72)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(task,jobs))
    report=dict(schema='gcc-pdp6-memory-extract-length-v287',cc1_sha256=NEW,old_cc1_sha256=OLD,script_sha256=sha(__file__),profiles=results,cases=sum(r.get('cases',0) for r in results))
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    require(all(r['status']=='PASS' for r in results),'failed profiles retained')
    print('PASS',report['cases'],'cases per compiler')


if __name__=='__main__':main()
