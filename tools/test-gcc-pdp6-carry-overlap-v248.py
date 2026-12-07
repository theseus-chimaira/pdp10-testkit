#!/usr/bin/env python3
"""Verify actual post-reload carry recognition, overlap constraints and code.

The old compiler admits a destination that destroys an unread addend or
its effective-address register. The new compiler selects the tied form
or a disjoint earlyclobber result. Exercise the emitted sequences on
both PDP-6 models, including explicit old wrong-result controls.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
PARENT = M / 'PDP6-GCC-MINMAX-SEQUENCE-FINAL-20261206-V247.json'
V = runpy.run_path(str(ROOT / 'tools/audit-gcc-pdp6-compare-sequence-v246.py'))
sha, load, require = V['sha'], V['load'], V['require']
C, O, L, guest = (V[k] for k in ('C', 'O', 'L', 'guest'))
DATA, WORD = V['DATA'], V['WORD']
SIGN = 1 << 35
LIB = Path('lib/gcc-lib/pdp10-dec-none/3.2/cc1')


def specs():
    # (destination, first addend, second register or memory address,
    #  second-addend kind). Carry result can be written late to an input.
    placements = (
        (4, 4, 7, 'reg'), (11, 4, 7, 'reg'),
        (7, 4, 7, 'reg'), (4, 4, 4, 'reg'),
        (4, 4, 4, 'indexed'), (11, 4, 11, 'indexed'),
        (11, 4, 14, 'indexed'), (11, 4, 0, 'direct'),
    )
    out = []
    for code in (134, 135, 136):
        for d, a, b, kind in placements:
            if code == 134 and (d != a or kind != 'reg'):
                continue
            for z in ((1, a, b) if code == 135 and kind == 'reg' else
                      (1, a) if code == 135 else (d,)):
                if code == 135 and z == d:
                    continue
                q = dict(code=code, ac=d, lhs=a, rhs=b, kind=kind, carry=z,
                         unsafe=d != a and d == b and kind != 'direct')
                if q not in out:
                    out.append(q)
    return out


def gdb_script(rows, arch, bits):
    return '''set pagination off
set confirm off
break output_asm_insn
run -quiet -march=%s -mlong-long-%dbit -O2 seed.c -o seed.s
disable 1
python
import gdb
def v(s):return gdb.parse_and_eval(s)
def cmd(s):gdb.execute(s,to_string=True)
rows=%r
saved=int(v('asm_out_file'));alt=int(v('which_alternative'))
cmd('set $saved=(void*)malloc(sizeof(recog_data))')
cmd('call (void*)memcpy($saved,&recog_data,sizeof(recog_data))')
cmd('set $file=(FILE*)fopen("printer.s","w")')
cmd('set asm_out_file=$file')
cmd('set $sign=gen_rtx_CONST_INT(VOIDmode,-34359738368)')
for k,c in enumerate(rows):
    for name,key in (('a','lhs'),('d','ac'),('z','carry')):
        cmd('set $'+name+'=gen_rtx_REG(SImode,%%d)'%%c[key])
    if c['kind']=='reg':
        cmd('set $b=gen_rtx_REG(SImode,%%d)'%%c['rhs'])
    elif c['kind']=='indexed':
        cmd('set $addr=plus_constant_wide(gen_rtx_REG(SImode,%%d),1)'%%c['rhs'])
        cmd('set $b=gen_rtx_MEM(SImode,$addr)')
    else:
        cmd('set $b=gen_rtx_MEM(SImode,gen_rtx_CONST_INT(VOIDmode,%%d))'%%0o30000)
    cmd('set $p=gen_rtx_fmt_ee(PLUS,SImode,$a,$b)')
    cmd('set $sumflip=gen_rtx_fmt_ee(XOR,SImode,$p,$sign)')
    if c['code']==134:
        cmd('set $bflip=gen_rtx_fmt_ee(XOR,SImode,$b,$sign)')
        cmd('set $cmp=gen_rtx_fmt_ee(GT,SImode,$bflip,$sumflip)')
    else:
        cmd('set $aflip=gen_rtx_fmt_ee(XOR,SImode,$a,$sign)')
        cmd('set $cmp=gen_rtx_fmt_ee(LT,SImode,$sumflip,$aflip)')
    cmd('set $s=gen_rtx_fmt_ee(SET,VOIDmode,$z,$cmp)')
    if c['code']==135:
        cmd('set $sum=gen_rtx_fmt_ee(SET,VOIDmode,$d,$p)')
        cmd('set $s=gen_rtx_fmt_E(PARALLEL,VOIDmode,gen_rtvec(2,$sum,$s))')
    cmd('set $i=make_insn_raw($s)')
    code=int(v('(int)recog($s,$i,(int*)0)'))
    if code!=c['code']:raise RuntimeError('recognizer '+str((k,code,c)))
    cmd('call extract_insn($i)')
    ok=int(v('(int)constrain_operands(1)'))
    a=int(v('which_alternative')) if ok else -1
    print('CASE',k,code,ok,a)
    if ok:
        cmd('set $t=get_insn_template(%%d,$i)'%%code)
        cmd('call output_asm_insn($t,&recog_data.operand[0])')
cmd('call (int)fclose($file)')
cmd('set asm_out_file=(FILE*)%%d'%%saved)
cmd('call (void*)memcpy(&recog_data,$saved,sizeof(recog_data))')
cmd('call (void)free($saved)')
cmd('set which_alternative=%%d'%%alt)
print('DONE',len(rows))
end
continue
''' % (arch, bits, rows)


def expected_words(c, tag, off):
    a, d, b, z = (c[k] for k in ('lhs', 'ac', 'rhs', 'carry'))
    ins = V['ins']
    words = []
    if c['code'] != 134 and (tag == 'old' or d != a):
        words.append(ins(0o200, d, a))
    branch = off + len(words)
    words.append(ins(0o255, 15))
    words.append(ins(0o270, d, b if c['kind'] == 'reg' else
                     1 if c['kind'] == 'indexed' else DATA,
                     b if c['kind'] == 'indexed' else 0))
    words += [ins(0o255, 4), ins(0o634, z, z), ins(0o201, z, 1)]
    return words, [(1, 1, 1, branch, 0, branch+1),
                   (1, 1, 1, branch+2, 0, branch+4)]


def values(c, wrong=False):
    a, d, b, z = (c[k] for k in ('lhs', 'ac', 'rhs', 'carry'))
    vs = (0, 1, 2, WORD, WORD-1, SIGN, SIGN-1, 0o525252525252)
    pairs = [(x, y) for x in vs for y in vs]
    if c['unsafe']:
        # Register alias: copied lhs=1 destroys the original all-ones
        # addend. Index alias: copied lhs selects a second core word.
        pairs = [(1 if c['kind'] == 'reg' else DATA, WORD)]
    for x, y in pairs:
        before = [(0o123456701234 + i*0o10203) & WORD for i in range(15)]
        mem = [0o123456, 2]
        before[a] = x
        if c['kind'] == 'reg':
            if a == b:
                y = x
            before[b] = y
        elif c['kind'] == 'indexed':
            if a == b:
                x = DATA - 1
            before[b] = DATA - 1
            mem[0] = y
        else:
            mem[0] = y
        total = x+y
        if wrong:
            require(c['unsafe'], 'wrong oracle requires old overlap')
            total = x+x if c['kind'] == 'reg' else x+mem[1]
        after = list(before)
        after[d] = total & WORD
        after[z] = int(total > WORD)
        yield before, mem, after


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for n in ('old-prefix', 'prefix', 'work', 'output'):
        ap.add_argument('--'+n, type=Path, required=True)
    ap.add_argument('--jobs', type=int, default=3)
    a = ap.parse_args()
    w = a.work
    w.mkdir()
    prior = load(PARENT)
    require(sha(PARENT) == '3bdf400935d207495f9fd61dd2f16ae809a2bf430ad9932773df4ccb957a0e78',
            'parent')
    for n,h in prior['manifests'].items():
        require(sha(M/n)==h,'manifest '+n)
    require(sha(a.old_prefix/LIB)==prior['driver_selection']['cc1'],
            'old compiler')
    newsha = sha(a.prefix/LIB)
    require(newsha != sha(a.old_prefix/LIB), 'new compiler')
    for n,h in prior['tools_sha256'].items():
        if n != 'kcc':
            require(sha(a.prefix/'bin'/n)==sha(a.old_prefix/'bin'/n)==h,
                    'tool '+n)
    rows = specs()
    profiles = []
    tasks = []
    env = dict(os.environ, PDP10_PREFIX=str(a.prefix))
    for arch in ('base', 'pdp6'):
        for bits in (71,72):
            for tag,prefix in (('old',a.old_prefix),('new',a.prefix)):
                name = '%s-%s-%d'%(tag,arch,bits)
                d = w/name
                d.mkdir()
                (d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n')
                (d/'probe.gdb').write_text(gdb_script(rows,arch,bits))
                cc = prefix/LIB
                subprocess.run([cc,'-quiet','-march='+arch,'-mlong-long-%dbit'%bits,
                                '-O2','seed.c','-o','plain.s'],cwd=d,check=True)
                with (d/'gdb.log').open('wb') as f:
                    subprocess.run([shutil.which('gdb'),'-nx','-batch','-x','probe.gdb',cc],
                                   cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=120)
                log = (d/'gdb.log').read_text()
                require('DONE %d\n'%len(rows) in log and 'exited normally' in log
                        and sha(d/'seed.s')==sha(d/'plain.s'),'GDB completeness '+name)
                observed = [tuple(map(int,l.split()[1:])) for l in log.splitlines()
                            if l.startswith('CASE ')]
                require(len(observed)==len(rows),'observations')
                lines = (d/'printer.s').read_text().splitlines()
                expected=[];rel=[];cases=[];bad=[];off=0
                for k,c in enumerate(rows):
                    ok = tag=='old' or not c['unsafe']
                    alt = int(c['ac']!=c['lhs']) if tag=='new' and c['code']!=134 else 0
                    require(observed[k]==(k,c['code'],int(ok),alt if ok else -1),
                            'strict result '+name+' '+str((observed[k],c)))
                    if not ok:
                        continue
                    words,r = expected_words(c,tag,off)
                    seq = lines[off:off+len(words)]
                    expected+=words;rel+=r;off+=len(words)
                    if c['unsafe']:
                        bad.append((c,seq,*next(values(c))))
                    else:
                        cases.extend((c,seq,b,m,q) for b,m,q in values(c))
                src=d/'wrapped.s';src.write_text('.text\n'+(d/'printer.s').read_text())
                obj=d/'probe.dobj'
                subprocess.run([a.prefix/'bin/das','-c','-o',obj,src],check=True)
                o=O['object_data'](O['words'](obj))
                require(off==len(lines) and list(o['text'])==expected
                        and sorted(o['relocs'])==sorted(rel) and not o['data']
                        and not o['bss'],'encoded sequences '+name)
                profiles.append(dict(profile=name,observed=observed,words=off,
                                     printer_sha256=sha(d/'printer.s'),object_sha256=sha(obj),
                                     script_sha256=sha(d/'probe.gdb'),seed_sha256=sha(d/'seed.s')))
                # Both ABI representatives use identical outputs within each tag.
                if (arch,bits) not in (('base',71),('pdp6',72)):
                    continue
                for k in range(0,len(cases),120):
                    tasks.append((name,bits,'positive-%03d'%(k//120),cases[k:k+120],(0,0)))
                for k,(c,seq,b,m,q) in enumerate(bad):
                    tasks.append((name,bits,'unsafe-%03d'%k,[(c,seq,b,m,q)],(1,1)))
                    bb,mm,qq=next(values(c,True))
                    require((bb,mm)==(b,m) and q!=qq,'wrong result discrimination')
                    tasks.append((name,bits,'old-result-%03d'%k,[(c,seq,bb,mm,qq)],(0,0)))
                print('PASS',name,'accepted',sum(t[2] for t in observed),'words',off,flush=True)
    for tag in ('old','new'):
        require(len({p['object_sha256'] for p in profiles if p['profile'].startswith(tag)})==1,
                'profile identity '+tag)
    def execute(t):
        name,bits,kind,cases,want=t
        d=w/(name+'-'+kind);d.mkdir()
        src=d/'oracle.s';src.write_text(V['harness'](cases))
        objects=[]
        for i,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
            obj=d/('%d.dobj'%i)
            L['run']([a.prefix/'bin/das','-c','-o',obj,s],d/('%d-as.log'%i),env)
            objects.append(obj)
        L['run']([a.prefix/'bin/dlink','--integer-abi='+str(bits),'-b','1000',
                  '-o',d/'guest.dxr','-M',d/'guest.map',*objects],d/'link.log',env)
        addr,link=C['replay'](objects,{},d,(),False)
        require(max(addr.values())<DATA,'image overlaps fixture')
        logs=guest(a.prefix/'bin',d,addr,env,want,False)
        return dict(cell=d.name,profile=name,kind=kind,expected=list(want),checks=len(cases),
                    source_sha256=sha(src),objects=[sha(o) for o in objects],**link,**logs)
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        guests=list(ex.map(execute,tasks))
    result=dict(schema='gcc-pdp6-carry-overlap-v248',parent_sha256=sha(PARENT),
                old_cc1_sha256=sha(a.old_prefix/LIB),cc1_sha256=newsha,
                script_sha256=sha(Path(__file__)),cases=rows,profiles=profiles,guests=guests,
                source_complete=False,deployment_ready=False)
    with a.output.open('x') as out:
        json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS strict constraints and',2*len(guests),'guest runs',flush=True)


if __name__=='__main__':
    main()
