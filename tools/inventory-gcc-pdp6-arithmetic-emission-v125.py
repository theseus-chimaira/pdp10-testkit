#!/usr/bin/env python3
"""G2.2 word/pair movement and integer arithmetic emission supplement.

Preserve source-bound ordered template families. The literal sequences
include branch displacements and accumulator operands; opcode envelopes
are not assertions of operand feasibility or execution equivalence.
"""
import argparse
import json
from pathlib import Path
import re
import runpy

HERE = Path(__file__).resolve().parent
BIT = runpy.run_path(str(HERE/'inventory-gcc-pdp6-bitfield-emission-v124.py'))
V = BIT['V']
sha, require = V['sha'], V['require']

# Helper branch expressions are ordered, with optional subexpressions
# and references to separately reviewed helpers. The exact operand
# manipulation and output arguments remain bound to the C source.
HELPERS = {
    'pdp10_output_packed_parm_byte_load': [
        ('indexed or nonregister address; exact 9-bit POINT, signed extension if required', 'LDB (TRNE ORCMI)?'),
    ],
    'pdp10_output_movsi': [
        ('alt0 packed parameter byte', '@pdp10_output_packed_parm_byte_load'),
        ('alt10 packed nonaligned word store, preserve both adjacent fields', 'MOVE LSH @output_bitfield_move @output_bitfield_move'),
        ('alt0 static packed SI fragment, optional reposition at high end', '@pdp10_output_static_packed_si_fragment LSH?'),
        ('alt0 frame array byte, rebuild POINT; optional signed extension', 'LDB (TRNE ORCMI)?'),
        ('alt0 nonframe byte metadata, residual displacement and P/S correction', 'LDB (TRNE ORCMI)?'),
        ('alt1/2 constant byte pointer, preserve all 36 bits via literal', 'MOVE'),
        ('alt2 extended address', 'EXCLUDED'),
        ('alt7 length2 inline constant data word; nocache length is 1', 'EXCLUDED'),
        ('default alternatives 0..10 in order; alt11 belongs to cache-only root', '{MOVE,MOVEI,MOVSI,SETO,HRLOI,HRROI,SETZM,SETOM,MOVEM}'),
    ],
    'pdp10_output_movdi': [
        ('both parts unused (nonvolatile source and hard AC pair)', ''),
        ('alt0 one word unused', 'MOVE'),
        ('alt0 both live: low first for address overlap or dst=src+1; equal pair no output; otherwise high first', 'MOVE? MOVE?'),
        ('alt1 zero: one live or both live', '{SETZ,SETZB}'),
        ('alt2 positive immediate: one or both live', 'MOVEI MOVEI?'),
        ('alt3 negative immediate native71: high sign if live; low zero/subtract and replicated sign if live', 'SETO? (SETZ SUBI TLZ TLO)?'),
        ('alt3 negative immediate raw72: high sign if live, low MOVNI if live', 'SETO? MOVNI?'),
        ('alt4 one or two one-word literals, A/B halves', 'MOVE MOVE?'),
        ('alt5 memory zero', 'SETZM SETZM'),
        ('alt6 memory pair store, no DMOVEM', 'MOVEM MOVEM'),
        ('have_dmove nonzero; not passed by the pre-KI10 MD root', 'EXCLUDED'),
    ],
    'pdp10_output_addsi': [
        ('alt0 packed parameter byte into reserved AC0, then add', '@pdp10_output_packed_parm_byte_load ADD'),
        ('alt0 nonframe byte history, tree absolute bit position minus register word offset', 'LDB (TRNE ORCMI)? ADD'),
        ('alt0 PLUS history, aconst/byteoff adjustment', 'LDB (TRNE ORCMI)? ADD'),
        ('alt0 PLUS array field, positive metadata offset and aligned field start', 'LDB (TRNE ORCMI)? ADD'),
        ('alt0 REG likely byte pointer, retain pointer selector', 'MOVE LDB (TRNE ORCMI)? ADD'),
        ('alt0 PLUS likely byte pointer, optional displacement', 'MOVE ADDI? LDB (TRNE ORCMI)? ADD'),
        ('alt0 general nonframe byte metadata, explicit or residual displacement and selector', 'LDB (TRNE ORCMI)? ADD'),
        ('alt0 ordinary register/memory addition', 'ADD'),
        ('alt1 immediate', 'ADDI'),
        ('alt2 negative immediate', 'SUBI'),
        ('alt3 local indexed byte pointer: Y then original left half', 'MOVEI HRLI'),
        ('alt3 local indexed word address', 'MOVEI'),
        ('alt3 extended indexed address', 'EXCLUDED'),
        ('alt4 full literal', 'ADD'),
        ('alt5 memory destination', 'ADDM'),
        ('alt6 increment memory', 'AOS'),
        ('alt7 decrement memory', 'SOS'),
        ('invalid alternative or failed symbolic byte pointer decomposition', 'ABORT'),
    ],
}
SINKS = r'output_asm_insn|sprintf|snprintf|output_bitfield_move|pdp10_output_packed_parm_byte_load|pdp10_output_static_packed_si_fragment'
SINK_MAP = {
    'pdp10_output_packed_parm_byte_load': [0]*5,
    'pdp10_output_movsi': [0]+[1]*5+[2]*2+[3]*5+[4]*5,
    'pdp10_output_movdi': [5]*3,
    'pdp10_output_addsi': [0]*2+[1]*6+[2]*6+[3]*6+[4]*5+[5]*6+[6]*7+[10],
}


