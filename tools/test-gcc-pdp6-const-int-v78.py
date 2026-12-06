#!/usr/bin/env python3
"""DOBJ word checks for constant real-to-integer conversions.

Test only C-defined finite conversions (integer part representable in the
selected destination); runtime conversions are the separate F4 gate.
Promote the converted value back to a two-word integer for a uniform
storage-word oracle, without using the target's own conversion helpers.
"""
import argparse
import csv
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.dont_write_bytecode=True
spec=importlib.util.spec_from_file_location('constants_v74',Path(__file__).with_name('test-gcc-pdp6-constants-v74.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


def cases(bits):
    for p in (27,62):
        for typ,width,signed in (('signed char',9,True),('unsigned char',9,False),
              ('short',18,True),('unsigned short',18,False),('int',36,True),('unsigned int',36,False),
              ('long',36,True),('unsigned long',36,False),('long long',bits,True),('unsigned long long',bits,False)):
            limit=1<<(width-int(signed));lo=-limit if signed else 0;hi=limit-1
            for e in sorted({-2,-1,0,1,2,8,9,17,18,26,27,35,36,61,62,69,70,71,72,width-int(signed)}):
                for mant in (1<<(p-1),(1<<(p-1))+1,(1<<p)-2,(1<<p)-1):
                    for sign in (-1,1):
                        x=sign*mant*m.power(e-p);n=int(x)
                        if not lo<=n<=hi:continue
                        value=n%(1<<bits)
                        if bits==71:
                            h,l=divmod(value,1<<35);want=h,l|(h&(1<<35))
                        else:want=divmod(value,1<<36)
                        yield ('long long' if signed else 'unsigned long long'),'(%s)(%s)'%(typ,m.literal(mant,e,p,sign)),want


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--report-only',action='store_true');args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX']).resolve();gcc=prefix/'bin/pdp10-dec-none-gcc';tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-pdp6-const-int-v78.',dir=tmp));print('Evidence:',work,flush=True);fails=0;total=0
    for bits in (71,72):
        rows=list(cases(bits))
        for start in range(0,len(rows),128):
            batch=rows[start:start+128];sub=work/('%d-%04d'%(bits,start));sub.mkdir();src=sub/'int-v78.c';obj=sub/'int-v78.dobj'
            src.write_text('\n'.join('%s c%d=%s;'%(ty,i,expr) for i,(ty,expr,want) in enumerate(batch))+'\n',encoding='ascii')
            cp=subprocess.run([gcc,'-std=gnu99','-march=pdp6','-mlong-long-%dbit'%bits,'-O2','-c',src,'-o',obj],capture_output=True,text=True,timeout=60);(sub/'compile-v78.log').write_text(cp.stdout+cp.stderr);assert cp.returncode==0,(src,cp.stderr)
            d=m.audit.object_data(m.audit.words(obj));syms={s:(sec,v) for s,k,sec,v in d['symbols'] if k==1};assert d['integer_abi']==bits
            with (sub/'results-v78.tsv').open('w',encoding='ascii') as out:
                wr=csv.writer(out,delimiter='\t',lineterminator='\n');wr.writerow(('type','expr','expected','actual'))
                for i,(ty,expr,want) in enumerate(batch):
                    sec,v=syms['c%d'%i];assert sec in (1,2,3)
                    got=tuple(d['text' if sec==1 else 'data'][v:v+2]) if sec!=3 else (0,0)
                    total+=1;fails+=got!=want
                    wr.writerow((ty,expr,' '.join('%012o'%w for w in want),' '.join('%012o'%w for w in got)))
    print('Constant real-to-integer:',total-fails,'/',total,'PASS',flush=True);return int(fails!=0 and not args.report_only)


if __name__=='__main__':raise SystemExit(main())
