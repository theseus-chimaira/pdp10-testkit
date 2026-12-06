#!/usr/bin/env python3
"""G2.2: reviewed byte/halfword/bitfield output-family supplement.

Branch sequences below are ordered, parameterized opcode families, not
claims about all operand combinations. @ denotes another reviewed helper,
? denotes an optional subsequence, and * denotes a bounded repetition.
Exact C bodies and sink expressions preserve operand and guard details.
Do not treat an excluded invalid RTL path as successful execution.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import runpy
import struct
import subprocess

HERE = Path(__file__).resolve().parent
V = runpy.run_path(str(HERE/'inventory-gcc-pdp6-emission-v123.py'))
sha, require = V['sha'], V['require']

# Each entry is (guard/branch, ordered emission expression). Optional
# and repeated instructions are explicit; parameter values are specified
# in the guard text and retained in the exact source body.
FAMILIES = {
    'output_halfword_move': [
        ('store: source and destination halves L/R, extend false', 'H{LL,LR,RL,RR}M'),
        ('load: source and destination halves L/R, zero extend', 'H{LL,LR,RL,RR}Z'),
        ('load: source and destination halves L/R, sign extend', 'H{LL,LR,RL,RR}E'),
    ],
    'output_bitfield_move': [
        ('nested MEM or MEM+constant, valid len/pos; load or store; nonzero wordoff optional; signed 9-bit load adds extension',
         'HRRZ ADDI? TLO {LDB,DPB} (TRNE ORCMI)?'),
        ('aligned 18-bit half, unsigned/nonextend; swap register/memory roles as source specifies', '@output_halfword_move'),
        ('same AC and already extended at pos; nonextend', 'LSH'),
        ('nonextend ordinary pointer or POINT literal, PRE_INC optionally prefixes I', '{LDB,DPB,ILDB,IDPB}'),
        ('sign or POST_INC outside nested MEM branch; !TARGET_XKL2', 'ABORT'),
        ('XKL2 EXTEND and signed/postincrement byte opcodes', 'EXCLUDED'),
    ],
    'pdp10_output_load_unsigned_byte': [
        ('PRE_INC packed COMPONENT_REF with known bit position; local POINT 9 indexed', 'LDB'),
        ('QI REG direct scalar field; rebuild P/S in AC0', 'HRRZ TLO LDB'),
        ('QI load fixup n>=0; n<=3 by v15 selector', 'MOVE IBP* LDB'),
        ('fallback pos from field or aligned nonscalar or -1', '@output_bitfield_move'),
    ],
    'pdp10_output_load_signed_byte': [
        ('PRE_INC packed COMPONENT_REF known bitpos (only call domain of LDBEqi_sequence)', 'LDB TRNE ORCMI'),
        ('QI REG scalar field P/S reconstruction', 'HRRZ TLO LDB TRNE ORCMI'),
        ('field pos or -1 fallback, signed bitfield helper; abort outside nested MEM on PDP6', '@output_bitfield_move'),
    ],
    'pdp10_output_store_byte': [
        ('PRE_INC QI REG; fixup n in {2,4,5}', 'IBP* DPB'),
        ('PRE_INC QI REG; negative fixup', 'IDPB'),
        ('QI REG scalar component, rebuild pointer selector', 'HRRZ TLO DPB'),
        ('QI REG history offset and tree position, indexed POINT with zero/nonzero displacement', 'DPB'),
        ('QI REG logical offset, store fixup 0..3', 'MOVE IBP* DPB'),
        ('QI REG no logical offset', 'DPB'),
        ('constant decoded P/S or recovered field bit position or aligned word; default pos=-1', '@output_bitfield_move'),
    ],
    'pdp10_output_maybe_bitptr_hi': [
        ('non-HI/non-MEM/unsupported address or non-REG data operand; helper declines', 'DECLINE'),
        ('local HI pointer source MEM/PLUS (SP slot adjusted after save)', 'PUSH PUSH MOVE'),
        ('local HI known logical bit-pointer constant', 'PUSH MOVE PUSH'),
        ('local HI REG pointer source', 'PUSH PUSH MOVE'),
        ('unknown logical selector dispatch; CAIE S,1; branch to native label', 'LSH ANDI CAIE JRST'),
        ('S=1 load: SETZ; 16 LSH/LDB/IOR groups, IBP except last (15); sign extension optional', 'SETZ (LSH LDB IOR IBP?)* (LSH ASH)?'),
        ('S=1 store: 16 MOVE/DPB groups, LSH and IBP for i=15..1', '(MOVE LSH? DPB IBP?)*'),
        ('bit stream cleanup, discard saved pointer then restore scratch', 'SUB POP'),
        ('unknown selector: skip native branch after bitstream; native label cleanup', 'JRST SUB POP'),
        ('native branch store', 'DPB'),
        ('native branch unsigned load', 'LDB'),
        ('native branch signed load, !TARGET_XKL2', 'LDB HRRE'),
        ('extended or TARGET_XKL2 EXTEND LDBE', 'EXCLUDED'),
    ],
    'pdp10_output_movhi': [
        ('extended exact16 scalar', 'EXCLUDED'),
        ('address present, packed logical helper accepts or declines', '@pdp10_output_maybe_bitptr_hi'),
        ('constant local native pointer S=16', '{DPB,LDB}'),
        ('constant native S=18 aligned; store vs signed/unsigned load', '{HRLM,HRRM,HLRE,HLRZ,HRRE,HRRZ}'),
        ('PRE_INC store or unsigned load', '{IDPB,ILDB}'),
        ('PRE_INC signed load !TARGET_XKL2', 'ILDB HRRE'),
        ('POST_INC or XKL2 signed extension; postinc not legitimate on this target', 'EXCLUDED'),
        ('aligned/CONST HImode memory load precision 1..17; optional sign shift', '@output_bitfield_move (LSH ASH)?'),
        ('aligned memory store nonaligned 18-bit field within word', '@output_bitfield_move'),
        ('aligned default: mem_right from scalar/selector', '@output_halfword_move'),
        ('other memory store, array field at bit18 REG', 'MOVE IBP DPB'),
        ('other memory store', 'DPB'),
        ('other memory load, array field at bit18 REG', 'MOVE IBP LDB'),
        ('other unsigned load', 'LDB'),
        ('other signed load !TARGET_XKL2', 'LDB HRRE'),
    ],
    'pdp10_output_extv_sequence': [
        ('invalid length or position', 'ABORT'),
        ('whole word, same AC or copy', 'MOVE?'),
        ('left half len18 pos0', 'HLRE'),
        ('right half len18 pos18, unless precision narrows to 1..17', 'HRRE'),
        ('remaining pos0, different AC or memory needs MOVE', 'MOVE? ASH'),
        ('remaining nonzero pos; includes narrowed right half', 'MOVE? LSH ASH'),
    ],
    'pdp10_output_extzv_sequence': [
        ('invalid length or position', 'ABORT'),
        ('whole word, same AC or copy', 'MOVE?'),
        ('left/right half len18', '{HLRZ,HRRZ}'),
        ('other pos0, optional copy', 'MOVE? LSH'),
        ('SUBREG destination, len<=18 right aligned, later zero extend', 'MOVE'),
        ('right aligned, mask in RH for len<=18 else LH', 'MOVE? {ANDI,TLZ}'),
        ('non-right aligned, mask in RH for len<=18 else LH', 'MOVE? LSH {ANDI,TLZ}'),
    ],
    'pdp10_output_extzv': [
        ('18/18 pointer component MEM', 'HRRZ'),
        ('9/0 scalar component recover exact position', '@output_bitfield_move'),
        ('9/0 constant byte pointer', 'LDB'),
        ('9/0 REG likely byte pointer', 'LDB'),
        ('other extraction', '@output_bitfield_move'),
    ],
    'pdp10_output_extzv_foo': [('fixed len6 pos3', '@output_bitfield_move')],
    'pdp10_output_halfword_extv': [('len18 pos0 or18; reversed operands; halfword selection', '@output_bitfield_move')],
    'pdp10_output_insv': [
        ('invalid length/position', 'ABORT'),
        ('whole word same AC', ''),
        ('whole word store or copy', '{MOVEM,MOVE}'),
        ('9/0 MEM PLUS history-dependent byte offset, indexed POINT', 'DPB'),
        ('REG to REG halfword insert preserve other half', '{HRL,HRR}'),
        ('remaining field store', '@output_bitfield_move'),
    ],
    'pdp10_output_static_packed_si_fragment': [
        ('logical 9-bit fragment contained in one word', '@output_bitfield_move'),
        ('cross-word fragment: first bits, shift, second bits, merge', '@output_bitfield_move LSH @output_bitfield_move IOR'),
    ],
    'pdp10_output_lshiftrt_memory': [
        ('shift27 static packed scalar fragment', '@pdp10_output_static_packed_si_fragment'),
        ('shift27 component field, recover actual pos', '@output_bitfield_move'),
        ('shift27 likely byte pointer REG or constant pointer', 'LDB'),
        ('shift27 known word REG or selected frame/static array word', '@output_bitfield_move'),
        ('shift27 logical offset, adjusted address, indexed/direct POINT', 'LDB'),
        ('remaining byte-aligned PLUS normalize word and bit offset; length1 or sequence', '{@pdp10_output_extzv,@pdp10_output_extzv_sequence}'),
    ],
    'pdp10_output_ashiftrt_memory': [
        ('MEM alignment <=9 and REG byte pointer', 'LDB TRNE ORCMI'),
        ('otherwise word memory', 'MOVE ASH'),
    ],
}

# Exact sink counts, obtained by inspecting each function independently.
# Includes format construction and direct stream output as well as calls.
SINK_COUNTS = (1,13,10,12,15,32,17,0,0,4,1,1,4,6,13,3)
SINKS = r'output_asm_insn|output_bitfield_move|output_halfword_move|pdp10_print_insn|pdp10_output_maybe_bitptr_hi|pdp10_output_static_packed_si_fragment|pdp10_output_extzv_sequence|pdp10_output_extzv|sprintf|fprintf|print_byte_pointer'
# Match each inspected output sink to its branch index in FAMILIES.
# A tuple denotes a sink shared by several branches.
SINK_BRANCHES = {
    'output_halfword_move': [(0,1,2)],
    'output_bitfield_move': [0,0,0,0,0,0,0,1,2,2,5,(3,5),(3,5)],
    'pdp10_output_load_unsigned_byte': [0,0,1,1,1,1,2,2,2,3],
    'pdp10_output_load_signed_byte': [0,0,0,0,1,1,1,1,1,1,2,2],
    'pdp10_output_store_byte': [0,0,1,2,2,2,2,3,3,3,4,4,4,5,6],
    'pdp10_output_maybe_bitptr_hi': [(1,2,3),1,1,2,2,3,3,4,4,4,4,5,5,5,5,5,5,5,6,6,6,6,7,7,8,8,8,9,12,11,11,10],
    'pdp10_output_movhi': [0,0,0,1,5,7,7,7,8,9,10,10,10,12,12,12,14],
    'pdp10_output_extv_sequence': [], 'pdp10_output_extzv_sequence': [],
    'pdp10_output_extzv': [1,2,3,4],
    'pdp10_output_extzv_foo': [0], 'pdp10_output_halfword_extv': [0],
    'pdp10_output_insv': [3,3,3,5],
    'pdp10_output_static_packed_si_fragment': [0,1,1,1,1,1],
    'pdp10_output_lshiftrt_memory': [0,1,2,2,3,3,4,4,4,5,5,5,5],
    'pdp10_output_ashiftrt_memory': [0,0,0],
}

def body(source,name):
    m=re.search(r'^'+re.escape(name)+r' \(',source,re.M)
    require(m is not None,'missing helper '+name)
    end=source.index('\n}',m.start())+2
    return source.count('\n',0,m.start())+1,source[m.start():end]


def mnemonics(expr):
    # Expand computed halfword stems explicitly. Helper references and
    # non-emission dispositions are not machine instructions.
    expr=re.sub(r'H\{LL,LR,RL,RR\}([MEZ])',lambda m:' '.join('H'+x+m[1] for x in ('LL','LR','RL','RR')),expr)
    expr=re.sub(r'@[a-zA-Z_0-9]+','',expr)
    return set(re.findall(r'\b[A-Z][A-Z0-9]*\b',expr))-{'EXCLUDED','ABORT','DECLINE'}


def point_probe(assembler,work):
    """Check every local in-word size/position pair with direct/indexed EA.

    The 36-bit literal data words must encode P=36-pos-size and S=size.
    This tests the POINT printer's domain, not RTL feasibility or the
    execution of each instruction/address pair.
    """
    source=work/'point-domain-v124.s';obj=work/'point-domain-v124.dobj'
    lines=['.text','.globl probe','probe:']; expected=[]; instructions=[]
    for size in range(1,37):
        for pos in range(37-size):
            for index in (0,3):
                # Unique addresses prevent literal-pool deduplication.
                y=0o200+len(expected);ac=1 if index==0 else 2
                op='ldb' if index==0 else 'dpb'
                lines.append(' %s %o,[POINT %d,0%o%s,%d]'%(op,ac,size,y,'(3)' if index else '',pos+size-1))
                expected.append(((36-pos-size)<<30)|(size<<24)|(index<<18)|y)
                instructions.append(((0o135 if index==0 else 0o137)<<27)|(ac<<23))
    source.write_text('\n'.join(lines)+'\n',encoding='ascii')
    proc=subprocess.run([str(assembler),'-c','-o',str(obj),str(source)],capture_output=True,text=True,timeout=60)
    (work/'point-domain-v124.log').write_text(proc.stdout+proc.stderr,encoding='utf-8')
    require(proc.returncode==0,'POINT assembly failed: '+proc.stderr)
    raw=obj.read_bytes();require(len(raw)%8==0,'unaligned POINT DOBJ')
    words=struct.unpack('<%dQ'%(len(raw)//8),raw);n=len(expected)
    require(words[1]>>18==2*n,'POINT text size mismatch')
    require(list(words[5:5+n])==instructions,'POINT literal-reference instruction mismatch')
    require(list(words[5+n:5+2*n])==expected,'POINT data encoding mismatch')
    return dict(cases=n,field_pairs=n//2,source_sha256=sha(source.read_bytes()),object_sha256=sha(raw),
                literal_words_sha256=sha(struct.pack('<%dQ'%n,*expected)))


def root_review(parent):
    rows=[]
    for r in parent['dynamic_roots']:
        if r['status']!='unresolved-dynamic-action':continue
        calls=[c['function'] for c in r['calls'] if c['function'] in FAMILIES]
        if not calls:continue
        # Explicit MD-only branches/argument adaptation. Preserve exact
        # generated body and references to its helper-specific domain.
        name=r['id'].split(':',1)[1]; extra=[]
        if name=='*LDBEqi_sequence':
            extra=[('aligned scalar/static','@pdp10_output_extv_sequence'),('PRE_INC packed field proven','@pdp10_output_load_signed_byte'),('alternative 0','ILDB TRNE ORCMI'),('alternative 1','LDB TRNE ORCMI')]
        elif name=='*sloadhi_2':extra=[('unsigned helper then sign extend half','@pdp10_output_movhi HRRE')]
        elif name in ('*move_dpb','*move_dpb2'):extra=[('copy source before byte store','MOVE @pdp10_output_store_byte')]
        elif name=='a44ba888ce8d7b36':extra=[('length1','@pdp10_output_extzv'),('other length','@pdp10_output_extzv_sequence')]
        else:
            require(len(set(calls))==1,'unreviewed multi-helper MD root '+name)
            extra=[('operand adaptation and helper call','@'+calls[0])]
        rows.append(dict(id=r['id'],code=r['code'],line=r['line'],alternatives=r['alternatives'],generated_body_sha256=sha(r['generated_body'].encode('ascii')),
                         branches=[dict(condition=c,expression=e) for c,e in extra],helpers=sorted(set(calls)),status='reviewed-output-family'))
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--git-root',type=Path,required=True);p.add_argument('--assembler',type=Path,required=True)
    p.add_argument('--work',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();root=a.git_root.resolve();backend=root/'pdp10-gcc/gcc/config/pdp10';c=backend/'pdp10.c';src=c.read_text(encoding='ascii')
    manifests=HERE.parent/'manifests';prior=manifests/'PDP6-GCC-EMISSION-20261204-V123.json';md=manifests/'PDP6-GCC-MD-INVENTORY-20261204-V122.json'
    parent=json.loads(prior.read_text());v122=json.loads(md.read_text())
    require(sha(md.read_bytes())==parent['parent_sha256'],'stale V122 parent')
    for path,digest in v122['source_sha256'].items():require(sha((root/'pdp10-gcc'/path).read_bytes())==digest,'stale V122 source '+path)
    for path,digest in parent['source_sha256'].items():require(sha((root/path).read_bytes())==digest,'stale V123 source '+path)
    require(sha(a.assembler.read_bytes())==parent['assembler_sha256'],'stale staged assembler')
    require(len(FAMILIES)==len(SINK_COUNTS),'helper sink specification mismatch')
    require(set(FAMILIES)==set(SINK_BRANCHES),'helper branch specification mismatch')
    helpers={};names=set()
    for (name,branches),count in zip(FAMILIES.items(),SINK_COUNTS):
        line,b=body(src,name);sinks=[x for x in V['source_calls'](b,SINKS) if x['line']!=1]
        require(len(sinks)==count,'sink count changed for %s: %d != %d'%(name,len(sinks),count))
        indexes=SINK_BRANCHES[name]
        require(len(indexes)==len(sinks),'unmapped helper sink '+name)
        for x,idx in zip(sinks,indexes):
            x['source_line']=line+x['line']-1
            indexes_for_sink=idx if isinstance(idx,tuple) else (idx,)
            require(all(0<=i<len(branches) for i in indexes_for_sink),'unknown helper branch '+name)
            x['branches']=[name+'/branch%d'%i for i in indexes_for_sink]
        helper=dict(line=line,body_sha256=sha(b.encode('ascii')),body=b,sinks=sinks,
                    branches=[dict(id=name+'/branch%d'%i,condition=g,expression=e) for i,(g,e) in enumerate(branches)])
        # Record all direct printer/data/label sites too, including the
        # computed I/E suffix character writes in output_bitfield_move.
        helper['writer_sites']=V['source_calls'](b,r'fputc|fputs|print_reg|pdp10_print_tab|pdp10_print_operand|ASM_OUTPUT_INTERNAL_LABEL|ASM_GENERATE_INTERNAL_LABEL')
        helpers[name]=helper
        for _,e in branches:names.update(mnemonics(e))
    rows=root_review(parent)
    for row in rows:
        for b in row['branches']:names.update(mnemonics(b['expression']))
    require(len({r['id'] for r in rows})==len(rows),'duplicate root mapping')
    require(len(rows)==34 and sum(len(r['alternatives']) for r in rows)==38,'reviewed MD domain changed')
    table=V['OLD']['mnemonic_table'](root/'das/das.c')
    enc={n:dict(name=n,opcode='%03o'%(table[n]&0o777),das_strict_base_flag=bool(table[n]&0o1000)) for n in sorted(names)}
    a.work.mkdir(parents=True,exist_ok=False);probe=V['encoder_probe'](a.assembler.resolve(),a.work,enc)
    points=point_probe(a.assembler.resolve(),a.work)
    # New encoding spellings relative to the already qualified V123 set.
    old=set(parent['encoder_probe']['words']);new=sorted(names-old)
    result=dict(schema='gcc-pdp6-bitfield-emission-v124',parent_sha256=sha(prior.read_bytes()),md_parent_sha256=sha(md.read_bytes()),
        source_sha256={str(x.relative_to(root)):sha(x.read_bytes()) for x in (c,backend/'pdp10.h',backend/'pdp10.md',Path(__file__).resolve())},
        assembler_sha256=sha(a.assembler.read_bytes()),helpers=helpers,roots=rows,encodings=enc,encoder_probe=probe,point_probe=points,new_spellings=new,
        scope='parameterized byte/halfword/bitfield emission; no G5 operand legality proof; no complete lowering or cost review',source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('Reviewed helper families',len(helpers),'branches',sum(len(h['branches']) for h in helpers.values()),'sinks',sum(len(h['sinks']) for h in helpers.values()))
    print('MD roots',len(rows),'paths',sum(len(r['alternatives']) for r in rows),'spellings',len(enc),'new',new)
    print('POINT field pairs',points['field_pairs'],'direct/indexed cases',points['cases'])


if __name__=='__main__':main()
