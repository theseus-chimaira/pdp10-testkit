#!/usr/bin/env python3
"""G2.1: reconcile static output paths and queue dynamic/lowering review.

This is a source inventory, not a proof of legal RTL operands or of the
dynamic branches. Validate spellings against the actual host DAS object
encoder; do not treat DAS's strict-base flag as a Type 166 ISA oracle.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import runpy
import struct
import subprocess

HERE = Path(__file__).resolve().parent
OLD = runpy.run_path(str(HERE/'inventory-p10perf-source-v2.py'))
MD = runpy.run_path(str(HERE/'inventory-gcc-pdp6-md-v122.py'))
SUFFIX = {'pdp10_comparison_operator': ('L','E','LE','GE','N','G'),
          'pdp10_equality_operator': ('E','N')}
FIXED = {'JCRY0': (0o255,0o4), 'JCRY1': (0o255,0o2), 'JCRY': (0o255,0o6)}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def statements(template):
    """Split GCC logical instruction separators, not the comment %;.

    Keep literal payloads distinct from instructions at the current site.
    Static templates with embedded executable literal sequences must be
    reviewed separately, rather than flattening their bracket contents.
    """
    parts=[]; cur=[]; depth=0; comment=False; i=0
    while i<len(template):
        c=template[i]
        if template.startswith(r'\;',i) or template.startswith(r'\n',i) or c=='\n':
            if depth: raise ValueError('multistatement literal requires explicit review: '+template)
            parts.append(''.join(cur)); cur=[]; comment=False
            i+=1 if c=='\n' else 2; continue
        if comment:
            i+=1; continue
        if template.startswith('%;',i):
            comment=True; i+=2; continue
        if template.startswith('%_',i):
            i+=2; continue
        if template.startswith(r'\t',i):
            cur.append(' '); i+=2; continue
        if c=='[': depth+=1
        if c==']': depth-=1
        require(depth>=0,'unbalanced literal '+template)
        cur.append(c); i+=1
    require(depth==0,'unclosed literal '+template)
    parts.append(''.join(cur))
    return [' '.join(p.split()) for p in parts if p.strip()]


def describe(template, row, table):
    seq=[]
    for stmt in statements(template):
        if stmt=='#':
            require(row['kind']=='define_insn_and_split','unexpected split sentinel')
            seq.append(dict(kind='split-sentinel',text=stmt));continue
        m=re.fullmatch(r'([A-Za-z][A-Za-z0-9]*(?:%[R]?\d+)?)(?:\s+(.*))?',stmt)
        require(m is not None,'unclassified static template '+row['id']+': '+stmt)
        mnemonic=m[1].upper(); operand=m[2] or ''
        suffix=re.fullmatch(r'([A-Z]+)%R?(\d+)',mnemonic)
        if suffix:
            op=next((x for x in row['operands'] if x['number']==int(suffix[2]) and x['kind']=='match_operator'),None)
            require(op and op.get('predicate') in SUFFIX,'unclassified suffix '+stmt)
            names=[suffix[1]+s for s in SUFFIX[op['predicate']]]
        else:
            names=[mnemonic]
        enc=[]
        for name in names:
            if name in FIXED:
                opcode,ac=FIXED[name]; enc.append(dict(name=name,opcode='%03o'%opcode,fixed_ac='%02o'%ac))
            else:
                require(name in table,'unclassified DAS spelling '+name)
                enc.append(dict(name=name,opcode='%03o'%(table[name]&0o777),das_strict_base_flag=bool(table[name]&0o1000)))
        literal=[]
        for payload in re.findall(r'\[([^\[\]]*)\]',operand):
            # The entire static corpus contains only operand values and
            # POINT in literal pools. Fail closed on new payload syntax.
            if re.fullmatch(r'%[A-Z]?\d+(?:,,%[A-Z]?\d+)?',payload): k='operand-value'
            elif re.fullmatch(r'POINT 9,%W\d+,35',payload): k='byte-pointer-data'
            else: raise ValueError('unreviewed literal '+payload)
            literal.append(dict(kind=k,text=payload))
        require(len(literal)==operand.count('['),'nested literal requires review')
        # This is a template-family identity, not a fully instantiated
        # machine operand/address class. Those classes are closed in G5.
        family='template:'+sha((mnemonic+' '+operand).encode('ascii'))[:20]
        seq.append(dict(kind='instruction',family=family,text=stmt,mnemonic=mnemonic,encodings=enc,
                        operand_template=operand,literals=literal,
                        operand_printers=re.findall(r'%(?:[A-Za-z]?\d+|@)',operand)))
    return seq


def source_calls(text, names):
    """Extract exact balanced call arguments outside C strings/comments.

    Retain the source expressions, not speculative values of buffers.
    C actions in the generated compiler are already valid C; use a
    lexical mask solely to locate calls and match nesting.
    """
    mask=re.sub(r'"(?:\\[\s\S]|[^"\\])*"|\'(?:\\[\s\S]|[^\'\\])*\'|/\*[\s\S]*?\*/|//[^\n]*',
                lambda m: ''.join('\n' if c=='\n' else ' ' for c in m[0]),text)
    out=[]
    for m in re.finditer(r'\b('+names+r')\s*\(',mask):
        start=m.end(); depth=1; i=start
        while i<len(mask) and depth:
            depth+=(mask[i]=='(')-(mask[i]==')');i+=1
        require(depth==0,'unterminated call '+m[1])
        out.append(dict(function=m[1],line=text.count('\n',0,m.start())+1,
                        arguments=text[start:i-1].strip()))
    return out


def static_paths(v122,table):
    rows=[]; dynamic=[]; lowering=[]; excluded=[]
    for r in v122['definitions']:
        if r['classification']=='metadata':continue
        for g in r['generated']:
            fmt=g['output_format']; role=g['role']
            if r['classification']=='excluded':
                excluded.append(dict(id=r['id'],code=g['code'],role=role,reason=r['exclusion_reason']));continue
            if fmt in (1,2):
                for a in r['alternatives']:
                    t=a.get('template',r['action'][1:-1]);seq=describe(t,r,table)
                    rows.append(dict(id=a['id'],definition=r['id'],code=g['code'],line=r['line'],
                                     template=t,constraints=a['constraints'],sequence=seq))
            elif fmt==3:
                dynamic.append(dict(id=r['id'],code=g['code'],line=r['line'],
                    alternatives=[a['id'] for a in r['alternatives']],status='unresolved-dynamic-action'))
            elif fmt==0:
                lowering.append(dict(id=r['id']+('/split' if role=='split' else ''),code=g['code'],role=role,
                    line=r['line'],status='unresolved-lowering'))
            else:raise ValueError('unexpected GCC output format '+str(fmt))
    return rows,dynamic,lowering,excluded


def reconcile_outputs(want, rows, dynamic):
    got=[r['id'] for r in rows]+[a for r in dynamic for a in r['alternatives']]
    require(len(got)==len(set(got)) and set(got)==want,'missing or duplicate output alternative')


def negative_controls(want,rows,dynamic,by_id,table):
    row=by_id[rows[0]['definition']]
    checks={
        'omitted-static-path':lambda:reconcile_outputs(want,rows[1:],dynamic),
        'omitted-dynamic-root':lambda:reconcile_outputs(want,rows,dynamic[1:]),
        'duplicate-output-path':lambda:reconcile_outputs(want,rows+rows[:1],dynamic),
        'unknown-mnemonic':lambda:describe('NOTANOP %0,%1',row,table),
        'unknown-literal-payload':lambda:describe('move %0,[jrst 0]',row,table),
        'unknown-suffix-operand':lambda:describe('cam%99 %0,%1',row,table),
    }
    rejected={}
    for name,check in checks.items():
        try:check()
        except ValueError as exc:rejected[name]=str(exc)
        else:raise ValueError('negative control accepted: '+name)
    return rejected


def review_simple_dynamic(dynamic,by_id,table):
    """Explicitly reviewed simple output families, not guessed from strings.

    Each member's exact generated action remains in the ledger. These
    cases have no hidden instruction-emitting helpers except the two
    reviewed complex-subreg moves and POPJ. Operand legality is G5.
    """
    # These are reviewed source-order literal return branches. The code
    # below verifies their cardinality and retains each exact template.
    # Excluding an extended-only branch is valid only for the G1 domain.
    literal_guards={
        '*sgeu':('biased constant outside RH','biased constant fits RH'),
        '*sltu':('biased constant outside RH','biased constant fits RH'),
        '*native_qi_reg_load':('same AC','different AC'),
        '*native_qi_reg_store':('same AC','different AC'),
        '*native_hi_reg_load':('same AC','different AC'),
        '*native_hi_reg_store':('same AC','different AC'),
        'pdp10_sdivmodsi4_166':('constant divisor +1','alternative 0 register divisor','alternative 1 immediate divisor','alternative 2 literal divisor'),
        'zero_extendqisi2':('already zero extended','otherwise'),
        'zero_extendhisi2':('already zero extended','otherwise'),
        'zero_extendsi':('already zero extended','extension bits >18','extension bits ==18','extension bits <18'),
        '*extendqisi2_reg':('same AC','different AC'),
        '*extendqisi2':('already sign extended','already zero extended','otherwise'),
        'extendhisi2':('same AC already sign extended','otherwise'),
        'sign_extendsi':('already sign extended','extension >=18 and already zero extended','otherwise'),
        'truncsi':('retained bits <18','retained bits >=18'),
        'sign_extension_di':('alternative 0','adjacent AC overlap','otherwise'),
        'ADJSP_noKL10up_const':('negative adjustment','nonnegative adjustment'),
        '*combine_shift_left_right':('difference of constant shift counts',),
        '*combine_shift_right_left':('difference of constant shift counts',),
    }
    for row in dynamic:
        r=by_id[row['id']]; name=r['name']; body=row['generated_body']; cases=[]
        if name in ('MOVEI_sp','*move_from_sp'):
            templates={'MOVEI_sp':'movei %0,%a1','*move_from_sp':'movei %0,(17)'}
            cases=[('local-addressing',templates[name])]
            reason='TARGET_EXTENDED false in every qualified profile; XMoveI excluded'
        elif name.startswith('*call_') and 'pdp10_output_call_as_jrst_p (insn)' in body:
            # Source helper returns SIBLING_CALL_P || REG_NORETURN.
            matches=re.findall(r'return "([^"\n]+)";',body)
            require(len(matches)==2 and matches[0].startswith('jrst ') and matches[1].startswith('pushj 17,'),'call family changed '+name)
            cases=list(zip(('sibling-or-noreturn','ordinary-returning-call'),matches))
            reason='pdp10_output_call_as_jrst_p is SIBLING_CALL_P or REG_NORETURN; two output branches'
        elif re.fullmatch(r'\*movsi_(?:from_)?cdi_subreg_[048]+_[048]+',name):
            store=name.startswith('*movsi_from_')
            cases=[('validated word offset','movem %1,%0' if store else 'move %0,%1')]
            reason='Reviewed subreg output helpers emit exactly one word move/store; abort for invalid offset; helper-local operand numbering'
        elif name=='POPJ_17':
            cases=[('return','popj 17,')];reason='pdp10_output_return returns fixed POPJ'
        elif name=='pdp10_blt_setup':
            cases=[('alternative %s'%i,t) for i,t in enumerate((r'movei %0,(%2)\;hrl %0,%1',r'movei %0,%a2\;hrl %0,%1',r'movei %0,(%2)\;hrli %0,%a1',r'movei %0,%a2\;hrli %0,%a1'))]
            reason='Four explicit alternatives, invalid alternative aborts'
        elif name=='*movdf_notKI10up':
            cases=[('alternative 0 low-first overlap',r'move %Z0,%Z1\;move %0,%1'),
                   ('alternative 0 high-first',r'move %0,%1\;move %Z0,%Z1'),
                   ('alternative 1',r'setzb %0,%Z0'),
                   ('alternative 2',r'move %0,[%A1]\;movei %Z0,0'),
                   ('alternative 3',r'move %0,[%A1]\;move %Z0,[%B1]'),
                   ('alternative 4',r'setzm %0\;setzm %Z0'),
                   ('alternative 5',r'movem %1,%0\;movem %Z1,%Z0')]
            reason='Pre-KI10 pair moves; low-first on adjacent AC overlap or pair_load_low_first predicate; abort invalid alternative'
        elif name in literal_guards or r['kind']=='define_peephole':
            guards=literal_guards[name] if name in literal_guards else ('constant zero','constant one','otherwise')
            matches=re.findall(r'return "([^"\n]*)";',body)
            require(len(matches)==len(guards) and 'output_asm_insn' not in body,'literal return family changed '+row['id'])
            cases=list(zip(guards,matches));reason='Reviewed literal return branches; operand mutations and context predicates retained in generated body'
        elif name in ('MOVEI','*HLLM'):
            # Extended-addressing alternatives are outside G1.
            matches=re.findall(r'return "([^"\n]*)";',body)
            require('TARGET_EXTENDED' in body and matches[-1] in ('movei %0,%a1','hllm %1,%W0'),'local-address family changed '+name)
            cases=[('local-addressing',matches[-1])];reason='TARGET_EXTENDED false throughout the qualified profiles'
        elif name=='HRRZ':
            require('zero_extended_p (operands[0], 18, insn)' in body,'HRRZ predicate changed')
            cases=[('same AC already zero extended',''),('alternative 0 otherwise','hrrz %0,%W1'),('alternative 1 otherwise','hrrzm %1,%W0')]
            reason='Reviewed empty return and two-element template array indexed by which_alternative'
        elif name=='pdp10_pointer_integer':
            require('rtx_equal_p (operands[0], operands[1]) ? "" : "move %0,%1"' in body,'pointer move changed')
            cases=[('identical RTL',''),('different RTL','move %0,%1')];reason='Reviewed conditional return'
        elif name=='*addsi3_nested_const':
            cases=[('alternative 0 sum fits I','addi %0,%2'),('alternative 0 sum fits J','subi %0,%2'),('alternative 0 otherwise','add %0,[%2]'),
                ('other alternative sum fits S, local','movei %0,%2(%1)'),('other alternative sum fits I',r'move %0,%1\;addi %0,%2'),
                ('other alternative sum fits J',r'move %0,%1\;subi %0,%2'),('other alternative otherwise',r'move %0,%1\;add %0,[%2]')]
            reason='Reviewed constant-sum, immediate and literal paths; extended XMOVEI excluded'
        elif name in ('*sgeu_plus','*sltu_plus'):
            # Two independent immediate-eligibility decisions. Retain the
            # Cartesian branch domain even if some values cannot co-occur.
            prefix=r'movei %0,0\;' if name=='*sgeu_plus' else ''
            tail=r'movei %0,1' if name=='*sgeu_plus' else r'tdza %0,%0\;movei %0,1'
            for first in ('literal','immediate'):
                for second in ('literal','immediate'):
                    a='caml %1,[%2]' if first=='literal' else 'cail %1,%2'
                    b='caml %1,[%3]' if second=='literal' else 'cail %1,%3'
                    cases.append(('first '+first+', second '+second,prefix+a+r'\;'+b+r'\;'+tail))
            reason='Reviewed two sequential immediate-versus-literal compares and final boolean materialization; operand feasibility deferred'
        else:continue
        row.update(status='reviewed-output-family',review_reason=reason,
                   branches=[dict(id=row['id']+'/branch%d'%i,condition=c,sequence=describe(t,r,table)) for i,(c,t) in enumerate(cases)])


def check_alias_source(root):
    das=(root/'das/das.c').read_text(); block=das.split("if (m == DAS_OP4('J','C','R','Y'))",1)[1].split('for (i =',1)[0]
    for x in ('*op = 0255U;',"*q == '1'",'*ac = 02U;',"*q == '0'",'*ac = 04U;', '*ac = 06U;'):
        require(x in block,'DAS JCRY alias source changed')
    backend=(root/'pdp10-gcc/gcc/config/pdp10/pdp10.c').read_text()
    block=backend.split('condition_string (condition)',1)[1].split('/* Decode PS',1)[0]
    require(re.search(r'"", "L", "E", "LE", "A", "GE", "N", "G"',block),'condition suffix table changed')
    for code,n in [('LT',1),('EQ',2),('LE',3),('GE',5),('NE',6),('GT',7)]:
        require('case %s: return string[%d];'%(code,n) in block,'condition mapping changed')
    for predicate, codes in [('pdp10_comparison_operator',('EQ','NE','LT','LE','GT','GE')),('pdp10_equality_operator',('EQ','NE'))]:
        block=backend.split('\n'+predicate+' (op, mode)',1)[1].split('\n}',1)[0]
        actual=set(re.findall(r'\b(?:EQ|NE|LT|LE|GT|GE)\b',block))
        require(actual==set(codes),'comparison predicate changed '+predicate)


def encoder_probe(assembler,work,encodings):
    """Check concrete word encodings; do not claim semantic execution."""
    src=work/'static-spellings-v123.s'; obj=work/'static-spellings-v123.dobj'
    names=sorted(encodings)
    lines=['.text','.globl probe','probe:']
    expected=[]
    for name in names:
        e=encodings[name];op=int(e['opcode'],8);ac=int(e.get('fixed_ac','01'),8)
        lines.append(' '+name.lower()+(' 0200' if 'fixed_ac' in e else ' 1,0200'))
        expected.append((op<<27)|(ac<<23)|0o200)
    src.write_text('\n'.join(lines)+'\n',encoding='ascii')
    proc=subprocess.run([str(assembler),'-c','-o',str(obj),str(src)],capture_output=True,text=True)
    (work/'das-v123.log').write_text(proc.stdout+proc.stderr,encoding='utf-8')
    require(proc.returncode==0,'DAS spelling probe failed: '+proc.stderr)
    raw=obj.read_bytes();require(len(raw)%8==0,'unaligned DOBJ');w=struct.unpack('<%dQ'%(len(raw)//8),raw)
    require(w[1]>>18==len(names),'DOBJ text size mismatch')
    require(list(w[5:5+len(names)])==expected,'DAS numeric encoding mismatch')
    return dict(count=len(names),source_sha256=sha(src.read_bytes()),object_sha256=sha(raw),
                words={n:'%012o'%w for n,w in zip(names,expected)})


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--git-root',type=Path,required=True)
    ap.add_argument('--build-gcc',type=Path,required=True)
    ap.add_argument('--assembler',type=Path,required=True)
    ap.add_argument('--work',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args();root=args.git_root.resolve();gcc=root/'pdp10-gcc';backend=gcc/'gcc/config/pdp10'
    prior=HERE.parent/'manifests/PDP6-GCC-MD-INVENTORY-20261204-V122.json'
    v122=json.loads(prior.read_text(encoding='ascii'))
    for path,digest in v122['source_sha256'].items():require(sha((gcc/path).read_bytes())==digest,'stale V122 source '+path)
    generated=(args.build_gcc/'insn-output.c').read_bytes()
    require(sha(generated)==v122['generated_output_sha256'],'stale generated output')
    require(sha((args.build_gcc/'cc1').read_bytes())==v122['cc1_sha256'],'stale cc1')
    # Reuse the independent V122 parser/table cross-check, not the manifest alone.
    reviewed,_=MD['inventory'](backend/'pdp10.md',generated.decode('ascii'))
    require(reviewed==v122['definitions'],'V122 definition mismatch')
    table=OLD['mnemonic_table'](root/'das/das.c');check_alias_source(root)
    rows,dynamic,lowering,excluded=static_paths(v122,table)
    # Exact per-definition and alternative coverage reconciliation.
    want={a['id'] for r in reviewed if r['classification']=='candidate' and any(g['output_format'] for g in r.get('generated',[])) for a in r['alternatives']}
    reconcile_outputs(want,rows,dynamic)
    # Attach actual generated C bodies and direct calls for every dynamic root.
    text=generated.decode('ascii')
    for row in dynamic:
        code=row['code'];m=re.search(r'^output_%d \(operands, insn\)\n.*?^\{\n(.*?)^\}\n'%code,text,re.M|re.S)
        require(m is not None,'missing generated output function '+str(code))
        row['generated_body']=m[1];row['calls']=source_calls(m[1],r'output_asm_insn|pdp10_\w+|sprintf|strcat|strcpy|snprintf')
    # Use the actual genemit output. This includes quoted preparation
    # actions, optional peephole2 preparation and implicit RTL emission.
    emit=(args.build_gcc/'insn-emit.c').read_bytes()
    regenerated=subprocess.check_output([str((args.build_gcc/'genemit').resolve()),'pdp10.md'],cwd=backend)
    require(emit==regenerated,'retained genemit output differs')
    emittext=emit.decode('ascii')
    by_id={r['id']:r for r in reviewed}
    for row in lowering:
        r=by_id[row['id'].removesuffix('/split')]
        fn='gen_'+(r['name'] if row['role']=='define_expand' else ('split_' if row['role']=='split' else 'peephole2_')+str(row['code']))
        m=re.search(r'^'+re.escape(fn)+r' \([^\n]*\)\n.*?^\{\n(.*?)^\}\n',emittext,re.M|re.S)
        require(m is not None,'missing generated lowering '+fn)
        row['generated_function']=fn;row['generated_body']=m[1]
        row['calls']=source_calls(m[1],r'gen_\w+|emit_\w+|pdp10_\w+|force_reg|expand_\w+')
    review_simple_dynamic(dynamic,by_id,table)
    controls=negative_controls(want,rows,dynamic,by_id,table)
    direct={n:source_calls((backend/n).read_text(encoding='ascii'),r'output_asm_insn|asm_fprintf') for n in ('pdp10.c','pdp10.h','gas.h','none.h')}
    # Also queue stream writers, which can bypass output_asm_insn.
    writers={n:source_calls((backend/n).read_text(encoding='ascii'),r'fprintf|fputs|fputc|assemble_integer|output_asm_label') for n in ('pdp10.c','pdp10.h','gas.h','none.h')}
    sequences=[r['sequence'] for r in rows]+[b['sequence'] for r in dynamic for b in r.get('branches',[])]
    encodings={e['name']:e for seq in sequences for s in seq if s['kind']=='instruction' for e in s['encodings']}
    args.work.mkdir(parents=True,exist_ok=False)
    probe=encoder_probe(args.assembler.resolve(),args.work,encodings)
    files=[root/'das/das.c',backend/'gas.h',backend/'none.h',gcc/'gcc/final.c',gcc/'gcc/genemit.c',HERE/'inventory-gcc-pdp6-md-v122.py',HERE/'inventory-p10perf-source-v2.py',Path(__file__)]
    result=dict(schema='gcc-pdp6-emission-v123',parent_sha256=sha(prior.read_bytes()),
        source_sha256={str(p.resolve().relative_to(root)):sha(p.read_bytes()) for p in files},
        assembler_sha256=sha(args.assembler.read_bytes()),cc1_sha256=v122['cc1_sha256'],generated_emit_sha256=sha(emit),genemit_sha256=sha((args.build_gcc/'genemit').read_bytes()),
        static_paths=rows,dynamic_roots=dynamic,lowering_roots=lowering,excluded=excluded,
        direct_output_calls=direct,stream_writer_calls=writers,encoder_probe=probe,negative_controls=controls,
        scope='G2.1 static templates plus bounded G2.2 simple dynamic output families; lowering and other C/H output sites inventoried, not fully reviewed; G3 and G5 pending',
        source_complete=False,deployment_ready=False)
    with args.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('Static paths',len(rows),'dynamic roots',len(dynamic),'dynamic paths',sum(len(r['alternatives']) for r in dynamic),'lowering roots',len(lowering))
    print('Reviewed dynamic roots:',sum(r['status']=='reviewed-output-family' for r in dynamic))
    print('Statements:',Counter(s['kind'] for r in rows for s in r['sequence']),'empty paths',sum(not r['sequence'] for r in rows))
    print('DAS spellings',probe['count'],'direct sites', {k:len(v) for k,v in direct.items()},'stream writer sites',{k:len(v) for k,v in writers.items()})


if __name__=='__main__':main()
