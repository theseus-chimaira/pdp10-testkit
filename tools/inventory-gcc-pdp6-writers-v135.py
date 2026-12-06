#!/usr/bin/env python3
"""Reconcile the non-MD writer queue against the actual bare build.

This is source-site classification, not a proof of all generic RTL,
operand domains, assembler transformations, or execution paths.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import runpy
import subprocess

HERE = Path(__file__).resolve().parent
R = runpy.run_path(str(HERE/'inventory-gcc-pdp6-compare-lowering-v129.py'))
E = R['E']; sha, require = R['sha'], R['require']
FILES = ('pdp10.c','pdp10.h','gas.h','none.h')
QUEUES = {'direct_output_calls':'output_asm_insn|asm_fprintf',
          'stream_writer_calls':'fprintf|fputs|fputc|assemble_integer|output_asm_label'}
# Each disposition names the actual role, not the name of the sink.
OPERAND = {'pdp10_asm_output_labelref','pdp10_asm_output_symbol_ref',
           'pdp10_print_insn','pdp10_print_operand','print_reg',
           'print_byte_pointer','print_word_pointer','pdp10_print_word_decimal',
           'pdp10_print_word36_decimal','pdp10_print_raw_word36_constant',
           'pdp10_print_raw_word_constant','pdp10_print_operand_address',
           'pdp10_print_number'}
DATA = {'pdp10_output_byte','pdp10_assemble_integer','pdp10_gas_output_ascii',
        'pdp10_gas_print_labeldiff','pdp10_gas_print_symbolic_local_word'}
DIRECT = {'pdp10_output_movsi_cdi_subreg':'MOVE to word of CDI pair',
          'pdp10_output_movsi_from_cdi_subreg':'MOVEM from word of CDI pair'}
HEADER_DATA = {'ASM_OUTPUT_DOUBLE','ASM_OUTPUT_FLOAT','ASM_OUTPUT_ADDR_VEC_ELT'}
HEADER_DIRECTIVE = {'ASM_OUTPUT_COMMON','ASM_OUTPUT_LABEL','ASM_GLOBALIZE_LABEL',
                    'ASM_OUTPUT_INTERNAL_LABEL','ASM_FILE_START'}


def preprocess(gcc, build):
    src = gcc/'gcc'; f = src/'config/pdp10/pdp10.c'
    data = subprocess.check_output(['cc','-E','-dD','-DIN_GCC','-DCROSS_COMPILE','-I.','-I'+str(src),'-I'+str(src/'config'),'-I'+str(src/'../include'),str(f)],cwd=build)
    active = set(); macros = {}; filename = ''; number = 0
    for line in data.decode('ascii').splitlines():
        m = re.match(r'^# (\d+) "([^"]+)"',line)
        if m:
            number = int(m[1]); filename = m[2]; continue
        if filename == str(f) and line.strip():
            active.add(number)
        m = re.match(r'^#define\s+(\w+)(.*)$',line)
        if m: macros[m[1]] = m[2]
        m = re.match(r'^#undef\s+(\w+)',line)
        if m: macros.pop(m[1],None)
        number += 1
    require('__PDP10_GAS_H__' in macros and '__PDP10_NONE_H__' in macros,'wrong configured target')
    require('pdp10_asm_output_skip' in macros['ASM_OUTPUT_SKIP'] and 'pdp10_asm_output_skip' in macros['ASM_OUTPUT_LOCAL'],'GAS override drift')
    require('native71' in macros['ASM_FILE_START'] and 'raw72' in macros['ASM_FILE_START'],'ABI metadata hook drift')
    return active, macros, sha(data)


def owner_ranges(source, header=False):
    if header:
        return [(source.count('\n',0,m.start())+1,m[1],None) for m in re.finditer(r'^#\s*define\s+(\w+)',source,re.M)]
    mask = re.sub(r'"(?:\\[\s\S]|[^"\\])*"|\'(?:\\[\s\S]|[^\'\\])*\'|/\*[\s\S]*?\*/|//[^\n]*',lambda m: ''.join('\n' if c=='\n' else ' ' for c in m[0]),source)
    matches = list(re.finditer(r'^(\w+)[ \t]+\(',mask,re.M))
    matches += list(re.finditer(r'^  (pdp10_asm_output_align) \(',mask,re.M))
    rows = []
    for m in sorted(matches,key=lambda m:m.start()):
        # K&R declarations can contain semicolons before the opening brace.
        start = mask.find('{',m.end()); require(start>=0,'missing body '+m[1]); depth = 1; end = start+1
        while depth and end<len(mask):
            depth += (mask[end]=='{')-(mask[end]=='}'); end+=1
        require(depth==0,'unbalanced body '+m[1])
        rows.append((source.count('\n',0,m.start())+1,m[1],source.count('\n',0,end)+1))
    return rows


def owner(ranges, line):
    matches = [r for r in ranges if r[0]<=line and (r[2] is None or line<=r[2])]
    require(bool(matches),'writer without owner at '+str(line))
    return matches[-1]


def classify_c(name, call, active, covered):
    if not active: return 'excluded-preprocessor','inactive in configured bare GAS build'
    if name in covered: return 'previous-md-helper','exact helper body matched prior output review'
    if name in DIRECT: return 'md-cdi-word-output',DIRECT[name]
    if name=='pdp10_output_func_prologue': return 'executable-entry','local nested direct entry MOVE 0,014 when context needed'
    if name=='pdp10_output_func_epilogue': return 'formatting','newline only'
    if name in ('pdp10_override_options','pdp10_build_machine_types'): return 'diagnostic','host diagnostic, not assembly stream'
    if name=='pdp10_print_number' and 'TOOBIG' in call['arguments']: return 'invalid-output-marker','reject invalid number; no valid instruction family'
    if name in OPERAND: return 'operand-or-opcode-printer','fragment, not independent instruction; extended-only subbranches remain excluded'
    if name in DATA: return 'data-or-relocation','packed bytes/words, constant data or label difference; G3 relocation semantics'
    if name in ('pdp10_gas_print_symbolic_global_word','pdp10_print_wide_global_reloc','pdp10_gas_file_end'): return 'excluded-extended-domain','global relocation or cast table; producers require extended addressing'
    if name in ('pdp10_asm_named_section','pdp10_asm_output_skip','pdp10_asm_output_align'): return 'directive','section/reservation/alignment, not executable opcode'
    raise ValueError('unclassified active writer '+name+': '+str(call))


def classify_header(name, call, macros):
    require(name in macros,'missing macro '+name)
    if name in ('ASM_OUTPUT_LOCAL','ASM_OUTPUT_SKIP'): return 'excluded-overridden-macro','GAS override delegates to pdp10_asm_output_skip'
    if name=='TARGET_VERSION': return 'diagnostic','version text to stderr'
    if name=='TRAMPOLINE_TEMPLATE':
        if call['function']=='output_asm_insn' and call['arguments'] in ('"movei %0,0", &op','"jrst 0", &op'):
            return 'executable-trampoline','two local template words; AC0 context and entry+1 patched by HRR'
        return 'excluded-non-small-model','other code model or additional constant word'
    if name in ('ASM_OUTPUT_REG_PUSH','ASM_OUTPUT_REG_POP'): return 'profiling-stack','generic profile_function save/restore; profiler hook empty; runtime not qualified'
    if name in HEADER_DATA: return 'data-or-relocation','constant or jump-table word; local .word form, GIW excluded'
    if name in HEADER_DIRECTIVE: return 'directive','metadata/label/common/global declaration'
    if name=='pdp10_print_tab': return 'formatting','tab or space'
    raise ValueError('unclassified header writer '+name)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('git-root','build-gcc','old-source','md-inventory','test-result','output'):
        p.add_argument('--'+arg,type=Path,required=True)
    a=p.parse_args(); root=a.git_root.resolve(); gcc=root/'pdp10-gcc'; backend=gcc/'gcc/config/pdp10'; build=a.build_gcc.resolve(); m=HERE.parent/'manifests'
    names=('PDP6-GCC-EMISSION-20261204-V123.json','PDP6-GCC-BITFIELD-EMISSION-20261204-V124.json','PDP6-GCC-ARITHMETIC-EMISSION-20261204-V125.json','PDP6-GCC-CONTROL-EMISSION-20261204-V128.json','PDP6-GCC-MD-INVENTORY-20261204-V134.json','PDP6-GCC-AOS-SHIFT-REBASE-20261204-V134.json')
    paths=[m/n for n in names]; legacy,bitfield,arith,control,old,prior=[json.loads(f.read_text()) for f in paths]
    md=json.loads(a.md_inventory.read_text()); test=json.loads(a.test_result.read_text())
    require(sha(paths[-2].read_bytes())==prior['refreshed_md_sha256'],'stale MD parent')
    require(md['definitions']==old['definitions'] and md['actual_cc1_states']==old['actual_cc1_states'] and len(md['actual_cc1_states'])==64,'MD/profile drift')
    require({k for k,h in old['source_sha256'].items() if md['source_sha256'][k]!=h}=={'gcc/config/pdp10/pdp10.c'},'unexpected source change')
    for k,h in md['source_sha256'].items(): require(sha((gcc/k).read_bytes())==h,'source drift '+k)
    require(sha((build/'cc1').read_bytes())==md['cc1_sha256']==test['tool_sha256']['after']['cc1'] and test['tool_sha256']['before']['cc1']==prior['cc1_sha256'],'compiler drift')
    for fn,key in (('insn-output.c','generated_output_sha256'),('insn-codes.h','generated_codes_sha256'),('insn-emit.c','generated_emit_sha256')):
        require(sha((build/fn).read_bytes())==prior[key],'generated code drift '+fn)
    require(sha((HERE/'test-gcc-pdp6-writers-v135.py').read_bytes())==test['test_sha256'],'test drift')
    require(len(test['results'])==84 and all(r['status']=='PASS' and r['output']['before']==r['output']['after'] and r['checks']==['aap','simh'] for r in test['results']),'missing test evidence')
    for r in test['results']:require(sha((HERE.parent/'tests/semantic/regression'/(r['fixture']+'.c')).read_bytes())==r['source_sha256'],'fixture drift')
    for k,h in test['support_sha256'].items():require(sha((HERE.parent/k).read_bytes())==h,'support drift')
    c=(backend/'pdp10.c').read_text(encoding='ascii'); before=a.old_source.read_text(encoding='ascii')
    require(sha(before.encode('ascii'))==old['source_sha256']['gcc/config/pdp10/pdp10.c'],'original C identity')
    _,old_body=R['function_body'](before,'pdp10_print_number'); _,new_body=R['function_body'](c,'pdp10_print_number')
    require(before.replace(old_body,new_body,1)==c and 'mask = ~(unsigned HOST_WIDE_INT) 0 << bits;' in new_body,'unexpected C delta')
    covered={}
    for f,ledger in zip(paths[1:4],(bitfield,arith,control)):
        for name,entry in ledger['helpers'].items():
            line,body=R['function_body'](c,name)
            require(body==entry['body'],'reviewed helper drift '+name)
            covered[name]=dict(parent=f.name,body_sha256=sha(body.encode('ascii')),line=line)
    active,macros,preprocessed_hash=preprocess(gcc,build)
    rows=[]; source_hashes={}; ranges={}
    for filename in FILES:
        path=backend/filename; source_hashes[str(path.relative_to(root))]=sha(path.read_bytes()); source=path.read_text(encoding='ascii')
        ranges[filename]=owner_ranges(source,filename!='pdp10.c')
        for queue,regex in QUEUES.items():
            fresh=E['source_calls'](source,regex); previous=legacy[queue][filename]
            require([(x['function'],x['arguments']) for x in fresh]==[(x['function'],x['arguments']) for x in previous],'lexical queue changed '+filename+' '+queue)
            for i,(call,oldcall) in enumerate(zip(fresh,previous)):
                own=owner(ranges[filename],call['line']); name=own[1]
                category,reason=classify_c(name,call,call['line'] in active,covered) if filename=='pdp10.c' else classify_header(name,call,macros)
                rows.append(dict(id=queue+':'+filename+':'+str(i),file=filename,owner=name,owner_line=own[0],previous_line=oldcall['line'],category=category,reason=reason,**call))
    require(len(rows)==401 and len({r['id'] for r in rows})==401,'queue domain mismatch')
    counts=Counter(r['category'] for r in rows)
    expected_ids={queue+':'+filename+':'+str(i) for queue in QUEUES for filename in FILES for i in range(len(legacy[queue][filename]))}
    def check_domain(sites):
        require(len(sites)==len(expected_ids) and {r['id'] for r in sites}==expected_ids,'writer domain mismatch')
    check_domain(rows)
    negative={}
    for label,bad in (('omitted-site',rows[:-1]),('duplicate-site',rows[:-1]+rows[:1])):
        try:check_domain(bad)
        except ValueError as exc:negative[label]=str(exc)
        else:raise ValueError('accepted negative control '+label)
    # Separate wrappers omitted by the original lexical queue. These
    # compose names/addresses, not new independent opcodes.
    extra=[]
    for filename in FILES:
        source=(backend/filename).read_text(encoding='ascii')
        for call in E['source_calls'](source,'output_addr_const|assemble_name'):
            own=owner(ranges[filename],call['line']); category='excluded-preprocessor' if filename=='pdp10.c' and call['line'] not in active else 'symbol-or-address-wrapper'
            extra.append(dict(file=filename,owner=own[1],category=category,**call))
    # Local executable templates are exact source-level families. Their
    # assembler/link semantics remain a separate G3 responsibility.
    cdi=[r['id'] for r in md['definitions'] if 'return pdp10_output_movsi_cdi_subreg (' in r['source'] or 'return pdp10_output_movsi_from_cdi_subreg (' in r['source']]
    require(len(cdi)==8,'CDI output root domain')
    # Record generic entry points as pinned bodies, not an asserted
    # exhaustive call graph. Include the actual dispatch/hook expressions.
    entrypoints={}
    for f,names in ((gcc/'gcc/final.c',('get_insn_template','output_asm_insn','profile_function','final_scan_insn','final_start_function','final_end_function','output_operand')),(gcc/'gcc/varasm.c',('assemble_trampoline_template','assemble_integer')),(gcc/'gcc/function.c',('trampoline_address','expand_function_end'))):
        source=f.read_text(encoding='ascii'); key=str(f.relative_to(root)); source_hashes[key]=sha(f.read_bytes())
        for name in names:
            line,body=R['function_body'](source,name); entrypoints[name]=dict(file=key,line=line,body_sha256=sha(body.encode('ascii')),body=body)
    require('TRAMPOLINE_TEMPLATE (asm_out_file)' in entrypoints['assemble_trampoline_template']['body'],'trampoline dispatch changed')
    require('targetm.asm_out.integer' in entrypoints['assemble_integer']['body'],'integer hook changed')
    require('PRINT_OPERAND_PUNCT_VALID_P' in entrypoints['output_asm_insn']['body'],'operand dispatch changed')
    require('ASM_OUTPUT_REG_PUSH' in entrypoints['profile_function']['body'],'profile dispatch changed')
    require('INITIALIZE_TRAMPOLINE (' in entrypoints['expand_function_end']['body'] and 'emit_block_move (' in entrypoints['expand_function_end']['body'],'trampoline initializer drift')
    require('get_insn_template (' in entrypoints['final_scan_insn']['body'],'final dispatch drift')
    require('targetm.asm_out.function_prologue' in entrypoints['final_start_function']['body'] and 'targetm.asm_out.function_epilogue' in entrypoints['final_end_function']['body'],'frame hook drift')
    observed=Counter()
    for r in test['results']:
        asm=(a.test_result.parent/r['name']/'after/test-v135.s').read_bytes()
        require(sha(asm)==r['output']['after']['assembly'],'stale observed assembly')
        observed['local_trampoline_templates']+=len(re.findall(rb'(?m)^\s*movei 0,0\s*\n\s*jrst 0\s*$',asm))
        observed['nested_direct_entry_moves']+=len(re.findall(rb'(?m)^\s*move 0,014\s*$',asm))
        observed['symbolic_BYTE_directives']+=len(re.findall(rb'(?m)^\s*BYTE\s+',asm))
    require(dict(observed)=={'local_trampoline_templates':36,'nested_direct_entry_moves':84,'symbolic_BYTE_directives':96},'observed writer domain drift')
    result=dict(schema='gcc-pdp6-writers-v135',parents={f.name:sha(f.read_bytes()) for f in paths},refreshed_md_sha256=sha(a.md_inventory.read_bytes()),test_result_sha256=sha(a.test_result.read_bytes()),tool_sha256=sha(Path(__file__).read_bytes()),cc1_sha256=md['cc1_sha256'],generated_emit_sha256=prior['generated_emit_sha256'],generated_output_sha256=prior['generated_output_sha256'],generated_codes_sha256=prior['generated_codes_sha256'],source_sha256=source_hashes,preprocessed_sha256=preprocessed_hash,writer_sites=rows,writer_counts=dict(counts),additional_symbol_address_wrappers=extra,prior_helpers=covered,cdi_roots=cdi,generic_entrypoints=entrypoints,observed_assembly_counts=dict(observed),negative_controls=negative,printer_repair=dict(before=old_body,after=new_body),reviewed_lowering_roots=prior['reviewed_lowering_roots'],reviewed_output_paths=580,profile_states=64,scope='classify the 401 historical lexical sites and separate symbol/address wrappers; no independent new opcode families from labels/data; no exhaustive generic call graph, printer operand-domain proof, or profiling execution qualification',source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('Writer queue:',len(rows),'sites;',dict(sorted(counts.items())),'; wrappers',len(extra),'; exact prior helper bodies',len(covered),'; generic entries',len(entrypoints))


if __name__=='__main__':raise SystemExit(main())
