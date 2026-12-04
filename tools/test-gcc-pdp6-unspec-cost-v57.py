#!/usr/bin/env python3
"""Task C: finite exceptional RTL cost-hook checks on a real GCC cc1.

Each bounded family has a representative positive probe in the applicable
integer ABI. Contextual, disabled and unused families must retain the
fallback. Synthetic RTL is used to test the hook, not to assert natural
compiler reachability. Guest semantics are tested separately.
"""
import argparse
import csv
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
# Nominal Type 166 component prices from the reviewed v2/v3/v4/v5/v23/v26
# models. Keep independent arithmetic for the sums and cost-unit rounding.
MOVE, LOAD, MASK = 4351, 8471, 4451
SHIFT = 4650 + 75*27
PAIR = 5550 + 75*3 + 2*MOVE
BOOTH = 18*(870+1070)


def units(ticks):
    return (ticks*4+MOVE-1)//MOVE if ticks >= 0 else -1


def cases(bits):
    """name, RTL code, mode, UNSPEC id, vector, nominal ticks."""
    rows = []
    def add(name, code, mode, args, ticks=-1, rtl='UNSPEC'):
        rows.append((name, rtl, mode, code, args, ticks))
    add('adj_sp',0,'SI','$v57_a,$v57_three')
    add('adj_bp',1,'SI','$v57_a,$v57_three')
    add('address',2,'SI','$v57_mem')
    add('ffo',3,'SI','$v57_a')
    add('fsc_imm',4,'SF','$v57_f,$v57_three',4851)
    add('fsc_reg',4,'SF','$v57_f,$v57_b',4851+645)
    add('fsc_ac0',4,'SF','$v57_f,$v57_ac0')
    add('fsc_df',4,'DF','$v57_df,$v57_three')
    add('shift',5,'SI','$v57_a,$v57_three',4650+75*3)
    add('shiftrt',6,'SI','$v57_a,$v57_three',4650+75*3)
    add('shift_reg_fallback',5,'SI','$v57_a,$v57_b')
    add('shiftrt_nested',6,'SI','$v57_nested,$v57_three')
    add('tlne_tlza_tlo',7,'SI','$v57_a,$v57_three,$v57_three,$v57_three',4630+5150)
    add('subbp',8,'SI','$v57_a,$v57_b')
    add('cmpbp',9,'SI','$v57_a')
    add('real_ashift_imm',10,'SI','$v57_a,$v57_three',4650+75*3)
    add('real_ashift_reg',10,'SI','$v57_a,$v57_b',23850+645)
    add('real_ashift_index',10,'SI','$v57_a,$v57_idx',23850+1350)
    add('real_ashift_mem',10,'SI','$v57_a,$v57_mem')
    add('real_ashift_pair',10,'DI','$v57_d,$v57_three',PAIR if bits==71 else -1)
    add('unused_ash71',11,'DI','$v57_d,$v57_three')
    add('mul71_reg',12,'DI','$v57_sa,$v57_sb',10502+BOOTH+MOVE)
    add('mul71_mem',12,'DI','$v57_sa,$v57_smem',14142+BOOTH+MOVE)
    add('mul71_imm',12,'DI','$v57_sa,$v57_simm',10122+1070+870+MOVE)
    add('mul71_bad',12,'DI','$v57_d,$v57_d')
    add('sign_extend',13,'SI','$v57_a,$v57_n',2*SHIFT)
    add('zero_extend',14,'SI','$v57_a,$v57_n',MASK)
    add('trunc',15,'SI','$v57_a,$v57_eighteen',5150)
    add('trne_tlo',16,'SI','$v57_a,$v57_b',4630+5150)
    add('ashc',17,'DI','$v57_d,$v57_three',PAIR if bits==72 else -1)
    add('lshc',18,'DI','$v57_d,$v57_three',PAIR if bits==71 else -1)
    add('divdi_bias',19,'DI','$v57_d,$v57_three',2*MOVE+5150+2*3451+2*5321+4150 if bits==72 else -1)
    add('blt_setup',20,'SI','$v57_a,$v57_b')
    add('mulsi_low',21,'SI','$v57_a,$v57_b',4630+5150)
    add('df_normalize',22,'DF','$v57_df,$v57_df')
    add('global_reloc',23,'SI','$v57_sym,$v57_three,$v57_three')
    add('pointer_integer',24,'SI','$v57_a',MOVE)
    add('native_byte_load',25,'SI','$v57_q,$v57_nine',MOVE+MASK)
    add('native_byte_store',25,'HI','$v57_a,$v57_eighteen',MOVE+MASK)
    add('native_byte_mem',25,'SI','$v57_scalar,$v57_nine')
    add('native_byte_bad_width',25,'SI','$v57_q,$v57_n')
    for op,code in [('sign',13),('zero',14)]:
        seq = 2*SHIFT if op=='sign' else MASK
        for name,value in [('direct','$v57_ss'),('indexed','$v57_si'),('register','$v57_sr')]:
            add('scalar_'+op+'_'+name,code,'SI',value+',$v57_n',LOAD+seq)
        for name,value in [('packed','$v57_sp'),('volatile','$v57_sv'),('indirect','$v57_sd'),('bad_index','$v57_badsub')]:
            add('scalar_'+op+'_'+name,code,'SI',value+',$v57_n')
        add('scalar_'+op+'_bad_count',code,'SI','$v57_ss,$v57_zero')
    add('scalar_sign_short_count',13,'SI','$v57_ss,$v57_nine')
    add('scalar_trunc',15,'SI','$v57_ss,$v57_n')
    for name,code,mode,args in [('blockage',0,'VOID','$v57_zero'),('blt',1,'BLK','$v57_a'),('xblt',2,'BLK','$v57_d'),('movslj',3,'BLK','$v57_d'),('movst',4,'BLK','$v57_d'),('cmps',5,'BLK','$v57_d')]:
        add(name,code,mode,args,rtl='UNSPEC_VOLATILE')
    assert {r[3] for r in rows if r[1]=='UNSPEC'}==set(range(26))
    assert {r[3] for r in rows if r[1]=='UNSPEC_VOLATILE'}==set(range(6))
    return rows


