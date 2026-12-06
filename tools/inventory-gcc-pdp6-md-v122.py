#!/usr/bin/env python3
"""Inventory GCC 3.2 MD definitions, constraints and profile guards.

Guard truth is three-valued: possible is NOT proof of RTL reachability.
Cross-check the source parser with the actual GCC generator's code table.
Keep output/action bodies for G2, not just mnemonic spellings.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
from pathlib import Path
import re
import subprocess


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Token(str):
    def __new__(cls, value, kind, start, end):
        obj = str.__new__(cls, value)
        obj.kind, obj.start, obj.end = kind, start, end
        return obj


class Node(list):
    pass


# C strings/comments also occur within braced MD action bodies. MD Lisp
# comments are only recognized outside those bodies and quoted strings.
QUOTED = re.compile(r'''"(?:\\[\s\S]|[^"\\])*"|'(?:\\[\s\S]|[^'\\])*' ''', re.X)
COMMENT = re.compile(r'/\*[\s\S]*?\*/|//[^\n]*')


def lex(s):
    i = 0
    while i < len(s):
        c = s[i]
        if c.isspace():
            i += 1
            continue
        if c == ';':
            e = s.find('\n', i)
            i = len(s) if e == -1 else e + 1
            continue
        m = COMMENT.match(s, i)
        if m:
            i = m.end()
            continue
        if c in '()[]':
            yield Token(c, c, i, i+1)
            i += 1
            continue
        if c == '"':
            m = QUOTED.match(s, i)
            if not m:
                raise ValueError('unterminated quoted string at %d' % i)
            yield Token(m[0][1:-1], 'quoted', i, m.end())
            i = m.end()
            continue
        if c == '{':
            start, depth = i, 1
            i += 1
            while i < len(s) and depth:
                m = QUOTED.match(s, i) or COMMENT.match(s, i)
                if m:
                    i = m.end()
                    continue
                depth += (s[i] == '{') - (s[i] == '}')
                i += 1
            if depth:
                raise ValueError('unterminated action at %d' % start)
            yield Token(s[start:i], 'action', start, i)
            continue
        m = re.match(r'[^\s()\[\]{}";]+', s[i:])
        if not m:
            raise ValueError('unexpected MD input at %d' % i)
        yield Token(m[0], 'atom', i, i+len(m[0]))
        i += len(m[0])


def parse(s):
    stack, out = [], []
    for t in lex(s):
        if t.kind in ('(', '['):
            n = Node()
            n.start, n.kind = t.start, t.kind
            (stack[-1] if stack else out).append(n)
            stack.append(n)
        elif t.kind in (')', ']'):
            if not stack or stack[-1].kind != {')':'(', ']':'['}[t.kind]:
                raise ValueError('unbalanced MD at %d' % t.start)
            stack.pop().end = t.end
        elif stack:
            stack[-1].append(t)
        else:
            raise ValueError('unexpected top-level MD token')
    if stack:
        raise ValueError('unclosed MD expression')
    return out


def walk(node):
    if isinstance(node, Node):
        yield node
        for item in node:
            yield from walk(item)


def source(s, n):
    return s[n.start:n.end]


def operands(pattern):
    result = []
    for n in walk(pattern):
        if not n or not isinstance(n[0], Token):
            continue
        kind, _, mode = n[0].partition(':')
        if kind not in ('match_operand','match_scratch','match_operator',
                        'match_parallel','match_dup','match_op_dup','match_par_dup'):
            continue
        row = dict(kind=kind, mode=mode, number=int(n[1]))
        if kind == 'match_operand':
            row.update(predicate=str(n[2]), constraints=re.sub(r'\s','',n[3]).split(','))
        elif kind == 'match_scratch':
            row.update(predicate='scratch_operand', constraints=re.sub(r'\s','',n[2]).split(','))
        elif kind in ('match_operator','match_parallel'):
            row['predicate'] = str(n[2])
        result.append(row)
    return result


def profiles():
    # Architecture and tuning are independent. The implicit tune has
    # CPU_166 but a NULL tune name, which matters to the speed adapter.
    for arch, bits, tune, size in itertools.product(('base','166'),(71,72),
            ('default','166','ka10','ki10','ks10','kl10','xkl1','xkl2'),(False,True)):
        p = dict.fromkeys(('TARGET_KA10 TARGET_KI10 TARGET_KL10 TARGET_KS10 '
            'TARGET_XKL1 TARGET_XKL2 TARGET_KA10up TARGET_KI10up TARGET_KL10up '
            'TARGET_XKL1up TARGET_EXTENDED TARGET_GFLOAT TARGET_KA10_FLOAT '
            'TARGET_EXPLICIT_NO_FLOAT TARGET_ITS TARGET_ANY_FLOAT TARGET_STRING '
            'TARGET_CACHE TARGET_SMALLISH TARGET_MEDIUM TARGET_LARGE TARGET_HUGE').split(),False)
        p.update(TARGET_166=True,TARGET_166_NATIVE=arch=='166',TARGET_71BIT=bits==71,TARGET_SMALL=True)
        p.update({'TUNE_'+t.upper():t==('166' if tune=='default' else tune) for t in ('166','ka10','ki10','ks10','kl10','xkl1','xkl2')})
        p.update(PDP10_BARE_LIBGCC_CONVERSIONS=True,optimize_size=size)
        p['pdp10_pdp6_speed_active_v4 ()']=not size and (tune=='166' or (tune=='default' and arch=='166'))
        yield '%s-%s-tune%s-%s'%(arch,bits,tune,'size' if size else 'nonsize'), p


def verify_profiles(cc1, work):
    """Check actual initialized cc1 globals independently of our MD parser."""
    src=work/'profile-v122.c'; src.write_text('int f(int x){return x+1;}\n',encoding='ascii')
    def run(item):
        key,p=item; arch,bits,tuning,style=key.split('-'); tune=tuning[4:]
        opts=['-march='+arch,'-mlong-long-'+bits+'bit','-munextended','-mdfloat',
              '-Os' if style=='size' else '-O2']
        if tune!='default': opts.append('-mtune='+tune)
        cmd=['gdb','-nx','-batch','-ex','set pagination off','-ex','break pdp10_build_machine_types',
             '-ex','run -quiet '+' '.join(opts+[str(src),'-o',str(work/(key+'.s'))]),
             '-ex','printf "PROFILE %d %d %d %d\\n", target_flags, target_tune, target_model, optimize_size',
             '-ex','p pdp10_arch','-ex','p pdp10_tune',str(cc1)]
        out=subprocess.check_output(cmd,stderr=subprocess.STDOUT,text=True,timeout=60)
        (work/(key+'.log')).write_text(out,encoding='utf-8')
        m=re.search(r'^PROFILE (\d+) (\d+) (\d+) (\d+)$',out,re.M)
        if not m: raise ValueError('missing cc1 profile '+key)
        flags,cpu,model,size=map(int,m.groups())
        names=re.findall(r'^\$\d+ = (?:0x[0-9a-f]+ "([^"]+)"|0x0)$',out,re.M)
        wanted_cpu=('166','ka10','ki10','ks10','kl10','xkl1','xkl2').index('166' if tune=='default' else tune)+1
        if not (flags&255==1 and bool(flags&0x8000)==(bits=='71') and not flags&0x3000
                and model==1 and cpu==wanted_cpu and bool(size)==p['optimize_size']
                and names==[arch,'' if tune=='default' else tune]):
            raise ValueError('cc1 profile mismatch '+key+' '+str((flags,cpu,model,size,names)))
        return key,dict(target_flags=flags,target_tune=cpu,target_model=model,optimize_size=size,arch_name=names[0],tune_name=names[1])
    with ThreadPoolExecutor(max_workers=4) as pool:
        return dict(pool.map(run,profiles()))


def split_bool(s, op):
    """Split top-level C boolean operators, ignoring operand expressions."""
    parts, depth, start, i = [], 0, 0, 0
    while i < len(s):
        m = QUOTED.match(s,i) or COMMENT.match(s,i)
        if m:
            i = m.end()
            continue
        if s[i] in '([':
            depth += 1
        elif s[i] in ')]':
            depth -= 1
        elif depth == 0 and s.startswith(op,i):
            parts.append(s[start:i]); i += len(op); start = i; continue
        i += 1
    if parts:
        parts.append(s[start:])
    return parts


def guard(s, p, atoms):
    s = COMMENT.sub(' ',s).strip()
    if not s:
        return True
    # A top-level conditional or comma expression has different C
    # precedence. Never simplify it as a pure boolean conjunction.
    if not split_bool(s,'?') and not split_bool(s,','):
        for op in ('||','&&'):
            parts = split_bool(s,op)
            if parts:
                v = [guard(x,p,atoms) for x in parts]
                decisive = op == '||'
                return decisive if decisive in v else None if None in v else not decisive
        if s[0]=='(' and s[-1]==')' and not split_bool(s[1:-1],')('):
            # Only unwrap when the outer parentheses enclose all text.
            depth=0
            for i,c in enumerate(s):
                depth += (c=='(')-(c==')')
                if depth==0:
                    break
            if i==len(s)-1:
                return guard(s[1:-1],p,atoms)
        if re.fullmatch(r'!\s*(?:[A-Za-z_]\w*|[01])',s):
            v=guard(s[1:],p,atoms)
            return None if v is None else not v
        if s in p:
            return p[s]
        if s in ('0','1'):
            return s=='1'
    atoms.add(s)
    return None


def inventory(md, generated):
    s=md.read_text(encoding='ascii')
    definitions=[]; insns=[]; others=[]; names=Counter(); atoms=set()
    for n in parse(s):
        kind=str(n[0]); line=s.count('\n',0,n.start)+1
        named=kind in ('define_insn','define_insn_and_split','define_expand')
        if kind not in ('define_insn','define_insn_and_split','define_expand','define_peephole','define_peephole2','define_attr','define_constants'):
            raise ValueError('unreviewed top-level kind '+kind)
        name=str(n[1]) if named or kind=='define_attr' else ''
        raw=source(s,n); key=kind+':'+(name or sha(raw.encode())[:16]); names[key]+=1
        row=dict(id=key+(':%d'%names[key] if names[key]>1 else ''),kind=kind,name=name,line=line,
                 sha256=sha(raw.encode()),source=raw)
        definitions.append(row)
        if kind in ('define_attr','define_constants'):
            row['classification']='metadata'; continue
        pat=n[2 if named else 1]; cond=str(n[3 if named else 2]); ops=operands(pat)
        action=n[4 if named else 3]
        row.update(guard=cond,operands=ops,action=source(s,action))
        counts={len(o['constraints']) for o in ops if o.get('constraints') and o['constraints']!=['']}
        if len(counts)>1 and kind!='define_peephole2':
            raise ValueError('inconsistent constraints '+row['id'])
        na=max(counts,default=0)
        if kind=='define_peephole2': na=0
        row['alternatives']=[dict(id=row['id']+'/alt%d'%i,index=i,
             constraints={str(o['number']):o['constraints'][i] if o['constraints']!=[''] else '' for o in ops if 'constraints' in o}) for i in range(na)]
        if kind in ('define_insn','define_insn_and_split','define_peephole'):
            # A zero-constraint instruction still has one output path.
            if not na:
                row['alternatives']=[dict(id=row['id']+'/implicit',index=None,constraints={})]
            if action.kind=='quoted' and action.startswith('@'):
                templates=[x.strip() for x in action[1:].splitlines() if x.strip()]
                if len(templates)!=na: raise ValueError('template count mismatch '+row['id'])
                for alt,template in zip(row['alternatives'],templates): alt['template']=template
            else:
                for alt in row['alternatives']: alt['template_ref']='action'
        def classify(c):
            return {k:('excluded' if v is False else 'guard-true' if v is True else 'context-dependent')
                    for k,p in profiles() for v in (guard(c,p,atoms),)}
        row['profiles']=classify(cond)
        row['classification']='excluded' if all(v=='excluded' for v in row['profiles'].values()) else 'candidate'
        if row['classification']=='excluded':
            row['exclusion_reason']=('literal-disabled guard' if re.match(r'^\s*0(?:\s*&&|\s*$)',cond)
                 else 'guard false in every supported bare local D profile; see profile truth table')
        if kind in ('define_insn','define_insn_and_split'):
            insns.append((row,'insn',na))
        else:
            others.append((row,kind,na))
        if kind=='define_insn_and_split':
            split=str(n[5]); split=cond+split if split.startswith('&&') else split
            row['split']=dict(guard=split,profiles=classify(split),replacement=source(s,n[6]),action=source(s,n[7]))
            others.append((row,'split',0))
        # Attribute predicates select lengths and other output behavior;
        # preserve every symbol_ref and explicitly classify profile tests.
        # Numeric operand expressions are not boolean reachability guards.
        row['attribute_expressions']=[]
        if kind in ('define_insn','define_insn_and_split'):
            attr_index=8 if kind=='define_insn_and_split' else 5
            if len(n)>attr_index:
                for a in walk(n[attr_index]):
                    if a and a[0]=='symbol_ref':
                        expr=str(a[1]); ar=dict(expression=expr,classification='context-expression')
                        if re.search(r'\b(?:TARGET_|TUNE_)\w+',expr):
                            ar.update(classification='profile-predicate',profiles=classify(expr))
                        row['attribute_expressions'].append(ar)
    body=generated.split('const struct insn_data insn_data[] =',1)[1].split('\n};',1)[0]
    entries=re.findall(r'^  \{\n(.*?)^  \},',body,re.M|re.S)
    if len(entries)!=len(insns)+len(others):
        raise ValueError('generated table count mismatch: %d / %d'%(len(entries),len(insns)+len(others)))
    for code,(entry,(row,role,na)) in enumerate(zip(entries,insns+others)):
        m=re.search(r'^    "([^"\n]+)",\n.*?&operand_data\[\d+\],\n    (\d+),\n    (\d+),\n    (\d+),\n    (\d+)\s*$',entry,re.S|re.M)
        if not m or int(m[4])!=na:
            raise ValueError('generated alternative mismatch at %d %s: %s'%(code,row['id'],entry))
        if role in ('insn','define_expand') and row['name'] and m[1]!=row['name']:
            raise ValueError('generated name mismatch at %d %s'%(code,row['id']))
        if role=='insn' and not row['name'] and m[1]!='*pdp10.md:%d'%row['line']:
            raise ValueError('unnamed source location mismatch at %d %s'%(code,row['id']))
        count=max((o['number'] for o in row['operands'] if o['kind'] not in ('match_dup','match_op_dup','match_par_dup')),default=-1)+1
        if int(m[2])!=count:
            raise ValueError('generated operand count mismatch at %d %s'%(code,row['id']))
        row.setdefault('generated',[]).append(dict(code=code,role=role,name=m[1],operands=int(m[2]),duplicates=int(m[3]),alternatives=na,output_format=int(m[5])))
    return definitions, sorted(atoms)


def negative_controls(md, generated):
    # The independent generated table must reject omitted definitions,
    # altered constraint counts and stale unnamed source locations.
    body=generated.split('const struct insn_data insn_data[] =',1)[1]
    first=re.search(r'^  \{\n.*?^  \},\n',body,re.M|re.S)[0]
    bad_count=re.sub(r'(\n    \d+,\n    \d+,\n    )1(,\n    \d+\n  \},)',r'\g<1>99\2',first,count=1)
    if bad_count==first: raise ValueError('negative alternative fixture not constructed')
    cases={'omitted-table-row':generated.replace(first,'',1),
           'altered-alternative-count':generated.replace(first,bad_count,1),
           'stale-unnamed-location':re.sub(r'"\*pdp10\.md:\d+"','"*pdp10.md:99999"',generated,count=1)}
    rejected={}
    for k,bad in cases.items():
        if bad==generated: raise ValueError('negative fixture not constructed: '+k)
        try: inventory(md,bad)
        except ValueError as exc: rejected[k]=str(exc).split(': ',1)[0]
        else: raise ValueError('negative control accepted: '+k)
    return rejected


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--gcc-root',type=Path,required=True)
    ap.add_argument('--build-gcc',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    ap.add_argument('--profile-work',type=Path,required=True,help='new directory for cc1/GDB evidence')
    args=ap.parse_args()
    root=args.gcc_root.resolve(); b=args.build_gcc.resolve(); md=root/'gcc/config/pdp10/pdp10.md'
    # Run the actual generator on the current source, not a stale table.
    # Relative basename makes unnamed generated names independent of paths.
    generated=subprocess.check_output([str(b/'genoutput'),md.name],cwd=md.parent)
    retained=(b/'insn-output.c').read_bytes()
    # The retained v119 generator uses the same relative source name.
    # Compare complete generated output, including C actions and templates.
    def table(data): return data.split(b'const struct insn_data insn_data[] =',1)[1]
    if generated!=retained:
        raise ValueError('retained generated output differs from current source')
    codes=subprocess.check_output([str(b/'gencodes'),md.name],cwd=md.parent)
    if codes!=(b/'insn-codes.h').read_bytes(): raise ValueError('retained generated codes differ')
    rows, atoms=inventory(md,generated.decode('ascii'))
    named_codes={r['name']:g['code'] for r in rows if r['name'] and not r['name'].startswith('*')
                 for g in r.get('generated',[]) if g['role'] in ('insn','define_expand')}
    actual_codes={name:int(code) for name,code in re.findall(rb'CODE_FOR_(\w+) = (\d+),',codes)}
    if {k.encode():v for k,v in named_codes.items()}!=actual_codes:
        raise ValueError('named code map differs from gencodes')
    unresolved=[a for a in atoms if re.search(r'\b(?:TARGET_|TUNE_|PDP10_BARE_LIBGCC_CONVERSIONS|pdp10_pdp6_speed_active_v4)\w*',a)]
    if unresolved: raise ValueError('unclassified profile atoms: '+str(unresolved))
    args.profile_work.mkdir(parents=True,exist_ok=False)
    states=verify_profiles(b/'cc1',args.profile_work.resolve())
    result=dict(schema='gcc-pdp6-md-inventory-v122',source_sha256={str(p.relative_to(root)):sha(p.read_bytes()) for p in (md,md.with_name('pdp10.h'),md.with_name('pdp10.c'),md.with_name('pdp10-cpu-names-v71.h'),md.with_name('none.h'),root/'gcc/gcc.c',root/'gcc/gensupport.c',root/'gcc/genoutput.c',root/'gcc/gencodes.c',root/'gcc/read-rtl.c')},
        generator_sha256=sha((b/'genoutput').read_bytes()),table_sha256=sha(table(generated)),
        generated_output_sha256=sha(generated),generated_codes_sha256=sha(codes),named_code_count=len(actual_codes),
        gencodes_sha256=sha((b/'gencodes').read_bytes()),negative_controls=negative_controls(md,generated.decode('ascii')),
        scope='bare local small canonical D; base and native 166; both integer ABIs; implicit/explicit tuning; size/nonsize; operand/reload/liveness context unknown; no semantic reachability claim',
        profiles=dict(profiles()),actual_cc1_states=states,cc1_sha256=sha((b/'cc1').read_bytes()),definitions=rows,context_atoms=atoms,
        unresolved_profile_atoms=unresolved,
        counts=dict(Counter(r['kind'] for r in rows)),source_complete=False,deployment_ready=False)
    with args.output.open('x',encoding='ascii') as f:
        json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print(result['counts']);print('Generated rows:',sum(len(r.get('generated',[])) for r in rows))
    print('Context atoms:',len(atoms),'unresolved profile atoms:',result['unresolved_profile_atoms'])


if __name__=='__main__':
    main()
