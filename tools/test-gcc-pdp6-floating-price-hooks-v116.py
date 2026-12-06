#!/usr/bin/env python3
"""Natural GCC price-hook reachability and bounded synthetic RTL controls.

GDB observes ordinary optimized compilation without changing compiler
sources. Separate synthetic probes verify exact costs and fallback; they
are not natural reachability evidence. Require a debug-symbol cc1.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

SOURCE='''float qsf(unsigned char x){return x;}
float hsf(unsigned short x){return x;}
double qdf(unsigned char x){return x;}
double hdf(unsigned short x){return x;}
double wide(float x){return x;}
double wide_mem(const float *p){return *p;}
double wide_index(const float *p,unsigned n){return p[n+3];}
double wide_volatile(volatile float *p){return *p;}
double mix(double a,double b,float s,unsigned short h){return -((a+s)*(b-h)/b-a);}
int cmp(double a,double b){return a<b;}
int zero(double a){return a<0;}
int cmpf(float a,float b){return a<b;}
float narrow(double a){return a;}
unsigned fix(double a){return a;}
'''
TRACE='''set pagination off
set confirm off
python
import gdb
class End(gdb.FinishBreakpoint):
    def __init__(self,key):
        super(End,self).__init__(gdb.newest_frame(),internal=True)
        self.key=key
    def stop(self):
        print('NATURAL '+self.key+' '+str(int(self.return_value)))
        return False
class Probe(gdb.Breakpoint):
    def stop(self):
        x=gdb.parse_and_eval('x')
        code=str(x['code']); mode=str(x['mode']); operand='none'; source='none'
        if code in ('UNSIGNED_FLOAT','FLOAT_EXTEND','NEG','PLUS','MINUS','MULT','DIV','EQ','NE','LT','LE','GT','GE'):
            a=x['fld'][0]['rtx']; operand=str(a['code']); source=str(a['mode'])
        End(self.location+' '+code+' '+mode+' '+operand+' '+source)
        return False
for name in ['pdp10_pdp6_inline_float_ticks_v113','pdp10_pdp6_softdf_ticks_v42','pdp10_pdp6_compare_ticks_v34']:
    Probe(name,internal=True)
end
'''
SETUP='''disable 1
set $v116_q = gen_rtx_REG(QImode,2)
set $v116_h = gen_rtx_REG(HImode,2)
set $v116_s = gen_rtx_REG(SFmode,2)
set $v116_si = gen_rtx_REG(SImode,2)
set $v116_d = gen_rtx_REG(DFmode,2)
set $v116_d2 = gen_rtx_REG(DFmode,4)
set $v116_s2 = gen_rtx_REG(SFmode,4)
set $v116_addr = gen_rtx_REG(SImode,3)
set $v116_sym = gen_rtx_fmt_s(SYMBOL_REF,SImode,"scalar")
set $v116_sm = gen_rtx_MEM(SFmode,$v116_sym)
call set_mem_align($v116_sm,36)
set $v116_sr = gen_rtx_MEM(SFmode,$v116_addr)
call set_mem_align($v116_sr,36)
set $v116_sv = gen_rtx_MEM(SFmode,$v116_sym)
call set_mem_align($v116_sv,36)
set $v116_sv->volatil=1
set $v116_su = gen_rtx_MEM(SFmode,$v116_sym)
call set_mem_align($v116_su,18)
set $v116_qm = gen_rtx_MEM(QImode,$v116_sym)
set $v116_dm = gen_rtx_MEM(DFmode,$v116_sym)
call set_mem_align($v116_dm,36)
'''
MOVE=4351;LOAD=8471
NATIVE={'PLUS':536374,'MINUS':1366245,'MULT':647784,'DIV':798955,'NEG':117951}
PORTABLE={'PLUS':1424921,'MINUS':3658662,'MULT':3795223,'DIV':9182342,'NEG':154148}


def cases(arch):
    rows=[]
    def add(name,code,mode,operands,ticks,outer='SET'):
        expr='gen_rtx_fmt_%s(%s,%smode,%s)'%('e' if ',' not in operands else 'ee',code,mode,operands)
        rows.append((name,expr,outer,ticks))
    for name,r in [('qi','$v116_q'),('hi','$v116_h')]:
        add(name+'_sf','UNSIGNED_FLOAT','SF',r,19878+MOVE)
        add(name+'_df','UNSIGNED_FLOAT','DF',r,23629+MOVE)
    add('sf_df_reg','FLOAT_EXTEND','DF','$v116_s',13147+MOVE)
    add('sf_df_mem','FLOAT_EXTEND','DF','$v116_sm',13147+LOAD)
    # The core read schedule hides the unit register EA cost.
    add('sf_df_regaddr','FLOAT_EXTEND','DF','$v116_sr',13147+LOAD)
    for name,code,mode,operand in [('volatile','FLOAT_EXTEND','DF','$v116_sv'),('unaligned','FLOAT_EXTEND','DF','$v116_su'),('qi_mem','UNSIGNED_FLOAT','DF','$v116_qm'),('unsigned_si','UNSIGNED_FLOAT','DF','$v116_si'),('signed_si','FLOAT','DF','$v116_si'),('narrow','FLOAT_TRUNCATE','SF','$v116_d'),('fix','FIX','SI','$v116_d')]:
        add(name,code,mode,operand,-1)
    add('wrong_outer','FLOAT_EXTEND','DF','$v116_s',-1,'PLUS')
    for op,ticks in (NATIVE if arch=='166' else PORTABLE).items():
        add('df_'+op,op,'DF','$v116_d' if op=='NEG' else '$v116_d,$v116_d2',ticks+(4 if op=='NEG' else 6)*MOVE)
    add('df_add_mem','PLUS','DF','$v116_d,$v116_dm',(NATIVE if arch=='166' else PORTABLE)['PLUS']+6*MOVE+2*LOAD)
    add('df_compare','LT','SI','$v116_d,$v116_d2',-1)
    add('sf_compare','LT','SI','$v116_s,$v116_s2',6080+5530)
    add('sf_compare_mem','LT','SI','$v116_s,$v116_sm',9720+5530)
    return rows


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--jobs',type=int,default=4);args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX']).resolve();cc1=Path(subprocess.check_output([prefix/'bin/pdp10-dec-none-gcc','-print-prog-name=cc1'],text=True).strip()).resolve();assert cc1.is_file()
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-pdp6-floating-price-hooks-v116.',dir=tmp));print('Evidence:',work,flush=True)
    def task(t):
        arch,tune,opt,bits=t;d=work/('%s-%s-%s-%d'%t);d.mkdir();flags='-march=%s -mtune=%s -%s -mlong-long-%dbit'%t
        active=arch in ('166','base') and tune=='166' and opt!='Os'
        (d/'natural-v116.c').write_text(SOURCE,encoding='ascii')
        (d/'trace-v116.gdb').write_text(TRACE+'run -quiet '+flags+' natural-v116.c -o natural-v116.s\nquit\n',encoding='ascii')
        p=subprocess.run(['gdb','-nx','-batch','-x','trace-v116.gdb',cc1],cwd=d,capture_output=True,text=True,timeout=90);(d/'trace-v116.log').write_text(p.stdout+p.stderr)
        assert p.returncode==0 and 'exited normally' in p.stdout and 'Python Exception' not in p.stderr,(d,p.stderr)
        natural=Counter(tuple(s.split()[1:]) for s in p.stdout.splitlines() if s.startswith('NATURAL '))
        if not active:assert not natural,(d,natural)
        if active and opt=='O2':
            positive={(k[1],k[2],k[4]) for k,n in natural.items() if int(k[-1])>=0}
            assert all((op,'DFmode','DFmode') in positive for op in NATIVE),(d,positive)
            assert all(('UNSIGNED_FLOAT',dst,src) in positive for src in ('QImode','HImode') for dst in ('SFmode','DFmode')),(d,positive)
            assert ('FLOAT_EXTEND','DFmode','SFmode') in positive and ('LT','SImode','SFmode') in positive,(d,positive)
        (d/'synthetic-v116.c').write_text('int q(int a,int b){return a/b;}\n',encoding='ascii')
        script='set pagination off\nset confirm off\nbreak pdp10_speed_cost_v6\nrun -quiet '+flags+' synthetic-v116.c -o synthetic-v116.s\n'+SETUP
        expected={}
        for name,expr,outer,ticks in cases(arch):
            script+='printf "CASE %s %%d\\n", pdp10_speed_cost_v6(%s,%s)\n'%(name,expr,outer)
            expected[name]=(ticks*4+MOVE-1)//MOVE if active and ticks>=0 else -1
        (d/'synthetic-v116.gdb').write_text(script+'quit\n',encoding='ascii')
        p=subprocess.run(['gdb','-nx','-batch','-x','synthetic-v116.gdb',cc1],cwd=d,capture_output=True,text=True,timeout=90);(d/'synthetic-v116.log').write_text(p.stdout+p.stderr)
        got=dict((k,int(v)) for k,v in re.findall(r'^CASE (\w+) (-?\d+)$',p.stdout,re.M))
        assert p.returncode==0 and got==expected,(d,p.stderr,[(k,got.get(k),v) for k,v in expected.items() if got.get(k)!=v])
        print(t,'natural successful prices',sum(n for k,n in natural.items() if int(k[-1])>=0),'synthetic',len(got),flush=True)
        return dict(arch=arch,tune=tune,opt=opt,bits=bits,active=active,natural=[dict(form=list(k[:-1]),ticks=int(k[-1]),count=n) for k,n in sorted(natural.items())],synthetic=got)
    tasks=[(a,t,o,b) for a,t,o in [('166','166','O0'),('166','166','O1'),('166','166','O2'),('166','166','Os'),('base','166','O2'),('base','166','Os'),('ka10','166','O2'),('166','ka10','O2')] for b in (71,72)]
    with ThreadPoolExecutor(max_workers=args.jobs) as ex:rows=list(ex.map(task,tasks))
    (work/'hooks-v116.json').write_text(json.dumps(rows,indent=2)+'\n')
    print('PASS',len(rows),'natural traces,',sum(len(r['synthetic']) for r in rows),'synthetic price/fallback checks',flush=True)

if __name__=='__main__':main()