def hook_probe(cc1, work, arch, opt, bits, baseline):
    work.mkdir()
    (work/'probe-v57.c').write_text('int q(int a,int b) { return a/b; }\n',encoding='ascii')
    flags='-march=%s -mtune=166 -%s -mlong-long-%dbit'%(arch,opt,bits)
    script='''set pagination off
set confirm off
break pdp10_speed_cost_v6
run -quiet %s probe-v57.c -o probe-v57.s
disable 1
set $v57_a = gen_rtx_REG(SImode,2)
set $v57_b = gen_rtx_REG(SImode,3)
set $v57_ac0 = gen_rtx_REG(SImode,0)
set $v57_d = gen_rtx_REG(DImode,4)
set $v57_f = gen_rtx_REG(SFmode,6)
set $v57_df = gen_rtx_REG(DFmode,8)
set $v57_q = gen_rtx_REG(QImode,10)
set $v57_zero = gen_rtx_CONST_INT(VOIDmode,0)
set $v57_one = gen_rtx_CONST_INT(VOIDmode,1)
set $v57_three = gen_rtx_CONST_INT(VOIDmode,3)
set $v57_nine = gen_rtx_CONST_INT(VOIDmode,9)
set $v57_eighteen = gen_rtx_CONST_INT(VOIDmode,18)
set $v57_n = gen_rtx_CONST_INT(VOIDmode,27)
set $v57_sym = gen_rtx_fmt_s(SYMBOL_REF,SImode,"scalar")
set $v57_idx = gen_rtx_fmt_ee(PLUS,SImode,$v57_b,$v57_one)
set $v57_mem = gen_rtx_MEM(SImode,$v57_sym)
call set_mem_align($v57_mem,36)
set $v57_sa = gen_rtx_fmt_e(SIGN_EXTEND,DImode,$v57_a)
set $v57_sb = gen_rtx_fmt_e(SIGN_EXTEND,DImode,$v57_b)
set $v57_smem = gen_rtx_fmt_e(SIGN_EXTEND,DImode,$v57_mem)
set $v57_simm = gen_rtx_fmt_e(SIGN_EXTEND,DImode,$v57_three)
set $v57_nested = gen_rtx_fmt_ee(ASHIFT,SImode,$v57_a,$v57_three)
set $v57_scalar = gen_rtx_MEM(QImode,$v57_sym)
set $v57_scalar->frame_related=1
set $v57_ss = gen_rtx_SUBREG(SImode,$v57_scalar,0)
set $v57_frame = gen_rtx_REG(SImode,14)
set $v57_frameidx = gen_rtx_fmt_ee(PLUS,SImode,$v57_frame,$v57_one)
set $v57_index = gen_rtx_MEM(QImode,$v57_frameidx)
set $v57_index->frame_related=1
set $v57_si = gen_rtx_SUBREG(SImode,$v57_index,0)
set $v57_badindex = gen_rtx_MEM(QImode,$v57_idx)
set $v57_badindex->frame_related=1
set $v57_badsub = gen_rtx_SUBREG(SImode,$v57_badindex,0)
set $v57_regmem = gen_rtx_MEM(QImode,$v57_b)
set $v57_regmem->frame_related=1
set $v57_sr = gen_rtx_SUBREG(SImode,$v57_regmem,0)
set $v57_packed = gen_rtx_MEM(QImode,$v57_sym)
set $v57_sp = gen_rtx_SUBREG(SImode,$v57_packed,0)
set $v57_volatile = gen_rtx_MEM(QImode,$v57_sym)
set $v57_volatile->frame_related=1
set $v57_volatile->volatil=1
set $v57_sv = gen_rtx_SUBREG(SImode,$v57_volatile,0)
set $v57_indirect = gen_rtx_MEM(QImode,$v57_mem)
set $v57_indirect->frame_related=1
set $v57_sd = gen_rtx_SUBREG(SImode,$v57_indirect,0)
'''%flags
    want={}
    recognized=0
    active=arch in ('166','base') and opt!='Os'
    for name,rtl,mode,code,vec,ticks in cases(bits):
        script+=('printf "CASE %s %%d\\n", pdp10_speed_cost_v6(gen_rtx_fmt_Ei(%s,%smode,gen_rtvec(%d,%s),%d),SET)\n'%(name,rtl,mode,len(vec.split(',')),vec,code))
        if baseline and name.startswith(('scalar_sign_','scalar_zero_')):
            ticks=-1
        want[name]=units(ticks) if active else -1
        if name in {"scalar_%s_%s"%(op,form) for op in ('sign','zero')
                    for form in ('direct','indexed','register')}:
            # Ensure the newly priced synthetic expression actually matches
            # an existing machine-description SET pattern.
            script+=('printf "RECOG %s %%d\\n", recog(gen_rtx_fmt_ee(SET,VOIDmode,$v57_a,gen_rtx_fmt_Ei(%s,%smode,gen_rtvec(%d,%s),%d)),0,0)\n'%(name,rtl,mode,len(vec.split(',')),vec,code))
            recognized+=1
    p=work/'probe-v57.gdb';p.write_text(script+'quit\n',encoding='ascii')
    proc=subprocess.run(['gdb','-nx','-batch','-x',p,cc1],cwd=work,capture_output=True,text=True,timeout=60)
    (work/'gdb-v57.log').write_text(proc.stdout+proc.stderr)
    rows=re.findall(r'^CASE (\w+) (-?\d+)$',proc.stdout,re.M)
    got={k:int(v) for k,v in rows}
    assert proc.returncode==0 and len(rows)==len(want),(work,proc.stdout,proc.stderr)
    assert got==want,(work,[(k,got.get(k),v) for k,v in want.items() if got.get(k)!=v])
    matches=re.findall(r'^RECOG (\w+) (-?\d+)$',proc.stdout,re.M)
    assert len(matches)==recognized and all(int(v)>=0 for _,v in matches),(work,matches)
    return len(rows),recognized


