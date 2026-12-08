#!/usr/bin/env python3
"""Bounded direct control-flow coverage of frozen v301.

Use actual recognizer/constraint/printer with detached, initialized
instruction chains. Execute emitted branches with independent predicates,
and calls with controlled targets and stack preservation.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-word-transfers-v317.py'))
T=V['T'];C,L,guest=V['C'],V['L'],V['guest']
sha,require=V['sha'],V['require']
WORD,HALF=V['WORD'],V['HALF']
CC=V['CC'];PARENT='135647b6f4c0f2046ec9fa75bbb186094079457f541f26a18f2081bacd2df2a8'
REL=('EQ','NE','LT','LE','GT','GE')
CALLS=tuple(range(377,386))
BRANCHES=(145,146,375,388,389,390,392,393,394,395,396,398,399,400,401,402,403)


def cases():
    rows=[]
    def add(code,kind='reg',rel='EQ',a=1,b=4,n=0,p=0,tail=False):
        rows.append(dict(code=code,kind=kind,rel=rel,a=a,b=b,n=n,p=p,tail=tail))
    for code in (145,146):
        for kind in ('tied','reg','mem','store','memmem'):
            for rel in ('LT','EQ','GT'):add(code,kind,rel)
    for code in (375,409):add(code)
    for code in CALLS:
        for tail in (False,True):add(code,tail=tail)
    for rel in ('EQ','NE'):
        for n in (1,0o400000000000,0o123456701234):
            add(388,'const',rel,n=n)
        add(388,'reg',rel);add(388,'mem',rel)
        for width,pos in ((1,0),(9,9),(18,18),(36,0)):add(389,'const',rel,n=width,p=pos)
    for n in (1,0o400000,0o777777):add(390,'const','NE',n=n)
    for code in (392,395,396):
        for kind in ('zero','memzero')+ (('reg','mem','imm','literal') if code==392 else ('reg','mem') if code==395 else ()):
            for rel in REL:add(code,kind,rel,n=1 if kind=='imm' else -262144 if kind=='literal' else 0)
    for code in (393,394):
        for rel in REL:add(code,'reg',rel,n=7 if code==394 else 0)
    for code in (398,399,402,403):
        for kind in ('reg','mem'):
            for rel in ('EQ','NE','LT','GT'):add(code,kind,rel)
    for code in (400,401):add(code)
    return rows


def script(arch,bits,rows):
    s=T['script'](arch,bits,rows)
    a=s.index("    cmd('set $a=gen_rtx_REG")
    b=s.index("    got=int(v(",a)
    s=s[:a]+"""    code=c['code'];kind=c['kind']
    mode='SF' if code in (146,395) else 'DF' if code==396 else 'SI'
    cmd('set $a=gen_rtx_REG(%smode,%d)'%(mode,c['a']))
    cmd('set $b=gen_rtx_REG(%smode,%d)'%(mode,c['b']))
    cmd('set $z=const_tiny_rtx[0][%smode]'%mode)
    cmd('set $sym=gen_rtx_fmt_s(SYMBOL_REF,SImode,(const char*)get_identifier("bitdata")->identifier.id.str)')
    cmd('set $mem=gen_rtx_MEM(%smode,$sym)'%mode)
    cmd('set $dstsym=gen_rtx_fmt_s(SYMBOL_REF,SImode,(const char*)get_identifier("dstdata")->identifier.id.str)')
    cmd('set $dstmem=gen_rtx_MEM(%smode,$dstsym)'%mode)
    cmd('set $pc_rtx=global_rtl[0]')
    if code in range(377,386):
        if code in (377,381):
            cmd('set $target=gen_rtx_REG(SImode,4)')
        elif code in (378,383):
            cmd('set $target=gen_rtx_CONST_INT(VOIDmode,12288)')
        elif code in (379,384):
            cmd('set $target=gen_rtx_fmt_s(SYMBOL_REF,SImode,(const char*)get_identifier("callee")->identifier.id.str)')
        elif code in (380,385):
            cmd('set $target=plus_constant_wide(gen_rtx_REG(SImode,4),1)')
        else:
            cmd('set $target=gen_rtx_MEM(SImode,$sym)')
        cmd('set $callee=gen_rtx_MEM(SImode,$target)')
        cmd('set $pattern=gen_rtx_fmt_ee(CALL,VOIDmode,$callee,gen_rtx_CONST_INT(VOIDmode,0))')
        if code>=381:cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$a,$pattern)')
        cmd('set $i=make_call_insn_raw($pattern)')
        if c['tail']:cmd('set $i->jump=1')
    elif code==409:
        cmd('set $pattern=gen_rtx_fmt_(RETURN,VOIDmode)')
        cmd('set $i=make_jump_insn_raw($pattern)')
    else:
        cmd('set $lab=gen_label_rtx()')
        cmd('set $labref=gen_rtx_fmt_e(LABEL_REF,VOIDmode,$lab)')
        cmd('set $lhs=$a');cmd('set $rhs=$z')
        if kind in ('mem','memzero','memmem'):cmd('set $lhs=$mem')
        if code in (392,395,396):
            if kind=='reg':cmd('set $rhs=$b')
            elif kind=='mem':cmd('set $lhs=$a');cmd('set $rhs=$mem')
            elif kind in ('imm','literal'):cmd('set $rhs=gen_rtx_CONST_INT(VOIDmode,%d)'%c['n'])
        elif code in (388,389,390,393,394):
            if code in (388,390):
                if code==390:n=c['n']<<18
                else:n=c['n']
                if n&(1<<35):n-=1<<36
                if kind=='reg':cmd('set $mask=$b')
                elif kind=='mem':cmd('set $mask=$mem')
                else:cmd('set $mask=gen_rtx_CONST_INT(VOIDmode,%d)'%n)
                cmd('set $lhs=gen_rtx_fmt_ee(AND,SImode,$a,$mask)')
            elif code==389:
                cmd('set $lhs=gen_rtx_fmt_eee(ZERO_EXTRACT,SImode,$a,gen_rtx_CONST_INT(VOIDmode,%d),gen_rtx_CONST_INT(VOIDmode,%d))'%(c['n'],c['p']))
            else:
                cmd('set $lhs=$a')
                if code==394:cmd('set $lhs=gen_rtx_fmt_ee(PLUS,SImode,$a,gen_rtx_CONST_INT(VOIDmode,%d))'%c['n'])
                cmd('set $lhs=gen_rtx_fmt_ee(AND,SImode,$lhs,gen_rtx_CONST_INT(VOIDmode,262143))')
                cmd('set $rhs=$b')
        elif code in (398,399,400,401,402,403):
            cmd('set $original=$mem' if kind=='mem' else 'set $original=$a')
            cmd('set $lhs=gen_rtx_fmt_ee(PLUS,SImode,$original,gen_rtx_CONST_INT(VOIDmode,%d))'%(-1 if code in (398,400,402) else 1))
        if code in (375,400,401):cmd('set $jumpv=$labref')
        else:
            cmd('set $cond=gen_rtx_fmt_ee(%s,VOIDmode,$lhs,$rhs)'%c['rel'])
            cmd('set $jumpv=gen_rtx_fmt_eee(IF_THEN_ELSE,VOIDmode,$cond,$labref,$pc_rtx)')
        cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$pc_rtx,$jumpv)')
        if code in (145,146):
            cmd('set $from=$mem' if kind in ('mem','memmem') else 'set $from=$a')
            cmd('set $to=$from' if kind=='tied' else 'set $to=$dstmem' if kind in ('store','memmem') else 'set $to=$b')
            cmd('set $copy=gen_rtx_fmt_ee(SET,VOIDmode,$to,$from)')
            cmd('set $scratch=gen_rtx_REG(%smode,7)'%mode)
            cmd('set $clobber=gen_rtx_fmt_e(CLOBBER,VOIDmode,$scratch)')
            cmd('set $pattern=gen_rtx_fmt_E(PARALLEL,VOIDmode,gen_rtvec(3,$pattern,$copy,$clobber))')
        elif code in (398,399,400,401,402,403,390):
            if code==390:
                cmd('set $notmask=gen_rtx_fmt_e(NOT,SImode,$mask)')
                cmd('set $update=gen_rtx_fmt_ee(AND,SImode,$a,$notmask)')
                cmd('set $update=gen_rtx_fmt_ee(SET,VOIDmode,$a,$update)')
            else:cmd('set $update=gen_rtx_fmt_ee(SET,VOIDmode,$original,$lhs)')
            if code in (402,403):
                cmd('set $copy=gen_rtx_fmt_ee(SET,VOIDmode,$b,$lhs)')
                cmd('set $pattern=gen_rtx_fmt_E(PARALLEL,VOIDmode,gen_rtvec(3,$pattern,$update,$copy))')
            else:cmd('set $pattern=gen_rtx_fmt_E(PARALLEL,VOIDmode,gen_rtvec(2,$pattern,$update))')
        cmd('set $i=make_jump_insn_raw($pattern)')
        cmd('set $dummy=make_insn_raw(gen_rtx_fmt_ee(SET,VOIDmode,$a,$a))')
        cmd('set $dummy->fld[1].rtx=$lab');cmd('set $dummy->fld[2].rtx=(rtx)0')
        cmd('set $lab->fld[1].rtx=$i');cmd('set $lab->fld[2].rtx=$dummy')
        cmd('set $i->fld[2].rtx=$dummy')
    cmd('set $i->fld[1].rtx=(rtx)0')
    if code in range(377,386) or code==409:cmd('set $i->fld[2].rtx=(rtx)0')