def strings(body):
    """Retain literal templates in source order, excluding comments."""
    return re.findall(r'"((?:\\.|[^"\\])*)"',V['OLD']['code_lines'](body))


def branch(condition, indexes, templates, **extra):
    return dict(condition=condition,template_indexes=indexes,
                templates=[templates[i] for i in indexes],**extra)


def arithmetic(name, body):
    """Map every wide arithmetic/shift template, including exclusions."""
    ts=strings(body); b=[]; excluded=[]
    if name=='adddi3_71_no_dadd':
        require(len(ts)==13,'adddi template count')
        for i,desc in ((0,'reg/mem'),(2,'positive immediate'),(4,'negative immediate native166'),(6,'negative immediate portable base'),(10,'full literal')):
            for offset in (0,1):
                b.append(branch(desc+('; distinct pair' if offset else '; same pair'),[i+offset,12],ts))
        excluded=[8,9]
    elif name=='subdi3_71_no_dadd':
        require(len(ts)==5,'subdi native71 template count')
        for i,arch in ((1,'native166'),(2,'portable base')):
            for copy in (False,True):
                b.append(branch(arch+('; alternative1 pair copy' if copy else '; alternative0'),([0] if copy else [])+[i,4],ts))
        excluded=[3]
    elif name=='subdi3_raw72':
        require(len(ts)==2,'subdi raw72 template count')
        b=[branch('alternative0; CRY0, no sign repair',[1],ts),branch('alternative1 pair copy; CRY0, no sign repair',[0,1],ts)]
    elif name=='muldi3_raw72':
        require(len(ts)==4,'muldi raw72 template count')
        b=[branch('raw72 low product including minimum signed word case, followed by two cross products; internal skips/jumps retained',[0,1,2,3],ts)]
    elif name=='LSHC_right_71':
        require(len(ts)==4,'right shift template count')
        b=[branch('length1: constant right count >=36',[2],ts,operand_transform='count - 1'),
           branch('constant count 0..18: generated mask',[3],ts,operand_transform='mask=(0777777 << (18+n)) & 0777777; n is negative count'),
           branch('alternative0 variable indexed count, preserve low sign',[0],ts),
           branch('alternative1 other immediate count',[1],ts)]
    elif name=='*ashldi3_71bit':
        require(len(ts)==8,'left shift template count')
        b=[branch('length3: count >=36',[3,7],ts,operand_transform='count + 1'),
           branch('length4: immediate n<18',[4,6],ts,operand_transform='mask=0400000 >> n'),
           branch('length4: immediate n>=18',[5,6],ts,operand_transform='mask=0400000 >> (n-18)'),
           *[branch('length5: alternative%d'%i,[i,7],ts) for i in range(3)]]
    else: raise ValueError('unknown arithmetic root '+name)
    used={i for x in b for i in x['template_indexes']}
    require(not used.intersection(excluded) and used.union(excluded)==set(range(len(ts))),'unclassified wide template '+name)
    return b,[dict(index=i,template=ts[i],reason='!TARGET_166 later CPU branch outside qualified profiles') for i in excluded]


def template_names(t):
    # All selected wide templates use fixed mnemonic spellings. The
    # sprintf substitutions in operands remain exact source expressions.
    out=set()
    for stmt in V['statements'](t):
        m=re.fullmatch(r'([A-Za-z][A-Za-z0-9]*)(?:\s+.*)?',stmt)
        require(m is not None,'unknown arithmetic template '+stmt)
        out.add(m[1].upper())
    return out