def component_evidence():
    """The hook uses isolated IT0 component prices, not batch means."""
    def rows(name):
        path=ROOT/'manifests'/('PDP6-PRICE-'+name+'-20261203-V1.tsv')
        with path.open(encoding='ascii') as f:
            return list(csv.DictReader(f,delimiter='\t'))
    move=[int(r['ticks']) for r in rows('WORD-ADDRESS')
          if r['opcode_octal']=='200' and r['form']=='move-core'
          and int(r['parameter'])%4 in (0,1)]
    andi=[int(r['ticks']) for r in rows('LOGIC-ADDRESS')
          if r['opcode_octal']=='405' and r['form']=='logic-immediate'
          and int(r['parameter'])%4==0]
    shift=[int(r['ticks']) for r in rows('SPECIAL')
           if r['form']=='shift-full' and int(r['parameter'])%4==0
           and (r['opcode_octal'],int(r['parameter'])//8-256) in
               (('240',-27),('242',27))]
    for name,values,want in [('MOVE',move,LOAD),('ANDI',andi,MASK),
                             ('ASH/LSH',shift,SHIFT)]:
        assert values and set(values)=={want},(name,values,want)
        print(name,'isolated component samples',len(values),'ticks',want,flush=True)


def guest_templates(prefix, work):
    """Execute the exact new costed memory sequences on both backends."""
    # All low nine-bit sign boundaries, plus nonzero upper-word noise.
    values=(0,1,0o177,0o377,0o400,0o401,0o776,0o777)
    wordmask=(1<<36)-1
    for form in ('direct','register','indexed'):
        text=['.text','.globl __start','.entry __start','__start:']
        data=['.data']
        checks=[]
        for i,v in enumerate(values):
            name='src%d'%i
            data.append('%s: .word 0%012o'%(name,(((i+1)*0o1234567)<<9|v)&wordmask))
            if form=='direct':
                operand=name
            elif form=='register':
                text.append('    movei 2,'+name)
                operand='(2)'
            else:
                text.append('    movei 2,'+name+'-1')
                operand='1(2)'
            sign='sign%d'%i;zero='zero%d'%i
            for label in (sign,zero):
                data.extend(('.globl '+label,label+': .word 0'))
            text.extend(('    move 1,'+operand,'    lsh 1,033',
                         '    ash 1,-033','    movem 1,'+sign,
                         '    move 1,'+operand,'    andi 1,0777',
                         '    movem 1,'+zero))
            checks.extend(('%s=%012o'%(sign,(v-512 if v&256 else v)&wordmask),
                           '%s=%012o'%(zero,v)))
        src=work/(form+'-templates-v57.s')
        src.write_text('\n'.join(text+['    halt']+data)+'\n',encoding='ascii')
        images=[]
        for backend in ('aap','simh'):
            out=work/(form+'-'+backend+'-v57')
            cmd=[prefix/'bin/p10run','--machine','pdp6','--emulator',backend,
                 '--mode','deposit','--exec-mode','step','--step-limit','10000',
                 '--timeout','30','--workdir',out,'--name','guest']
            for check in checks:cmd.extend(('--expect',check))
            env=dict(os.environ,P10PERF_AAP_V2='1')
            proc=subprocess.run([*cmd,src],env=env,capture_output=True,text=True,timeout=60)
            (work/(out.name+'.log')).write_text(proc.stdout+proc.stderr)
            assert proc.returncode==0,(out,proc.stdout,proc.stderr)
            report=(out/'guest.report.txt').read_text()
            assert 'result=PASS\n' in report,out
            images.append((out/'guest.dxr').read_bytes())
            if backend=='aap':
                assert 'termination=HALT\n' in report,out
                rows={int(op,8):(int(n),int(ticks)) for op,n,ticks in
                      re.findall(r'^P10PERF_OP_V1 ([0-7]{3}) (\d+) (\d+)$',report,re.M)}
                # Batch intervals include memory-bank interaction with
                # surrounding instructions. Validate accounting and exact
                # instruction counts, not an isolated-component upper bound.
                header=re.search(r'^P10PERF_V2 ([0-9a-f]{64}) (\d+) (\d+)$',report,re.M)
                assert header and 'P10PERF_END_V1' in report,out
                assert sum(n for n,t in rows.values())==int(header[2])
                assert sum(t for n,t in rows.values())==int(header[3])
                for op,count in [(0o200,2*len(values)),(0o240,len(values)),
                                 (0o242,len(values)),(0o405,len(values))]:
                    assert rows[op][0]==count and rows[op][1]>0,(form,oct(op),rows[op],count)
                print(form,'AAP instruction intervals',[(oct(op),rows[op]) for op in (0o200,0o240,0o242,0o405)],flush=True)
            else:
                assert 'HALT instruction, PC: 000000' in report,out
        assert images[0]==images[1],form
        print(form,'AAP/SIMH template results PASS',len(checks),flush=True)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cc1',type=Path)
    ap.add_argument('--baseline-cc1',type=Path)
    args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX'])
    cc1=(args.cc1 or Path(subprocess.check_output([prefix/'bin/pdp10-dec-none-gcc','-print-prog-name=cc1'],text=True).strip())).resolve()
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-pdp6-unspec-cost-v57.',dir=tmp))
    print('Evidence:',work,flush=True)
    total=recognized=0
    for name,compiler in [('candidate',cc1)]+([('baseline',args.baseline_cc1.resolve())] if args.baseline_cc1 else []):
        for arch,opt,bits in [('166','O2',71),('166','O2',72),('base','O2',71),('base','O2',72),('166','Os',71),('ka10','O2',71)]:
            count,matches=hook_probe(compiler,work/('%s-%s-%s-%d'%(name,arch,opt,bits)),arch,opt,bits,name=='baseline')
            total+=count
            recognized+=matches
            print(name,arch,opt,bits,count,'PASS',flush=True)
    print('Exceptional RTL cost assertions:',total,'recognized scalar patterns:',recognized)
    component_evidence()
    guest_templates(prefix,work)


if __name__=='__main__':
    main()
