#!/usr/bin/env python3
"""Measure actual static conversion/comparison calls; audit their link cost.

Use exact rational vectors from the independently qualified ABI fixtures.
Sample maxima are not universal timing bounds. No entire archive member
is charged to each call site. Both architecture selections and ABIs run.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
v42=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-df-cost-v42.py'))
audit=v42['audit']; assembly=v42['assembly']; profile=v42['profile']
exact=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-constants-v74.py'))
raw=runpy.run_path(str(ROOT/'tools/test-gcc-raw72-float-v37.py'))
B=1<<35; MASK=2*B-1


def cases(bits):
    groups={}
    for sym,rows in v42['common']['cases']().items():
        if sym.startswith(('__float','__fix')) and (bits==71 or 'di' not in sym):
            groups[sym]=rows
    if bits==72:groups.update(raw['cases']())
    # Deterministic bounded sampling; retain endpoints and evenly spaced
    # interior witnesses. Narrowing and comparison include directed seams.
    for sym,rows in groups.items():
        rows=list(dict.fromkeys(rows));n=len(rows)
        for i in sorted({j*(n-1)//11 for j in range(12)}):
            yield sym,*rows[i]
    narrow=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-df-narrow-v79.py'))
    rows=list(narrow['cases']())
    for i in sorted({j*(len(rows)-1)//23 for j in range(24)}):
        r=rows[i];yield '__truncdfsf2',r[:2],r[2:3]
    e=exact['encode'];p=exact['power'];vals=[Fraction(0),Fraction(1),Fraction(-1),1+p(-61),-1-p(-61),p(-129),-p(-129),p(126),-p(126)]
    for a,b in [(a,b) for a,b in zip(vals,vals[1:])]+[(b,a) for a,b in zip(vals,vals[1:])]+[(a,a) for a in vals]:
        yield '__cmpdf2',e(a,62)+e(b,62),((int(a>b)-int(a<b))&MASK,)


def run(cmd,env,log):
    p=subprocess.run(cmd,env=env,capture_output=True,text=True,timeout=60)
    log.write_text(p.stdout+p.stderr);assert p.returncode==0,(cmd,log,p.stderr[-1000:])
    return p.stdout.strip()


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--jobs',type=int,default=8);args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX']).resolve();bin=prefix/'bin';gcc=bin/'pdp10-dec-none-gcc'
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-pdp6-conversion-cost-v111.',dir=tmp));print('Evidence:',work,flush=True)
    env=dict(os.environ,PDP10_PREFIX=str(prefix),P10PERF_AAP_V2='1')
    for key in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH'):env.pop(key,None)
    archives={};tasks=[]
    for bits in (71,72):
        rows=list(cases(bits))
        for arch in ('base','pdp6'):
            lib=Path(run([gcc,'-march='+arch,'-mlong-long-%dbit'%bits,'-print-libgcc-file-name'],env,work/('lib-%s-%d.log'%(arch,bits))))
            archives[arch,bits]=audit.archive(lib)
            tasks += [(arch,bits,i,s,a,r) for i,(s,a,r) in enumerate(rows)]
    def task(t):
        arch,bits,i,sym,operands,result=t;d=work/('%s-%d-%04d'%(arch,bits,i));d.mkdir();ar=archives[arch,bits];totals=[];counts=[];member_words=None
        for control in (False,True):
            name='control-v111' if control else 'call-v111';src=d/(name+'.s');rd=d/name;body=assembly(sym,[(operands,result)])
            if control:
                body=body.replace(' pushj 17,'+sym,' pushj 17,control_v111')
                body+='\n.text\ncontrol_v111:\n'+''.join(' move %o,[0%o]\n'%(j,w) for j,w in enumerate(result,1))+' popj 17,\n'
            src.write_text(body,encoding='ascii')
            run([bin/'p10run','--machine','pdp6','--emulator','aap','--mode','deposit','--exec-mode','step','--step-limit','3000000','--timeout','30','--gcc-extra','-march='+arch,'--gcc-extra','-mlong-long-%dbit'%bits,'--workdir',rd,'--name',name,'--expect','__test_exit=0','--expect','fail_id=0',ROOT/'support/crt0-upstream-v1.s',src],env,d/(name+'.log'))
            roots=[audit.object_data(audit.words(p)) for p in sorted(rd.glob('p10run-*.dobj'))];objs,selected,defs=audit.resolve(roots,{'libgcc':ar})
            tw,dw,bw,addr,image=audit.replay_image(objs,defs,0o1000);w=audit.words(rd/(name+'.dxr'))
            assert w[2]>>18==tw and w[1]>>18==tw+dw and w[1]&audit.HALF==bw and list(w[3:3+tw+dw])==image
            assert addr==dict((s,int(a,8)) for s,a in (line.split() for line in (rd/(name+'.map')).read_text().splitlines()))
            assert audit.replay_entry(objs,addr,0o1000,tw+dw)==0o1000
            totals.append(profile(rd/(name+'.report.txt')));counts.append((tw,dw,bw))
            if not control:
                assert ('libgcc',ar['index'][sym]) in selected
                member_words=[sum(len(ar['members'][off][k]) if k!='bss' else ar['members'][off][k] for _,off in selected) for k in ('text','data','bss')]
        # Same matched-control correction as F8.1, with exact result width.
        ticks=totals[0][1]-totals[1][1]+len(result)*8471+10240+6670
        assert ticks>0
        return dict(arch=arch,bits=bits,symbol=sym,args=operands,result=result,ticks=ticks,call=totals[0],control=totals[1],archive_words=member_words,linked_words=counts[0])
    with ThreadPoolExecutor(max_workers=args.jobs) as ex:rows=list(ex.map(task,tasks))
    for bits in (71,72):
        for sym in sorted({r['symbol'] for r in rows if r['bits']==bits}):
            a=[r for r in rows if r['bits']==bits and r['symbol']==sym and r['arch']=='base'];b=[r for r in rows if r['bits']==bits and r['symbol']==sym and r['arch']=='pdp6']
            assert a and len(a)==len(b)
            print(bits,sym,len(a),'base',min(r['ticks'] for r in a),max(r['ticks'] for r in a),a[0]['archive_words'],'native',min(r['ticks'] for r in b),max(r['ticks'] for r in b),b[0]['archive_words'],flush=True)
    (work/'samples-v111.json').write_text(json.dumps(dict(model=v42['MODEL'],archives={str(k):a['sha256'] for k,a in archives.items()},rows=rows),indent=2)+'\n')
    print('PASS',len(rows),'matched pairs,',2*len(rows),'guest executions',flush=True)

if __name__=='__main__':main()