def verify_roots(rows,want):
    ids=[r['id'] for r in rows];paths=[a for r in rows for a in r['alternatives']]
    require(len(ids)==len(set(ids)) and set(ids)==want,'missing or duplicate arithmetic root')
    require(len(paths)==len(set(paths)) and len(paths)==44,'arithmetic alternative count mismatch')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--git-root',type=Path,required=True);p.add_argument('--assembler',type=Path,required=True)
    p.add_argument('--work',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();root=a.git_root.resolve();backend=root/'pdp10-gcc/gcc/config/pdp10';c=backend/'pdp10.c';src=c.read_text(encoding='ascii')
    manifests=HERE.parent/'manifests';files=[manifests/x for x in ('PDP6-GCC-MD-INVENTORY-20261204-V122.json','PDP6-GCC-EMISSION-20261204-V123.json','PDP6-GCC-BITFIELD-EMISSION-20261204-V124.json')]
    md,parent,bit=[json.loads(f.read_text()) for f in files]
    require(sha(files[0].read_bytes())==parent['parent_sha256'] and sha(files[1].read_bytes())==bit['parent_sha256'] and sha(files[0].read_bytes())==bit['md_parent_sha256'],'stale parent chain')
    for j in (md,parent,bit):
        for path,digest in j['source_sha256'].items():
            f=(root/'pdp10-gcc'/path) if j is md else root/path
            require(sha(f.read_bytes())==digest,'stale parent source '+path)
    require(sha(a.assembler.read_bytes())==parent['assembler_sha256']==bit['assembler_sha256'],'stale staged assembler')
    helpers={};names=set()
    for name,branches in HELPERS.items():
        line,b=BIT['body'](src,name);sinks=[x for x in V['source_calls'](b,SINKS) if x['line']!=1]
        require(len(sinks)==len(SINK_MAP[name]),'unmapped sink '+name)
        for s,i in zip(sinks,SINK_MAP[name]):s.update(source_line=line+s['line']-1,branch=name+'/branch%d'%i)
        helpers[name]=dict(line=line,body_sha256=sha(b.encode('ascii')),body=b,sinks=sinks,
                           literal_strings=strings(b),branches=[dict(id=name+'/branch%d'%i,condition=g,expression=e) for i,(g,e) in enumerate(branches)])
        for _,e in branches:names.update(BIT['mnemonics'](e))
    mapping={'*movsi_nocache':'pdp10_output_movsi','*movdi':'pdp10_output_movdi','*addsi3':'pdp10_output_addsi'}
    wide={'adddi3_71_no_dadd','subdi3_71_no_dadd','subdi3_raw72','muldi3_raw72','LSHC_right_71','*ashldi3_71bit'}
    want={'define_insn:'+n for n in set(mapping)|wide};rows=[];done={r['id'] for r in bit['roots']}
    for r in parent['dynamic_roots']:
        if r['id'] not in want:continue
        require(r['status']=='unresolved-dynamic-action' and r['id'] not in done,'already reviewed '+r['id'])
        name=r['id'].split(':',1)[1];b=r['generated_body']
        row=dict(id=r['id'],code=r['code'],line=r['line'],alternatives=r['alternatives'],generated_body_sha256=sha(b.encode('ascii')),status='reviewed-output-family')
        if name in mapping:
            h=mapping[name];require(any(x['function']==h for x in r['calls']),'missing MD helper '+h)
            row['helper']=h;row['branches']=[dict(condition='exact MD argument adaptation',expression='@'+h)]
        else:
            row['branches'],row['excluded_templates']=arithmetic(name,b)
            for x in row['branches']:
                for t in x['templates']:names.update(template_names(t))
        for i,x in enumerate(row['branches']):x['id']=r['id']+'/branch%d'%i
        rows.append(row)
    verify_roots(rows,want)
    rejected={}
    for k,bad in [('omitted-root',rows[1:]),('duplicate-root',rows+rows[:1])]:
        try:verify_roots(bad,want)
        except ValueError as exc:rejected[k]=str(exc)
        else:raise ValueError('negative control accepted '+k)
    # Test the explicit source template cardinality check independently.
    try:arithmetic('subdi3_raw72','return "move %0,%1";')
    except ValueError as exc:rejected['missing-wide-template']=str(exc)
    else:raise ValueError('missing wide template accepted')
    table=V['OLD']['mnemonic_table'](root/'das/das.c');enc={}
    for n in sorted(names):
        if n in V['FIXED']:
            op,ac=V['FIXED'][n];enc[n]=dict(name=n,opcode='%03o'%op,fixed_ac='%02o'%ac)
        else:
            require(n in table,'unknown DAS spelling '+n)
            enc[n]=dict(name=n,opcode='%03o'%(table[n]&0o777),das_strict_base_flag=bool(table[n]&0o1000))
    a.work.mkdir(parents=True,exist_ok=False);probe=V['encoder_probe'](a.assembler.resolve(),a.work,enc)
    prior_names=set(parent['encoder_probe']['words'])|set(bit['encoder_probe']['words']);new=sorted(names-prior_names)
    result=dict(schema='gcc-pdp6-arithmetic-emission-v125',parent_sha256={f.name:sha(f.read_bytes()) for f in files},
        source_sha256={str(x.relative_to(root)):sha(x.read_bytes()) for x in (c,backend/'pdp10.h',backend/'pdp10.md',Path(__file__).resolve())},
        assembler_sha256=sha(a.assembler.read_bytes()),helpers=helpers,roots=rows,encodings=enc,encoder_probe=probe,new_spellings=new,negative_controls=rejected,
        scope='word/pair movement and native71/raw72 arithmetic/shift output families; semantic and cost qualification deferred',source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('MD roots',len(rows),'paths',sum(len(r['alternatives']) for r in rows),'root branches',sum(len(r['branches']) for r in rows))
    print('helpers',len(helpers),'branches',sum(len(h['branches']) for h in helpers.values()),'mapped sinks',sum(len(h['sinks']) for h in helpers.values()))
    print('spellings',len(enc),'new',new,'negative controls',len(rejected))


if __name__=='__main__':main()
