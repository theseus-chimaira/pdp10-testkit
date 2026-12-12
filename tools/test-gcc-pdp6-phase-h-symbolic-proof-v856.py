#!/usr/bin/env python3
"""Direct RTL selector-proof checks using the existing GDB test mechanism."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--cc1',type=Path,required=True)
p.add_argument('--work',type=Path,required=True)
a=p.parse_args(); w=a.work.resolve();w.mkdir();cc=a.cc1.resolve()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
(w/'probe.c').write_text('int f(int x) { return x + 1; }\n',encoding='ascii')
lines=['set pagination off','set confirm off','break rest_of_compilation',
       'run -quiet -march=pdp6 -munextended -Os %s -o %s'%(w/'probe.c',w/'probe.s')]
expected={}
def cint(n):return 'gen_rtx_CONST_INT(VOIDmode,%dLL)'%n
def check(name,expr,want):
    expected[name]=int(want)
    lines.append('printf "CHECK %s %%d\\n", (int)(%s)'%(name,expr))
def pointer(size,pos,y=0o777777,ix=0):return (pos<<30)|(size<<24)|(ix<<18)|y
# Check all valid hardware P/S pairs and every residual count.  The
# independent oracle executes the byte-position recurrence explicitly.
for size in range(1,37):
    for pos in range(37-size):
        for n in range(36//size):
            q=pos;no_carry=True
            for _ in range(n):
                q-=size
                if q<0:
                    no_carry=False;q=36-size
            check('p_%d_%d_%d'%(size,pos,n),'pdp10_typed_ibp_no_carry_v613(%s,%d,%d)'%(cint(pointer(size,pos)),size,n),no_carry)
# Incorrect size, invalid P/S, I/X, and unknown register must fail closed.
for i,(value,size,n) in enumerate(((pointer(9,27,0,1),9,3),(pointer(9,27,0,0o20),9,3),(pointer(9,28),9,1),(pointer(9,27),18,1),(pointer(9,27),9,-1),(0,9,1))):
    check('reject_%d'%i,'pdp10_typed_ibp_no_carry_v613(%s,%d,%d)'%(cint(value),size,n),False)
check('hard_reg','pdp10_typed_ibp_no_carry_v613(gen_rtx_REG(SImode,3),9,1)',False)
lines += ['call start_sequence()','set $p=gen_reg_rtx(SImode)','set $q=gen_reg_rtx(SImode)','set $r=gen_reg_rtx(SImode)', 'call emit_insn(gen_MOVEI($p,%s))'%cint(0o777777), 'call emit_insn(gen_rtx_fmt_ee(SET,VOIDmode,$q,gen_rtx_fmt_ee(IOR,SImode,$p,%s)))'%cint(pointer(9,27,0)), 'call emit_move_insn($r,$q)']
check('constructed','pdp10_typed_ibp_no_carry_v613($r,9,3)',True)
check('constructed_too_far','pdp10_typed_ibp_no_carry_v613($r,9,4)',False)
lines += ['call emit_label(gen_label_rtx())']
check('label_boundary','pdp10_typed_ibp_no_carry_v613($r,9,3)',False)
lines += ['call end_sequence()','call start_sequence()','set $p=gen_reg_rtx(SImode)','set $q=gen_reg_rtx(SImode)','call emit_move_insn($q,$p)']
check('undefined_pseudo','pdp10_typed_ibp_no_carry_v613($q,9,1)',False)
lines += ['call end_sequence()', 'call start_sequence()',
          'set $p=gen_reg_rtx(SImode)', 'set $q=gen_reg_rtx(SImode)',
          'set $r=gen_reg_rtx(SImode)',
          'call emit_insn(gen_rtx_fmt_ee(SET,VOIDmode,$q,gen_rtx_fmt_ee(AND,SImode,$p,%s)))'%cint(0o777777),
          'call emit_insn(gen_rtx_fmt_ee(SET,VOIDmode,$r,gen_rtx_fmt_ee(IOR,SImode,$q,%s)))'%cint(pointer(9,27,0))]
check('masked_unknown','pdp10_typed_ibp_no_carry_v613($r,9,3)',True)
check('masked_unknown_cross','pdp10_typed_ibp_no_carry_v613($r,9,4)',False)
lines += ['call emit_label(gen_label_rtx())']
check('masked_label_boundary','pdp10_typed_ibp_no_carry_v613($r,9,3)',False)
lines += ['call end_sequence()', 'call start_sequence()',
          'set $p=gen_reg_rtx(SImode)', 'set $q=gen_reg_rtx(SImode)',
          'set $r=gen_reg_rtx(SImode)',
          'call emit_insn(gen_rtx_fmt_ee(SET,VOIDmode,$q,gen_rtx_fmt_ee(AND,SImode,$p,%s)))'%cint(0o1777777),
          'call emit_insn(gen_rtx_fmt_ee(SET,VOIDmode,$r,gen_rtx_fmt_ee(IOR,SImode,$q,%s)))'%cint(pointer(9,27,0))]
check('mask_retains_selector_bit','pdp10_typed_ibp_no_carry_v613($r,9,3)',False)
# Inspect the optional symbolic result of the same bounded proof.
# No low-half OR, unknown AND, call/label boundary or non-symbolic
# address may be treated as a relocatable literal.
lines += ['call end_sequence()', 'call start_sequence()',
          'set $sym=gen_rtx_fmt_s(SYMBOL_REF,SImode,"probe_origin_v855")',
          'set $symbol_out=(rtx *)malloc(sizeof(rtx))',
          'set $encoding_out=(pdp10_word36 *)malloc(sizeof(pdp10_word36))',
          'set $lh_out=(unsigned int *)malloc(sizeof(unsigned int))']
def symbolic(name, expr, want, expected_word=None):
    lines.extend(['set *$symbol_out=0','set *$encoding_out=0','set *$lh_out=0'])
    check(name+'_known','pdp10_local_pointer_proof_v844(%s,$lh_out,$symbol_out,$encoding_out)'%expr,True)
    check(name+'_symbol','*$symbol_out == $sym',want)
    if expected_word is not None:
        check(name+'_encoding','*$encoding_out == %dULL'%expected_word,True)
for pos in (0,9,18,27):
    word=pointer(9,pos,5)
    symbolic('literal_%d'%pos,'pdp10_plus_constant_word36($sym,%dULL)'%word,True,word)
    check('origin_%d'%pos,'pdp10_known_byte_origin_v833(pdp10_plus_constant_word36($sym,%dULL))'%word,27-pos)
lines += ['set $p=gen_reg_rtx(SImode)','set $q=gen_reg_rtx(SImode)',
          'set $r=gen_reg_rtx(SImode)',
          'call emit_insn(gen_MOVEI($p,pdp10_plus_constant_word36($sym,5)))',
          'call emit_insn(gen_rtx_fmt_ee(SET,VOIDmode,$q,gen_rtx_fmt_ee(IOR,SImode,$p,%s)))'%cint(pointer(9,27,0)),
          'call emit_move_insn($r,$q)']
symbolic('movei_copy','$r',True,pointer(9,27,5))
lines += ['set $t=gen_reg_rtx(SImode)',
          'call emit_insn(gen_rtx_fmt_ee(SET,VOIDmode,$t,gen_rtx_fmt_ee(IOR,SImode,$r,%s)))'%cint(2)]
symbolic('low_or','$t',False)
lines += ['set $t=gen_reg_rtx(SImode)',
          'call emit_insn(gen_rtx_fmt_ee(SET,VOIDmode,$t,gen_rtx_fmt_ee(AND,SImode,$p,%s)))'%cint(0o777777)]
symbolic('masked_address','$t',False)
lines += ['call emit_label(gen_label_rtx())','set *$symbol_out=0']
check('symbol_label','pdp10_local_pointer_proof_v844($r,$lh_out,$symbol_out,$encoding_out)',False)
check('symbol_label_result','*$symbol_out == 0',True)
lines += ['call free($symbol_out)','call free($encoding_out)','call free($lh_out)']
lines+=['call end_sequence()','set optimize_size=0']
check('speed_mode','pdp10_typed_ibp_no_carry_v613(%s,9,3)'%cint(pointer(9,27)),False)
script=w/'probe.gdb';script.write_text('\n'.join(lines)+'\n',encoding='ascii')
with (w/'probe.log').open('wb') as out:
    subprocess.run(['gdb','-nx','-batch','-x',script,cc],stdout=out,stderr=subprocess.STDOUT,check=True,timeout=240)
actual={k:int(v) for k,v in re.findall(r'^CHECK (\w+) (-?\d+)$',(w/'probe.log').read_text(),re.M)}
errors=[k for k in expected if actual.get(k)!=expected[k]]
report=dict(schema='gcc-pdp6-phase-h-symbolic-proof-v856',compiler_sha256=sha(cc),script_sha256=sha(script),expected=len(expected),actual=len(actual),errors=errors,log_sha256=sha(w/'probe.log'))
(w/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(report,flush=True)
assert actual==expected
