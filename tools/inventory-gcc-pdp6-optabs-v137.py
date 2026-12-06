#!/usr/bin/env python3
"""Reconcile actual initialized generic GCC dispatch tables with the MD.

The full table domain includes unused modes. Library entries are potential
fallback symbols, not a claim that every entry is callable or exported.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import runpy
import subprocess

HERE = Path(__file__).resolve().parent
R = runpy.run_path(str(HERE/'inventory-gcc-pdp6-compare-lowering-v129.py'))
M = runpy.run_path(str(HERE/'inventory-gcc-pdp6-md-v122.py'))
sha, require = R['sha'], R['require']
# GDB reads the actual initialized state, including empty slots. This
# host build is little endian; the probe verifies that before decoding.
PROBE = r'''
import gdb,json
p=gdb.parse_and_eval
assert 'little endian' in gdb.execute('show endian',to_string=True)
nothing=int(p('CODE_FOR_nothing'))
N=int(p('MAX_MACHINE_MODE'));O=int(p('OTI_MAX'));R=int(p('NUM_RTX_CODE'))
mode=[str(p('mode_name')[i].string()) for i in range(N)]
ops={};lib={};tables={};branches={};counts={};implicit={}
for i in range(int(p('LTI_MAX'))):
 v=p('libfunc_table')[i]
 if int(v):implicit[str(gdb.Value(i).cast(gdb.lookup_type('enum libfunc_index'))).removeprefix('LTI_')]=v.dereference()['fld'][0]['rtstr'].string()
for i in range(O):
 name=str(gdb.Value(i).cast(gdb.lookup_type('enum optab_index'))).removeprefix('OTI_');h=p('optab_table')[i].dereference()['handlers']
 for j in range(N):
  x=h[j];k=name+':'+mode[j];code=int(x['insn_code']);lf=x['libfunc']
  if code!=nothing:ops[k]=code
  if int(lf):lib[k]=lf.dereference()['fld'][0]['rtstr'].string()
for name in ('fixtab','fixtrunctab','floattab','extendtab','movstr_optab','clrstr_optab','setcc_gen_code'):
 v=p(name); size=int(v.type.sizeof); raw=bytes(gdb.selected_inferior().read_memory(v.address,size)); width=int(gdb.lookup_type('enum insn_code').sizeof);values=[int.from_bytes(raw[i:i+width],'little') for i in range(0,size,width)];counts[name]=len(values);tables[name]={str(i):c for i,c in enumerate(values) if c!=nothing}
for i in range(R):
 v=p('bcc_gen_fctn')[i]
 if int(v):branches[str(i)]=str(v).split('<')[-1].split('>')[0]
modes={m:[int(p('mode_size')[i]),int(p('mode_bitsize')[i]),mode[int(p('mode_wider_mode')[i])]] for i,m in enumerate(mode)}
print('TABLES '+json.dumps(dict(ops=ops,lib=lib,implicit=implicit,implicit_count=int(p('LTI_MAX')),tables=tables,branches=branches,counts=counts,modes=modes,nothing=nothing,profile=dict(target_flags=int(p('target_flags')),target_tune=int(p('target_tune')),target_model=int(p('target_model')),optimize_size=int(p('optimize_size')),arch_name=p('pdp10_arch').string(),tune_name=p('pdp10_tune').string() if int(p('pdp10_tune')) else ''),mode_order=mode,rtx_order={str(gdb.Value(i).cast(gdb.lookup_type('enum rtx_code'))):i for i in range(R)},optab_count=O,rtx_count=R),sort_keys=True))
'''

# Bounded generic path review. Bodies and call sites are pinned, but
# the list does not assert transitive coverage of every generic pass.
GROUPS = {
 'optabs.c': {
 'init_optabs':'initialize empty slots, generated constructors, generic library symbols',
 'expand_binop':'direct constructor with predicates; failed sequence rollback; widening, word/complex decomposition, libcall, wider libcall',
 'sign_expand_binop':'unsigned/signed optab alternatives, widening and library fallback',
 'expand_twoval_binop':'two-result constructor, operand coercion, widening retry',
 'expand_unop':'direct constructor, widening, word/complex decomposition, library fallback',
 'expand_abs':'abs optab or sign test and negate/branch fallback',
 'expand_complex_abs':'complex magnitude through component arithmetic and sqrt/library',
 'prepare_cmp_insn':'direct compare or wider compare, block compare, integer/float libcalls',
 'prepare_float_lib_cmp':'float relation library result and relation normalization',
 'emit_cmp_and_jump_insns':'combined branch if installed, otherwise comparison plus branch constructor',
 'emit_cmp_insn':'generic compare preparation and emitted comparison',
 'can_fix_p':'lookup truncating or nontruncating float-to-int conversion',
 'can_float_p':'lookup int-to-float conversion',
 'expand_float':'signed/unsigned conversion search and widening, unsigned synthesis or libcall',
 'expand_fix':'conversion search, unsigned synthesis or libcall',
 },
 'expr.c': {'convert_move':'mode conversion through extend table or subword/wide sequences',
 'convert_modes':'constant/subreg conversion or convert_move',
 'emit_move_insn':'protect operands and normalize addresses before move',
 'emit_move_insn_1':'move optab or complex/multiword decomposition'},
 'expmed.c': {'expand_shift':'direct shift, wider shifts, opposite rotations and library retry',
 'expand_divmod':'constant quotient/remainder synthesis or division/modulo optab fallback',
 'emit_store_flag':'comparison normalization, setcc constructor with failure rollback, arithmetic synthesis',
 'emit_store_flag_force':'branch and materialize Boolean if value pattern fails'},
 'reload.c': {'find_reloads':'recognition and alternative constraints, reload operand/address repair'},
 'reload1.c': {'reload':'elimination, spill/reload construction, post-reload fixups and cleanup',
 'reload_as_needed':'walk instructions and emit necessary reloads',
 'emit_reload_insns':'emit input and output reload sequences',
 'gen_reload':'construct reload move or arithmetic sequence',
 'pdp10_fixup_subreg':'normalize subreg of ZERO_EXTRACT, invalidate insn recognition',
 'pdp10_fixup_stack_addresses':'local SP effective-address MOVEI RTL, remove stale equality notes',
 'reload_cse_simplify':'post-reload operand substitution with constraints',
 'reload_cse_regs':'post-reload common subexpression elimination'},
 'recog.c': {'constrain_operands':'validate selected instruction operands and alternatives'},
 'final.c': {'final_scan_insn':'final recognition/constraints and generated output dispatch'},
}


def expected_slots(registrations, profile, modes, rtx):
    slots={}
    for r in registrations:
        if r['guard'] and M['guard'](r['guard'],profile,{}) is not True:
            require(M['guard'](r['guard'],profile,{}) is False,'unresolved optab guard '+r['guard']); continue
        for lhs in r['lhs']:
            lhs=lhs.replace('(int)','').replace(' ','')
            m=re.fullmatch(r'(\w+)_optab->handlers\[(\w+)mode\]\.insn_code',lhs)
            if m: key='ops:'+m[1]+':'+m[2]
            else:
                m=re.fullmatch(r'(\w+)\[(\w+)(?:mode)?\](?:\[(\w+)mode\]\[(\d)\])?',lhs)
                require(m is not None,'unknown slot '+lhs)
                table,first,second,sign=m.groups(); first=first.removesuffix('mode')
                index=rtx[first] if table in ('setcc_gen_code','bcc_gen_fctn') else modes.index(first)
                if second: index=(index*len(modes)+modes.index(second))*2+int(sign)
                key=table+':'+str(index)
            require(key not in slots,'duplicate slot '+key)
            slots[key]=r['value']
    return slots


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('git-root','build-gcc','old-source','md-inventory','test-result','work','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();root=a.git_root.resolve();gcc=root/'pdp10-gcc';build=a.build_gcc.resolve();work=a.work.resolve();work.mkdir(parents=True,exist_ok=False)
    m=HERE.parent/'manifests';paths=[m/n for n in ('PDP6-GCC-MD-INVENTORY-20261204-V135.json','PDP6-GCC-WRITERS-20261204-V135.json')];old,prior=[json.loads(f.read_text()) for f in paths];md=json.loads(a.md_inventory.read_text())
    require(sha(paths[0].read_bytes())==prior['refreshed_md_sha256'],'stale MD parent')
    require(sha((build/'cc1').read_bytes())==md['cc1_sha256'] and md['cc1_sha256']!=prior['cc1_sha256'],'wrong cc1')
    require(md['definitions']==old['definitions'] and md['actual_cc1_states']==old['actual_cc1_states'],'MD or profile drift')
    key='gcc/config/pdp10/pdp10.c';before=a.old_source.read_text(encoding='ascii');after=(gcc/key).read_text(encoding='ascii')
    require(sha(before.encode('ascii'))==old['source_sha256'][key],'old backend identity drift')
    _,old_builtin=R['function_body'](before,'expand_builtin_fsc');_,new_builtin=R['function_body'](after,'expand_builtin_fsc')
    require(before.replace(old_builtin,new_builtin,1)==after and '__builtin_dfsc requires KI10 or later' in new_builtin,'unexpected source delta')
    for k,h in md['source_sha256'].items():require(sha((gcc/k).read_bytes())==h,'source drift '+k)
    for k,h in prior['source_sha256'].items():require(sha((root/k).read_bytes())==h or (k=='pdp10-gcc/'+key and sha(before.encode('ascii'))==h),'writer source drift '+k)
    for f,k in (('insn-emit.c','generated_emit_sha256'),('insn-output.c','generated_output_sha256'),('insn-codes.h','generated_codes_sha256')):require(sha((build/f).read_bytes())==prior[k],'generated code drift '+f)
    opinit=(build/'insn-opinit.c').read_bytes();require(subprocess.check_output([build/'genopinit','pdp10.md'],cwd=gcc/'gcc/config/pdp10')==opinit,'genopinit mismatch')
    byname={r['name']:r for r in md['definitions'] if r.get('generated') and r.get('name')};registrations=[]
    body=R['function_body'](opinit.decode('ascii'),'init_all_optabs')[1].split('{',1)[1].rsplit('}',1)[0]
    for stmt in body.split(';'):
        stmt=stmt.strip()
        if not stmt:continue
        cond=re.match(r'if \(HAVE_(\w+)\)\s*',stmt);guard=''
        if cond:
            stmt=stmt[cond.end():];guard=byname[cond[1]]['guard']
        parts=stmt.split('=');value=parts.pop().strip();name=value.removeprefix('CODE_FOR_').removeprefix('gen_');r=byname[name]
        code=r['generated'][0]['code'];require(value in ('CODE_FOR_'+name,'gen_'+name),'unrecognized RHS')
        registrations.append(dict(lhs=[x.strip() for x in parts],value=value if value.startswith('gen_') else code,root=r['id'],code=code,guard=guard))
    probe=work/'probe-tables-v137.py';probe.write_text(PROBE,encoding='ascii');src=work/'probe-v137.c';src.write_text('int f(int x){return x+1;}\n',encoding='ascii')
    def run(item):
        key,profile=item;arch,bits,tuning,style=key.split('-');tune=tuning[4:];opts=['-march='+arch,'-mlong-long-'+bits+'bit','-munextended','-mdfloat','-Os' if style=='size' else '-O2']
        if tune!='default':opts.append('-mtune='+tune)
        cmd=['gdb','-nx','-batch','-ex','b init_optabs','-ex','run -quiet '+' '.join(opts+[str(src),'-o',str(work/(key+'.s'))]),'-ex','finish','-ex','source '+str(probe),str(build/'cc1')]
        out=subprocess.check_output(cmd,stderr=subprocess.STDOUT,text=True,timeout=60);(work/(key+'.log')).write_text(out,encoding='utf-8');v=json.loads(next(l[7:] for l in out.splitlines() if l.startswith('TABLES ')))
        require(v.pop('profile')==md['actual_cc1_states'][key],'actual profile drift '+key)
        actual={'ops:'+k:c for k,c in v['ops'].items()};actual.update({t+':'+k:c for t,tab in v['tables'].items() for k,c in tab.items()});actual.update({'bcc_gen_fctn:'+k:c for k,c in v['branches'].items()})
        expected=expected_slots(registrations,profile,v['mode_order'],v['rtx_order'])
        require(actual==expected,'initialized optab mismatch '+key+' '+str(set(actual.items())^set(expected.items())))
        for r in registrations:
            if r['value'] in actual.values():require(byname[r['root'].split(':',1)[1]]['classification']=='candidate','excluded registered root')
        return key,v
    with ThreadPoolExecutor(max_workers=4) as pool:states=dict(pool.map(run,md['profiles'].items()))
    require(len(states)==64,'profile count drift');unique={};profiles={}
    for k,v in states.items():
        h=sha(json.dumps(v,sort_keys=True).encode('ascii'));unique[h]=v;profiles[k]=h
    require(len(unique)==2,'unexpected initialized dispatch variation')
    # Check negative controls against the same equality gate used above.
    def actual_slots(v):
        slots={'ops:'+k:c for k,c in v['ops'].items()}
        slots.update({t+':'+k:c for t,tab in v['tables'].items() for k,c in tab.items()})
        slots.update({'bcc_gen_fctn:'+k:c for k,c in v['branches'].items()})
        return slots
    def compare(expected,actual):
        require(expected==actual,'initialized slot domain mismatch')
    nkey='base-71-tunedefault-nonsize'; rkey='base-72-tunedefault-nonsize'
    expected=actual_slots(states[nkey]); omitted=dict(expected); omitted.pop(next(iter(omitted)))
    inserted=dict(expected,**{'ops:cbranch:SI':byname['cbranchsi']['generated'][0]['code']})
    negatives={}
    for label,bad in (('omitted-slot',omitted),('unsupported-direct-branch',inserted),('wrong-abi',actual_slots(states[rkey]))):
        try:compare(expected,bad)
        except ValueError as exc:negatives[label]=str(exc)
        else:raise ValueError('accepted negative control '+label)
    # The complete bounded source delta is one diagnostic in the builtin
    # hook; all previous non-MD writer call sequences remain unchanged.
    writer_counts={}
    for regex in ('output_asm_insn|asm_fprintf','fprintf|fputs|fputc|assemble_integer|output_asm_label','output_addr_const|assemble_name'):
        left=R['E']['source_calls'](before,regex);right=R['E']['source_calls'](after,regex)
        require([(x['function'],x['arguments']) for x in left]==[(x['function'],x['arguments']) for x in right],'writer call drift')
        writer_counts[regex]=len(left)
    test=json.loads(a.test_result.read_text());require(test['tool_sha256']['before']['cc1']==prior['cc1_sha256'] and test['tool_sha256']['after']['cc1']==md['cc1_sha256'],'replay compiler mismatch')
    require(test['test_sha256']==sha((HERE/'test-gcc-pdp6-generic-v137.py').read_bytes()),'test tool drift')
    require(len(test['results'])==72 and all(r['status']=='PASS' and r['checks']==['aap','simh'] and r['assembly']['before']==r['assembly']['after'] for r in test['results']),'missing ordinary replay')
    require(len(test['negative'])==12 and all(r['status']=='PASS' for r in test['negative']),'missing DFSC rejection controls')
    require(len(test['positive'])==2 and all(r['status']=='PASS' for r in test['positive']),'missing later-CPU positive controls')
    for name,h in test['support_sha256'].items():require(sha((HERE.parent/'support'/name).read_bytes())==h,'support drift '+name)
    for r in test['results']:
        fixture=HERE.parent/'tests/semantic/regression'/r['fixture']
        if r['fixture']=='df-compare-v137.c':fixture=a.test_result.parent/r['fixture']
        require(sha(fixture.read_bytes())==r['source_sha256'],'fixture drift '+r['fixture'])
    require(sha((a.test_result.parent/'dfsc-v137.c').read_bytes())==test['dfsc_source_sha256'],'DFSC fixture drift')
    code_rows={g['code']:(r,g['name']) for r in md['definitions'] for g in r.get('generated',[])}
    patterns=Counter();libs=Counter();relations=Counter()
    final_relations=runpy.run_path(str(HERE/'test-gcc-pdp6-compare-lowering-v129.py'))['final_relations']
    for r in test['results']:
        stage=a.test_result.parent/r['name']/'after';dump=list(stage.glob('*.mach'))
        require(len(dump)==1 and sha(dump[0].read_bytes())==r['rtl_sha256'],'final RTL drift '+r['name'])
        require(sha((stage/'test-v137.s').read_bytes())==r['assembly']['after'],'assembly drift '+r['name'])
        rtl=dump[0].read_text();local=Counter()
        for code,name in re.findall(r'\)\s+(\d+)\s+\{([^{}\n]+)\}',rtl):
            row,generated_name=code_rows[int(code)]
            require(name==generated_name and row['classification']=='candidate','excluded or mismatched final pattern '+name)
            local[name]+=1
        require(dict(local)==r['final_named_patterns'],'named final pattern drift')
        patterns.update(local);libs.update(r['libcalls'])
        if 'cbranchsi' in local:
            relations.update(final_relations(rtl))
    require(sum(relations.values())==patterns['cbranchsi'],'comparison count mismatch')
    source_hashes={};functions={}
    for filename,group in GROUPS.items():
        f=gcc/'gcc'/filename;s=f.read_text(encoding='ascii');source_hashes[str(f.relative_to(root))]=sha(f.read_bytes())
        for name,role in group.items():
            line,b=R['function_body'](s,name);functions[name]=dict(file=filename,line=line,role=role,body_sha256=sha(b.encode('ascii')),calls=R['E']['source_calls'](b,r'GEN_FCN|emit_\w+|expand_\w+|gen_\w+|pdp10_\w+|convert_\w+|recog\w*|constrain_operands|find_reloads|delete_insns_since'))
    for f in ('optabs.h','libfuncs.h','machmode.def','machmode.h','genopinit.c','genrecog.c','genemit.c','toplev.c'):
        path=gcc/'gcc'/f;source_hashes[str(path.relative_to(root))]=sha(path.read_bytes())
    result=dict(schema='gcc-pdp6-optabs-v137',parents={f.name:sha(f.read_bytes()) for f in paths},cc1_sha256=md['cc1_sha256'],tool_sha256=sha(Path(__file__).read_bytes()),genopinit_sha256=sha((build/'genopinit').read_bytes()),generated_opinit_sha256=sha(opinit),source_sha256=source_hashes,refreshed_md_sha256=sha(a.md_inventory.read_bytes()),repair=dict(before=old_builtin,after=new_builtin),writer_rebase=writer_counts,negative_controls=negatives,test_result_sha256=sha(a.test_result.read_bytes()),observed_named_patterns=dict(patterns),observed_libcalls=dict(libs),observed_cbranchsi_relations=dict(relations),registrations=registrations,profiles=profiles,initialized_tables=unique,reviewed_generic_functions=functions,scope='complete generated direct registration and initialized table domain in the surveyed profile; bounded generic dispatch source review; library symbols not proven reachable or exported; generic transitive proof and semantic obligations remain',source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('registrations',len(registrations),'profiles',len(states),'unique tables',len(unique),'generic functions',len(functions))
    for v in unique.values():print('slots',len(v['ops']),{k:len(t) for k,t in v['tables'].items()},'branch',len(v['branches']),'library',len(v['lib']),'implicit',len(v['implicit']))


if __name__=='__main__':main()
