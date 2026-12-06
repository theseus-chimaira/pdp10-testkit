#!/usr/bin/env python3
"""Trace private DAS output provenance; retain exact shipped object bytes.

Instrumentation is confined to a disposable copy of the host assembler.
It does not change production code or infer code from opcode-shaped data.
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
PARENT=ROOT/'manifests/PDP6-GCC-RUNTIME-BUILD-20261205-V164.json'
T=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-runtime-build-v164.py'))
O,sha,require=T['O'],T['sha'],T['require']
H=0o777777


def instrument(s):
    def replace(a,b):
        nonlocal s
        require(s.count(a)==1,'trace anchor drift: '+a[:70])
        s=s.replace(a,b)
    # Default instruction covers optimizer-generated pending branches.
    a='static int output_emit(struct das_output *out, unsigned int off,'
    replace(a,'''/* Private host-only evidence instrumentation. */
static char audit_kind = 'I';
static void audit_word(char kind, unsigned int off, das_word_t word)
{
    fprintf(stderr, "AUDIT %c %u %llo\\n", kind, off,
            (unsigned long long)word);
}

'''+a)
    a='''    out->word_pos++;
#endif
    if (reloc) {'''
    replace(a,'''    out->word_pos++;
    audit_word(audit_kind, off, word);
#endif
    if (reloc) {''')
    a='''    out->word_pos = off + out->header_words + 1U;
#endif
    return 0;'''
    require(s.count(a)==2,'replacement trace anchors')
    s=s.replace(a,'''    out->word_pos = off + out->header_words + 1U;
    audit_word('R', off, word);
#endif
    return 0;''')
    a='''    while (count != 0U) {
        if (output_emit(out, off, DAS_W(0), 0) != 0)'''
    replace(a,'''    char saved_kind = audit_kind;
    audit_kind = 'P';
    while (count != 0U) {
        if (output_emit(out, off, DAS_W(0), 0) != 0)''')
    a='''        count--;
    }
    return 0;
}


#if defined(DAS_NATIVE) && !defined(DAS_NATIVE_PHASE1_ONLY)'''
    replace(a,'''        count--;
    }
    audit_kind = saved_kind;
    return 0;
}


#if defined(DAS_NATIVE) && !defined(DAS_NATIVE_PHASE1_ONLY)''')
    a='''    if (pass2_stmt(c, *sec, off, &parsed,
            (unsigned int)nwords, out) != 0)
        return 1;'''
    replace(a,'''    audit_kind = 'D';
    if (pass2_stmt(c, *sec, off, &parsed,
            (unsigned int)nwords, out) != 0)
        return 1;
    audit_kind = 'I';''')
    a='''        if (opt_move_literal_immediate(parsed, &opt_ac, &opt_value))
            return output_emit(out, dot,
                das_enc_mem(0201U, opt_ac, 0, 0, opt_value), 0);'''
    replace(a,'''        if (opt_move_literal_immediate(parsed, &opt_ac, &opt_value)) {
            audit_kind = 'I';
            return output_emit(out, dot,
                das_enc_mem(0201U, opt_ac, 0, 0, opt_value), 0);
        }''')
    a='''        w = das_enc_mem(opcode, 0U, ind, xr, y);
        return output_emit(out, dot, w, rel);'''
    replace(a,'''        w = das_enc_mem(opcode, 0U, ind, xr, y);
        audit_kind = 'I';
        return output_emit(out, dot, w, rel);''')
    a='''        if (ir <= 0)
            return -1;
        return output_emit(out, dot, w, rel);'''
    replace(a,'''        if (ir <= 0)
            return -1;
        audit_kind = 'I';
        return output_emit(out, dot, w, rel);''')
    a='''    base = text_total(c) - c->lit_store.image_words;
    image_off = 0U;'''
    replace(a,'''    base = text_total(c) - c->lit_store.image_words;
    audit_kind = 'L';
    image_off = 0U;''')
    return s


def trace(log,words):
    rows={}
    replaces=0
    for line in log.read_text().splitlines():
        if not line.startswith('AUDIT '):
            continue
        _,kind,off,word=line.split()
        off=int(off);word=int(word,8)
        require(0<=off<len(words),'trace offset')
        if kind=='R':
            require(off in rows and rows[off][0]=='I','rewrite of noninstruction')
            replaces+=1
            rows[off]=('I',word)
        else:
            require(off not in rows and kind in 'IDPL','duplicate/unknown emission')
            rows[off]=(kind,word)
    require(set(rows)==set(range(len(words))),'missing output provenance')
    require([rows[i][1] for i in range(len(words))]==list(words),'final trace bytes')
    return [rows[i][0] for i in range(len(words))],replaces


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','prefix','build-work','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=4)
    a=p.parse_args()
    root,prefix,build,w=(x.resolve() for x in
                         (a.git_root,a.prefix,a.build_work,a.work))
    w.mkdir()
    parent=json.loads(PARENT.read_text())
    for k,h in parent['source_sha256'].items():
        require(sha(root/k)==h,'source drift '+k)
    for k,h in parent['tools_sha256'].items():
        require(sha(prefix/'bin'/k)==h,'tool drift '+k)
    source=root/'das/das.c'
    private=w/'das-trace-v165.c'
    private.write_text(instrument(source.read_text()),encoding='ascii')
    binary=w/'das-trace-v165'
    subprocess.run(['cc','-O2','-DDAS_HOST','-o',binary,private],check=True)
    env=dict(os.environ,PDP10_PREFIX=str(prefix))
    env['TMPDIR']=os.environ.get('TMPDIR') or str(Path.home()/'tmp')
    jobs=[]
    for archive,a0 in sorted(parent['archives'].items()):
        for m in a0['members']:
            jobs.append((archive,m))
    def run(job):
        archive,m=job
        raw=archive.startswith('raw72/')
        if 'recipe' in m:
            key=Path(m['member'])
            d=build/'libgcc-members'/key.parent/key.stem
            assembly=d/'member.s';reference=d/'member.dobj'
        else:
            name=m['member']
            d=build/'optional-members'/('raw72' if raw else 'native')/name
            reference=d/'member.dobj'
            assembly=build/('native' if not raw or name in T['CORE'] else 'raw')/(name+'.s')
        require(sha(reference)==m['object_sha256'] and
                sha(assembly)==m['assembly_sha256'],'build artifact drift')
        dest=w/'members'/archive/('%06o'%m['offset'])
        dest.mkdir(parents=True)
        output=dest/'member.dobj';log=dest/'trace.log'
        # Strict base mode independently rejects unsupported source mnemonics.
        # The console adapter may use an explicit OS UUO; no new CPU mode.
        with log.open('wb') as f:
            subprocess.run([binary,'-B',*m['assembler_flags'],'-O',output,assembly],
                env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=60)
        require(sha(output)==m['object_sha256'],'strict trace byte mismatch '+str(job))
        obj=O['object_data'](O['words'](output))
        kinds,replacements=trace(log,obj['text']+obj['data'])
        text=kinds[:len(obj['text'])]
        data=kinds[len(obj['text']):]
        require('I' not in data and 'L' not in data,'instruction/literal in DATA')
        instructions=[];noncode=[];branches=[];calls=[];relocations=[]
        rels={}
        for sec,typ,target,off,sym,add in obj['relocs']:
            rels.setdefault((sec,off),[]).append((typ,target,sym,add))
        for i,(word,kind) in enumerate(zip(obj['text'],text)):
            if kind!='I':
                noncode.append([i,kind,'%012o'%word])
                continue
            op,ac,ind,x,y=word>>27,(word>>23)&15,(word>>22)&1,(word>>18)&15,word&H
            rr=rels.get((1,i),[])
            instructions.append([i,'%03o'%op,ac,ind,x,y,rr])
            if op in (0o254,0o255,0o260,0o264,0o265,0o266,0o267) or (
                0o320<=op<=0o327 or 0o340<=op<=0o347 or 0o360<=op<=0o367):
                for typ,target,sym,add in rr:
                    if typ==1 and target==1 and not ind and not x:
                        require(0<=add<len(text),'branch beyond TEXT')
                        branches.append([i,add,text[add]])
                if op==0o260:
                    calls.append([i,rr,ind,x,y])
        for (sec,off),rr in sorted(rels.items()):
            relocations.append([sec,off,kinds[off if sec==1 else len(text)+off],rr])
        return dict(archive=archive,offset=m['offset'],member=m['member'],
            object_sha256=m['object_sha256'],assembly_sha256=m['assembly_sha256'],
            trace_sha256=sha(log),text_classes=dict(Counter(text)),
            data_classes=dict(Counter(data)),replacements=replacements,
            instructions=instructions,noncode=noncode,local_control_targets=branches,
            calls=calls,relocation_sites=relocations)
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        rows=list(pool.map(run,jobs))
    counts=Counter()
    for r in rows:counts.update(r['text_classes'])
    require(sum(counts.values())==19726 and len(rows)==263,'domain drift')
    forms=Counter()
    for r in rows:
        for i,op,ac,ind,x,y,rels in r['instructions']:
            forms['%s:%d:%s:%s:%s'%(op,ind,'indexed' if x else 'direct',
                  'ac-range' if y<16 else 'core-range',
                  'relocated' if rels else 'absolute')]+=1
    unusual=[(r['archive'],r['member'],b) for r in rows
             for b in r['local_control_targets'] if b[2]!='I']
    report=dict(schema='gcc-pdp6-runtime-word-provenance-g4b1-v165',
        parent_sha256=sha(PARENT),source_sha256=parent['source_sha256'],
        tool_sha256=sha(Path(__file__)),private_source_sha256=sha(private),
        private_binary_sha256=sha(binary),tools_sha256=parent['tools_sha256'],
        rows=rows,text_classes=dict(counts),instruction_forms=dict(sorted(forms.items())),
        noninstruction_control_targets=unusual,
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('263 strict-base byte-identical objects;',dict(counts))
    print(len(forms),'encoded address classes;',len({x.split(':')[0] for x in forms}),'instruction opcodes')
    print('Local control targets into noninstruction words:',unusual)
    print('Optimizer replacements:',sum(r['replacements'] for r in rows))


if __name__=='__main__':main()