"""+s[b:]
    # Supply the independently selected long-layout length, exactly
    # as final output receives it from the branch-shortening table.
    # This tests the printer's finalized context, not shortening itself.
    s=s.replace("    cmd('set $out=(FILE*)fopen", """    selected_alt=int(v('which_alternative'))
    default=int(v('(int)insn_default_length($i)'))
    length=default
    if code==145:length=(1,2,2,3)[selected_alt]
    elif code==146:length=(1,2,3)[selected_alt]
    elif code in (392,395,396,398,399):length=1 if selected_alt==0 else 2
    uid=int(v('$i->fld[0].rtint'))
    old_lengths=int(v('insn_lengths'));old_max=int(v('insn_lengths_max_uid'))
    cmd('set $test_lengths=(int*)calloc(%d,sizeof(int))'%(uid+1))
    cmd('set $test_lengths[%d]=%d'%(uid,length))
    cmd('set insn_lengths=$test_lengths')
    cmd('set insn_lengths_max_uid=%d'%(uid+1))
    cmd('set which_alternative=%d'%selected_alt)
    if int(v('(int)get_attr_length($i)'))!=length:raise RuntimeError('final length context')
    cmd('set $out=(FILE*)fopen""")
    s=s.replace("    print('CASE',", """    cmd('set insn_lengths=(int*)%d'%old_lengths)
    cmd('set insn_lengths_max_uid=%d'%old_max)
    cmd('call (void)free($test_lengths)')
    print('CASE',""")
    # Call printer output uses the actual CALL_INSN flags; keep normal
    # continuation semantics distinct from the sibling-call path.
    s=s.replace("    cmd('set $t=get_insn_template","    print('BEFORE',i,got,length,flush=True)\n    cmd('set $t=get_insn_template")
    return s.replace("print('CASE',i,got,int(v('which_alternative')))","print('CASE',i,got,int(v('which_alternative')),length,default)")


def signed(v):return v-(1<<36) if v&(1<<35) else v


def compare(rel,a,b):
    return {'EQ':a==b,'NE':a!=b,'LT':a<b,'LE':a<=b,'GT':a>b,'GE':a>=b}[rel]


def harness(c,seq,negative):
    code=c['code'];kind=c['kind'];a,b=c['a'],c['b'];lit=V['V']['lit']
    out=['.text','.globl main','main:',' movem 17,saved_sp'];n=0
    if code in CALLS or code==409:
        # Use separate wrapper for sibling calls and POPJ.
        out+=[' movei 0,1',' movem 0,fail_id',' setzm calls_seen',' movei 4,callee',
              ' movei 1,callee',' movem 1,bitdata']
        if code==380:out+=[' movei 4,bitdata-1']
        if code==385:out+=[' movei 4,callee-1']
        if code in (378,383):
            # Fixed direct address contains a trampoline.
            out+=[' move 1,trampoline',' movem 1,030000']
        if code==409:
            out+=[' pushj 17,wrapper',' jrst returned','wrapper:',seq,' jrst failed']
        elif c['tail']:
            out+=[' pushj 17,wrapper',' jrst returned','wrapper:',seq,' jrst failed']
        else:out+=[seq,' jrst returned']
        out+=['trampoline: jrst callee','callee:',' aos calls_seen',' movei 1,012345',' popj 17,','returned:',' came 17,saved_sp',' jrst failed']
        out+=[' move 0,calls_seen',' caie 0,%o'%((0 if code==409 else 1)^(1 if negative else 0)),' jrst failed']
        if code in range(381,386):out+=[' caie 1,012345',' jrst failed']
        n=1
    else:
        vals=[0,1,WORD,1<<35,(1<<35)-1,0o123456701234]
        if code in (146,395,396):
            fp=0o201400000000;vals=[0,fp,(-fp)&WORD,0o202400000000,(-0o202400000000)&WORD]
        for x in vals:
            for y in (0,1,WORD) if code in (388,392,393,394) else (0,):
                if code==395:y=0o201400000000
                n+=1
                before=[(0o123456701234+j*0o10203)&WORD for j in range(15)]
                before[a]=x;before[b]=y
                if code==396:before[a+1]=0
                data=x if kind in ('memzero','memmem') or code in (145,146,398,399,402,403,396) else y
                after=before[:];want=data;dest=0o123456701234;wantdst=dest
                lhs=x;rhs=0
                if code in (145,146):
                    after[7]=None
                    if kind=='reg' or kind=='mem':after[b]=x
                    elif kind in ('store','memmem'):
                        wantdst=x
                        if kind=='memmem':after[7]=None
                elif code==388:
                    lhs=x&(c['n'] if kind=='const' else y)
                elif code==389:lhs=(x>>(36-c['n']-c['p']))&((1<<c['n'])-1)
                elif code==390:
                    lhs=x&(c['n']<<18);after[a]=x&~(c['n']<<18)&WORD
                elif code in (392,395,396):
                    rhs=y if kind in ('reg','mem') else c['n']&WORD if kind in ('imm','literal') else 0
                elif code in (393,394):lhs=(x+c['n'])&HALF;rhs=y
                elif code in (398,399,400,401,402,403):
                    lhs=(x+(-1 if code in (398,400,402) else 1))&WORD
                    if kind=='mem':want=lhs
                    else:after[a]=lhs
                    if code in (402,403):after[b]=lhs
                taken=code in (375,400,401) or compare(c['rel'],signed(lhs),signed(rhs))
                if negative:taken=not taken
                out+=[' movei 0,%o'%n,' movem 0,fail_id',' move 0,'+lit(data),' movem 0,bitdata',
                      ' setzm bitdata+1',' move 0,'+lit(dest),' movem 0,dstdata',' setzm outcome']
                out+=[' move %o,%s'%(j,lit(v)) for j,v in enumerate(before)]
                text=re.sub(r'%?L[0-9]+','taken_%d'%n,seq)
                out+=[text,' jrst after_%d'%n,'taken_%d:'%n,' setom outcome','after_%d:'%n,
                      ' came 17,saved_sp',' jrst failed']
                for j,v in enumerate(after):
                    if v is not None:out+=[' came %o,%s'%(j,lit(v)),' jrst failed']
                for symbol,v in (('bitdata',want),('bitdata+1',0),('dstdata',wantdst),('outcome',WORD if taken else 0)):
                    out+=[' move 0,'+symbol,' came 0,'+lit(v),' jrst failed']
                if negative:break
            if negative:break
    out+=[' setzm fail_id',' setz 1,',' popj 17,','failed:',' move 17,saved_sp',' movei 1,1',' popj 17,',
          '.bss','.globl fail_id','fail_id: .block 1','saved_sp: .block 1',
          'bitdata: .block 2','dstdata: .block 1','outcome: .block 1','calls_seen: .block 1']
    return '\n'.join(out)+'\n',n


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--tlzn-only',action='store_true')
    a=ap.parse_args();a.work.mkdir()
    cc=a.prefix/T['LIB'];require(sha(cc)==CC,'compiler')
    require(sha(ROOT/'manifests/PDP6-GCC-MEMORY-ROOTS-20261208-V319.json')==PARENT,'parent')
    old=json.loads((ROOT/'manifests/PDP6-GCC-REBIND-FINAL-20261207-V261.json').read_text())
    for k,h in old['tools_sha256'].items():
        if k!='kcc':require(sha(a.prefix/'bin'/k)==h,'tool '+k)
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    rows=[r for r in cases() if (r['code']==390)==a.tlzn_only];profiles=[];tasks=[]
    def profile(job):
        arch,bits=job;name='%s-%d'%job;d=a.work/name;d.mkdir()
        r=dict(profile=name,status='FAIL',observations=[])
        try:
            (d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n')
            (d/'probe.gdb').write_text(script(arch,bits,rows))
            subprocess.run([cc,'-quiet','-march='+arch,'-mlong-long-%dbit'%bits,'-O2','seed.c','-o','plain.s'],cwd=d,env=env,check=True)
            with (d/'gdb.log').open('xb') as f:subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
            log=(d/'gdb.log').read_text()
            require('exited normally' in log and 'DONE %d'%len(rows) in log,'completion')
            require(sha(d/'seed.s')==sha(d/'plain.s'),'seed delta')
            for line in log.splitlines():
                if line.startswith('REJECT '):
                    i,got=map(int,line.split()[1:]);r['observations'].append(dict(index=i,status='REJECT',recognized=got))
                elif line.startswith('CASE '):
                    i,code,alt,length,default=map(int,line.split()[1:]);f=d/('seq-%03d.s'%i)
                    r['observations'].append(dict(index=i,status='OBSERVED',code=code,alt=alt,length=length,default=default,words=sum(bool(l.strip()) for l in f.read_text().splitlines()),sequence_sha256=sha(f)))
            require(sorted(x['index'] for x in r['observations'])==list(range(len(rows))),'case extent')
            r.update(status='PASS',log_sha256=sha(d/'gdb.log'),script_sha256=sha(d/'probe.gdb'))
        except Exception as e:r['error']=str(e)
        return r
    with ThreadPoolExecutor(max_workers=4) as pool:
        for r in pool.map(profile,[(arch,bits) for arch in ('base','pdp6') for bits in (71,72)]):
            profiles.append(r);print(r['profile'],r['status'],Counter(o['status'] for o in r['observations']),r.get('error',''),flush=True)
            if r['status']=='PASS' and r['profile'].startswith('pdp6-'):
                for o in r['observations']:
                    if o['status']=='OBSERVED':tasks.append((r['profile'],o,False))
                for code in BRANCHES+CALLS+(409,):
                    o=next((x for x in r['observations'] if x['status']=='OBSERVED' and x['code']==code),None)
                    if o:tasks.append((r['profile'],o,True))
    def execute(t):
        profile,o,negative=t;c=rows[o['index']]
        name='%s-%03d-%s'%(profile,o['index'],'neg' if negative else 'guest')
        d=a.work/name;d.mkdir();r=dict(cell=name,profile=profile,index=o['index'],code=c['code'],negative=negative,status='FAIL')
        try:
            seq=a.work/profile/('seq-%03d.s'%o['index']);require(sha(seq)==o['sequence_sha256'],'sequence identity')
            src=d/'oracle.s';text,n=harness(c,seq.read_text(),negative);src.write_text(text);objs=[]
            for j,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
                obj=d/('%d.dobj'%j);L['run']([a.prefix/'bin/das','-c','-o',obj,s],d/('%d-as.log'%j),env);objs.append(obj)
            L['run']([a.prefix/'bin/dlink','--integer-abi='+profile.split('-')[1],'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objs],d/'link.log',env)
            addr,link=C['replay'](objs,{},d,(),False)
            logs=guest(a.prefix/'bin',d,addr,env,(1,1) if negative else (0,0),False)
            r.update(status='PASS',checks=n,source_sha256=sha(src),objects=[sha(o) for o in objs],**link,**logs)
        except Exception as e:r['error']=str(e)
        return r
    results=[]
    with (a.work/'progress-v320.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=8) as pool:
        for r in pool.map(execute,tasks):
            results.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            if r['status']!='PASS':print(r['cell'],r['status'],r.get('error',''),flush=True)
    require(sha(cc)==CC,'compiler drift')
    counts=Counter(r['status'] for r in results)
    observations=[o for p in profiles for o in p['observations'] if o['status']=='OBSERVED']
    report=dict(schema='gcc-pdp6-control-roots-v320',parent_sha256=PARENT,cc1_sha256=CC,script_sha256=sha(__file__),rows=rows,profiles=profiles,guests=results,counts=dict(counts),
                printer_cases=len(observations),rejects=sum(o['status']=='REJECT' for p in profiles for o in p['observations']),
                default_length_deltas=sum(o['words']!=o['length'] for o in observations),
                fresh_model_runs=2*counts['PASS'],positive_checks=2*sum(r.get('checks',0) for r in results if not r['negative']),
                negative_runs=2*sum(r['status']=='PASS' and r['negative'] for r in results),
                source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('RESULT',dict(counts),report['printer_cases'],report['positive_checks'],report['rejects'],flush=True)


if __name__=='__main__':main()
