#!/usr/bin/env python3
"""Check signed extraction templates and exact length across the v285 repair."""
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
LIB = T['LIB']
OLD = '075d8ff7001339ceb99122fa21c3638b5ab26421d4d8578d0eaf476f76432356'
NEW = 'f2eab81f6947cc01a2635563ace803b16dfc9b06bbfaadc67f010ae13ad50b46'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def cases():
    rows = []
    fields = [(36,0),(18,0),(18,18),(9,0),(9,27),(16,0),(16,20),
              (1,0),(1,35),(32,4),(12,7)]
    for code, shape in ((83,'same'),(83,'other'),(84,'qi'),(85,'si')):
        for a in (1,4,14):
            for len_,pos in fields:
                for vol in ((0,1) if code != 83 else (0,)):
                    # QI memory field operands select a native word; keep
                    # the legacy right-half scalar normalization case too.
                    if code == 84 and (len_,pos) not in ((9,0),(9,27),(18,18)):
                        continue
                    rows.append(dict(code=code,shape=shape,a=a,width=len_,pos=pos,vol=vol))
    return rows


def expected(c):
    width,pos = c['width'],c['pos']
    same = c['shape']=='same'
    if width == 36:
        return 0 if same else 1
    if width == 18 and pos == 0:
        return 1
    if width == 18 and pos == 18 and c['shape']!='qi':
        return 1
    if pos == 0:
        return 1 if same else 2
    return 2 if same else 3


def script(arch,bits,rows):
    s = T['script'](arch,bits,rows)
    a = s.index("    cmd('set $a=gen_rtx_REG")
    b = s.index("    cmd('set $i=make_insn_raw",a)
    s = s[:a]+"""    cmd('set $a=gen_rtx_REG(SImode,%d)'%c['a'])
    if c['shape'] in ('same','other'):
        cmd('set $src=gen_rtx_REG(SImode,%d)'%(c['a'] if c['shape']=='same' else 7))
    else:
        cmd('set $addr=gen_rtx_REG(SImode,5)')
        if c['shape']=='si':cmd('set $addr=plus_constant_wide($addr,1)')
        cmd('set $src=gen_rtx_MEM(%smode,$addr)'%('QI' if c['shape']=='qi' else 'SI'))
        cmd('set $src->volatil=%d'%c['vol'])
    cmd('set $x=gen_rtx_fmt_eee(SIGN_EXTRACT,SImode,$src,gen_rtx_CONST_INT(VOIDmode,%d),gen_rtx_CONST_INT(VOIDmode,%d))'%(c['width'],c['pos']))
    cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$a,$x)')
"""+s[b:]
    s=s.replace("    cmd('set $out=(FILE*)fopen","    length=int(v('(int)insn_default_length($i)'))\n    cmd('set $out=(FILE*)fopen")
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
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6'):
        env.pop(k,None)

    def task(profile):
        arch,bits=profile
        name='%s-%d'%profile
        r=dict(profile=name,status='FAIL')
        try:
            outputs=[]
            for tag,prefix in (('old',a.old_prefix),('new',a.new_prefix)):
                d=a.work/name/tag
                d.mkdir(parents=True)
                (d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n')
                (d/'probe.gdb').write_text(script(arch,bits,rows))
                with (d/'gdb.log').open('wb') as log:
                    subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',prefix/LIB],
                                   cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=240)
                log=(d/'gdb.log').read_text()
                require('exited normally' in log and 'DONE %d\n'%len(rows) in log,'probe incomplete')
                got=[list(map(int,l.split()[1:])) for l in log.splitlines() if l.startswith('CASE ')]
                require(len(got)==len(rows),'rejected case: '+str([l for l in log.splitlines() if l.startswith('REJECT ')]))
                seq=[]
                for i,c in enumerate(rows):
                    n=expected(c)
                    require(got[i]==[i,c['code'],0,3 if tag=='old' else n],'length: '+str((c,got[i],n)))
                    x=(d/('seq-%03d.s'%i)).read_bytes()
                    require(len([l for l in x.splitlines() if l.strip()])==n,'emitted length: '+str(c))
                    seq.append(x)
                outputs.append((seq,sha(d/'seed.s')))
            require(outputs[0]==outputs[1],'printer output changed')
            r.update(status='PASS',cases=len(rows),sequence_hashes=[hashlib.sha256(x).hexdigest() for x in outputs[0][0]])
        except Exception as exc:
            r['error']=str(exc)
        print(name,r['status'],r.get('error',''),flush=True)
        return r

    jobs=[(arch,bits) for arch in ('base','pdp6') for bits in (71,72)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(task,jobs))
    report=dict(schema='gcc-pdp6-extv-length-v285',cc1_sha256=NEW,old_cc1_sha256=OLD,script_sha256=sha(__file__),profiles=results,cases=sum(r.get('cases',0) for r in results))
    with a.output.open('x') as out:
        json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    require(all(r['status']=='PASS' for r in results),'failed profiles retained')
    print('PASS',report['cases'],'cases per compiler')


if __name__=='__main__':
    main()
