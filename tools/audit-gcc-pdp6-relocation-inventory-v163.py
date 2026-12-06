#!/usr/bin/env python3
"""Source-bound relocation inventory for the integrated PDP-6 toolchain.

This is a finite coverage join, not a proof of arbitrary assembly
grammar, native self-hosting or every runtime instruction body.
"""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
PARENT = M / 'PDP6-GCC-DARC-INDEX-REBASE-20261205-V163.json'
OLD_INVENTORY = M / 'PDP6-GCC-RELOCATION-INVENTORY-20261205-V161.json'
DAS_PARENT = M / 'PDP6-GCC-DAS-FORWARD-ASSIGNMENT-REBASE-20261205-V153.json'
L = runpy.run_path(str(ROOT / 'tools/test-dlink-lh18-dxr-v149.py'))
sha, require = L['sha'], L['require']
O = L['O']

DAS = 'das/das.c'
HOST = 'DAIMOS/tools/host/'
NATIVE = 'DAIMOS/userland/toolchain/'

# Explicit semantic families, not a count of lexical occurrences.
# Each row binds concrete producer/consumer anchors and existing evidence.
# An evidence name is resolved to the exact replay digest below.
FAMILIES = (
    ('encoding', 'mnemonic resolution, operand grammar and quote-aware literal boundaries',
     ((DAS, ('mnemonic_key', 'opcode_name_known', 'parse_instruction_word',
             'split2', 'parse_index_suffix', 'parse_point_word',
             'literal_canonicalize', 'scan_literals')),),
     ('test-das-mnemonic-resolution-v146b.py', 'test-das-operands-v145b.py',
      'test-das-quoted-literal-v147e.py', 'test-das-mixed-literal-v148c.py')),
    ('identity', 'local section/dot, external symbol, EQU/SET and forward identity',
     ((DAS, ('expr_resolve_name', 'expr_same_reloc_base', 'assignment_section',
             'define_assignment', 'resolve_forward_assignments')),),
     ('test-das-dot-section-v150.py', 'test-das-reloc-addend-v151.py',
      'test-das-forward-assignment-v153.py')),
    ('fields', 'instruction EA, packed byte pointer, explicit halfwords, literal pool',
     ((DAS, ('parse_ea', 'direct_rh18_valid', 'parse_data_word_radix',
             'packed_rh_addend', 'fill_literals', 'output_object_relocate_word')),),
     ('test-das-operands-v145b.py', 'test-das-mixed-literal-v148c.py',
      'test-das-direct-rh18-v152.py', 'test-das-reloc-addend-v151.py')),
    ('object-records', 'DOBJ1 halfword records, DOBJ3 full-word records, symbols and ordering',
     ((DAS, ('obj_global_add', 'obj_reloc_add', 'output_begin_object',
             'output_finish_object', 'word36_reloc_order', 'parse_word36')),
      (HOST+'dobj.c', ('relocations_valid', 'dobj_read', 'dobj_write')),
      (NATIVE+'dobj.c', ('nd_obj_parse', 'nd_obj_reloc', 'nd_word36_valid'))),
     ('test-das-reloc-addend-v151.py', 'test-dlink-lh18-dxr-v149.py',
      'test-dlink-word36-absolute-v154.py',
      'test-dlink-word36-absolute-native-v154.py')),
    ('direct-dxr', 'RH-only bitmap, no relative LH18 or full-word carry map',
     ((DAS, ('direct_rh18_valid', 'output_emit', 'output_replace_word_reloc',
             'output_finish', 'das_bitmap_set', 'das_bitmap_clear')),
      ('das/dxrconvert.c', ('make_abs_image',))),
     ('test-das-direct-rh18-v152.py', 'test-das-dot-section-v150.py',
      'test-das-signed-immediate-opaque-skip-v143.py')),
    ('optimizer', 'host relocation equality, deletion, replacement and re-encoding',
     ((DAS, ('obj_reloc_same_output', 'obj_reloc_remove_output',
             'output_reloc_present', 'output_reloc_same', 'output_reopcode',
             'output_replace_word_reloc', 'output_emit')),),
     ('test-das-signed-immediate-opaque-skip-v143.py',
      'test-das-mixed-literal-v148c.py', 'test-das-forward-assignment-v153.py')),
    ('archive', 'DARC index, member records, required-symbol extraction',
     ((HOST+'dobj.c', ('dobj_archive_write', 'dobj_archive_open',
                      'dobj_archive_find', 'dobj_archive_read_member')),
      (HOST+'dlink.c', ('try_extract', 'symbol_has_relocation', 'resolve_archives', 'check_undefined')),
      (NATIVE+'dobj.c', ('nd_arc_header', 'nd_arc_scan', 'nd_arc_validate',
                         'nd_arc_find', 'nd_obj_parse')),
      (NATIVE+'dlink.c', ('try_extract', 'add_object', 'load_references', 'resolve_archives')),
      (NATIVE+'darc.c', ('last_indexed', 'count_def', 'write_def', 'main'))),
     ('test-dlink-lh18-dxr-v149.py', 'test-dlink-word36-absolute-v154.py',
      'test-dlink-uuo-paired-v159.py', 'test-dlink-word36-absolute-native-v154.py',
      'test-darc-framing-v162.py','test-darc-index-v163.py','test-darc-writer-native-v163.py')),
    ('halfword-link', 'local and symbol RH/LH, fixed and relative representability',
     ((HOST+'dlink.c', ('symbol_address', 'apply_relocs', 'set_reloc_bit')),
      (NATIVE+'dlink.c', ('def_address', 'apply_reloc', 'set_relbit'))),
     ('test-dlink-lh18-dxr-v149.py', 'test-das-reloc-addend-v151.py',
      'test-das-forward-assignment-v153.py')),
    ('word36-link', 'absolute 36-bit values, fixed relative anchors, reject relative load carry',
     ((HOST+'dlink.c', ('definition_symbol', 'apply_relocs', 'write_map')),
      (NATIVE+'dlink.c', ('apply_reloc', 'write_map'))),
     ('test-dlink-word36-absolute-v154.py',
      'test-dlink-word36-absolute-native-v154.py')),
    ('fold', 'DOBJ1 equivalent TEXT spans, local and named target remapping',
     ((HOST+'p10fold.c', ('reloc_half',)),
      (HOST+'dlink.c', ('fold_half_reloc', 'fold_half_equal', 'fold_range_equal',
                       'load_fold_plan', 'prepare_text_maps', 'mapped_text_offset',
                       'text_address', 'apply_relocs'))),
     ('test-dlink-fold-symbol-addend-v155.py', 'test-dlink-lh18-dxr-v149.py')),
    ('absolute-map', '18-bit unsigned octal address map and complete token validation',
     ((HOST+'dlink.c', ('read_abs_map_pair', 'add_abs_map', 'symbol_address')),),
     ('test-dlink-absolute-map-v156.py',)),
    ('uuo', 'exact exclusive direct-call veneer, real definition for other references',
     ((HOST+'dlink.c', ('direct_pushj17_reloc', 'symbol_fully_daimos_uuo_relaxable',
                       'resolve_archives', 'apply_relocs')),
      (NATIVE+'dlink.c', ('direct_veneer_call', 'other_text_reloc',
                         'load_references', 'apply_reloc'))),
     ('test-dlink-uuo-paired-v159.py','test-darc-index-v163.py')),
    ('mres', 'two independent halfword fixups, combined DXR/MRES output restriction',
     ((HOST+'dlink.c', ('set_mres_reloc', 'apply_relocs', 'write_mres_object')),
      ('DAIMOS/system/kernel/mm/mres_reloc.h', ('MRES_RELOC_RH18', 'MRES_RELOC_LH18',
                                               'MRES_RELOC_BOTH'))),
     ('test-dlink-lh18-dxr-v149.py', 'test-dlink-word36-absolute-v154.py',
      'test-dlink-fold-symbol-addend-v155.py', 'test-dlink-absolute-map-v156.py')),
    ('policy', 'PURE definite writes, RT/mutable markers, extent and XIP eligibility',
     ((HOST+'dlink.c', ('definite_text_write', 'layout', 'write_dxr', 'xip_instructions_safe')),
      (NATIVE+'dlink.c', ('definite_text_write', 'layout', 'entry_offset', 'write_dxr')),
      ('DAIMOS/system/kernel/proc/exec.h', ('EXEC_DXR_MAX_IMAGE_WORDS', 'EXEC_DXR_MAX_BSS_WORDS'))),
     ('test-dlink-pure-relocation-v157.py', 'test-dlink-dxr-limits-v160.py')),
    ('extended-excluded', 'ADDR30 kinds 5/6: distinct DOBJ2/P10X, outside PDP-6 local domain',
     ((DAS, ('global_address', 'DAS_OBJ_RELOC_LOCAL_ADDR30', 'DAS_OBJ_RELOC_SYMBOL_ADDR30')),
      (HOST+'dobj.c', ('addr30_relocations_valid',)),
      (HOST+'dlink.c', ('layout_extended', 'relocate_extended')),
      (NATIVE+'dobj.c', ('nd_obj_parse',))),
     ()),
)

KINDS = {1:'LOCAL_RH18', 2:'SYMBOL_RH18', 3:'LOCAL_LH18',
         4:'SYMBOL_LH18', 5:'LOCAL_ADDR30', 6:'SYMBOL_ADDR30',
         7:'WORD36'}


def digest_words(words):
    return hashlib.sha256(struct.pack('<%dQ'%len(words), *words)).hexdigest()


def summarize(words):
    obj = O['object_data'](words)
    forms = Counter('%d:%d:%d'%(sec, kind, target)
                    for sec,kind,target,off,sym,add in obj['relocs'])
    kinds = Counter(str(r[1]) for r in obj['relocs'])
    sites = Counter((r[0],r[3]) for r in obj['relocs'])
    return dict(sha256=digest_words(words),abi=obj['integer_abi'],
                text=len(obj['text']),data=len(obj['data']),bss=obj['bss'],
                entry=obj['entry'],relocations=len(obj['relocs']),
                kinds=dict(sorted(kinds.items())),forms=dict(sorted(forms.items())),
                paired_sites=sum(n>1 for n in sites.values()),
                exports=[dict(name=s,section=sec,value=v) for s,k,sec,v in obj['symbols'] if k==1],
                imports=[s for s,k,sec,v in obj['symbols'] if k==2])


def aggregate(rows):
    kinds,forms,abis=Counter(),Counter(),Counter()
    for r in rows:
        kinds.update(r['kinds']);forms.update(r['forms']);abis[str(r['abi'])]+=1
    return dict(instances=len(rows),unique_objects=len({r['sha256'] for r in rows}),
                abi=dict(sorted(abis.items())),relocations=sum(r['relocations'] for r in rows),
                kinds=dict(sorted(kinds.items())),forms=dict(sorted(forms.items())),
                paired_sites=sum(r['paired_sites'] for r in rows))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','work','previous-work','rebuild-work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    root,w,prev,rebuild=(x.resolve() for x in
                         (a.git_root,a.work,a.previous_work,a.rebuild_work))
    prefix=w/'prefix-v163';tools=prefix/'bin'
    parent=json.loads(PARENT.read_text())
    das_parent=json.loads(DAS_PARENT.read_text())
    require(not parent['source_complete'] and not parent['deployment_ready'],'parent scope')
    sources=dict(parent['source_sha256'])
    for k,h in sources.items():
        require(sha(root/k)==h,'current source drift '+k)
    require(das_parent['source_sha256'][DAS]==sources[DAS],'DAS source ancestry drift')
    env=dict(os.environ,PDP10_PREFIX=str(prefix))
    gcc=tools/'pdp10-dec-none-gcc'
    selected={k:sha(Path(subprocess.check_output([gcc,'-print-prog-name='+k],
             env=env,text=True).strip())) for k in ('cc1','as','dlink')}
    require(selected==parent['driver_selection'],'driver selection drift')
    require(sha(tools/'das2')==parent['das2_sha256'],'phase2 drift')
    # Bind the actual companion binaries, not just source filenames.
    companions={}
    old_work=w.parent/'gcc-task-g3-darc-v162.57Zi9DBY'
    old_inventory=json.loads(OLD_INVENTORY.read_text())
    require(parent['inventory_sha256']==sha(OLD_INVENTORY),'prior inventory identity')
    for n in ('darc','p10fold','pdp10-objdump'):
        require(sha(old_work/(n+'-rebuild-v162a'))==sha(tools/n)==parent['companion_tools'][n],
                'companion rebuild drift '+n)
        sources[HOST+n+'.c']=sha(root/(HOST+n+'.c'))
        companions[n]=sha(tools/n)
    for n in ('dxrcheck','dxrconvert'):
        require(sha(rebuild/(n+'-v161'))==sha(tools/n),'companion rebuild drift '+n)
        companions[n]=sha(tools/n)
    for path in (HOST+'Makefile','daimos-tools/Makefile','pdp10-gcc/build.sh'):
        sources[path]=sha(root/path)
    require('host-tools-owner-v1.txt' in (root/(HOST+'Makefile')).read_text() and
            'SHARED_INSTALL ?= auto' in (root/'daimos-tools/Makefile').read_text(),
            'host ownership contract drift')

    # Match the public kind numbers across both assembler phases and
    # consumers. Native kinds 5/6 are deliberately absent.
    for path,prefix_name,allowed in (
            (DAS,'DAS_OBJ_RELOC_',set(KINDS)),
            (HOST+'dobj.h','DOBJ_RELOC_',set(KINDS)),
            (NATIVE+'dobj.h','ND_RELOC_',{1,2,3,4,7})):
        found={int(n):name for name,n in re.findall(
            r'^#define\s+'+prefix_name+r'([A-Z0-9_]+)\s+(\d+)U?\b',
            (root/path).read_text(),re.M)}
        require(found=={k:KINDS[k] for k in allowed},'kind declaration drift '+path)

    # Re-open every current DAS and link report by its exact recorded
    # digest. Older reports are not silently promoted to new binaries.
    evidence={}
    for ledger,directory in ((das_parent,prev),(parent,w)):
        available={sha(path):path for path in sorted(directory.glob('*/results-*.json'))}
        for script,h in ledger['replays'].items():
            require(h in available,'missing replay '+script)
            report=json.loads(available[h].read_text())
            require(sha(ROOT/'tools'/script)==report['tool_sha256'],
                    'replay script drift '+script)
            evidence[script]=dict(sha256=h,relative_path=str(available[h].relative_to(directory)),
                                  ancestry=ledger['schema'])
    suites={}
    for name,h in parent['suite_sha256'].items():
        path=w/(name+'-v163.log')
        require(sha(path)==h,'suite evidence drift '+name)
        suites[name]=h
    families=[]
    for key,description,sites,replays in FAMILIES:
        anchors=[]
        for path,names in sites:
            src=(root/path).read_text()
            sources[path]=sha(root/path)
            for name in names:
                lines=[i for i,line in enumerate(src.splitlines(),1)
                       if re.search(r'\b'+re.escape(name)+r'\b',line)]
                require(lines,'missing source anchor '+path+':'+name)
                anchors.append(dict(source=path,anchor=name,lines=lines))
        relevant_suites={
            'object-records':('dobj1-reloc-kinds-v61q','dobj3-word36-v65f','das-word36-v65g'),
            'archive':('archives-base','archives-pdp6','link'),
            'fold':('fold-contract','local'),
            'policy':('xip',),
            'extended-excluded':('dobj2-global-address-v56h',),
        }
        families.append(dict(id=key,description=description,anchors=anchors,
            evidence={n:evidence[n]['sha256'] for n in replays},
            suite_evidence={n:suites[n] for n in relevant_suites.get(key,())},
            status='explicit-exclusion' if not replays else 'bounded-evidence-mapped'))

    # Parse actual qualified objects. Retain every instance rather than
    # assuming the same name or ABI implies identical bytes.
    fixtures=[]
    for name,h in sorted(parent['previous_link_objects'].items()):
        path=prev/'objects-v153/link-fixtures'/(name+'.dobj')
        require(sha(path)==h,'link fixture drift '+name)
        row=summarize(O['words'](path));row['fixture']=name
        require(row['sha256']==h,'fixture serialization drift')
        fixtures.append(row)
    require(len(fixtures)==201,'fixture count')
    gcc_rows=[]
    for x in parent['gcc_objects']:
        name='%s-%s-%d-%s'%(Path(x['fixture']).stem,x['arch'],x['bits'],x['opt'])
        path=w/'rebase-inputs-v163'/name/'candidate.dobj'
        require(sha(path)==x['object_sha256'],'GCC object drift '+name)
        row=summarize(O['words'](path));row['configuration']=x
        require(row['sha256']==x['object_sha256'],'GCC object serialization drift')
        gcc_rows.append(row)
    require(len(gcc_rows)==72,'GCC configuration count')

    # Initial G4 inventory: complete DARC member/index structure and
    # relocation use, including members never selected by a corpus.
    archives={}
    archive_rows=[]
    lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    for k,h in sorted(parent['archives'].items()):
        path=lib/k
        require(sha(path)==h,'archive drift '+k)
        parsed=O['archive'](path)
        words=O['words'](path)
        members=[]
        for off in sorted(parsed['members']):
            count=words[off]
            row=summarize(words[off+1:off+1+count])
            row.update(offset=off,object_words=count)
            members.append(row);archive_rows.append(row)
        archives[k]=dict(sha256=h,index=parsed['index'],members=members,
                         summary=aggregate(members))
    require(len(archives)==20 and len(archive_rows)==263,'archive domain drift')

    # Repeat the original v161 malformed archive probes on the repaired reader.
    probe=a.output.with_suffix('.archive-probe-v163')
    probe.mkdir(exist_ok=False)
    helper=ROOT/'tools/test-dlink-uuo-references-v158.py'
    T=runpy.run_path(str(helper))
    fixture,lib_words=T['fixtures']('direct','archive')
    rootfile=probe/'root.dobj'
    T['write'](rootfile,fixture)
    off=lib_words[2]>>18
    cases=(('valid',lib_words),
           ('zero-member-count',lib_words[:1]+[lib_words[1]&0o777777]+lib_words[2:]),
           ('zero-member-length',lib_words[:off]+[0]+lib_words[off+1:]))
    probes=[]
    for name,words in cases:
        archive=probe/(name+'.darc')
        output=probe/(name+'.dxr')
        T['write'](archive,words)
        structurally_valid=True
        try:
            O['archive'](archive)
        except ValueError:
            structurally_valid=False
        require(structurally_valid==(name=='valid'),'archive probe oracle')
        accepted=L['run']([tools/'dlink','-b','1000','-o',output,rootfile,archive],
                          probe/(name+'.log'))
        require(accepted==structurally_valid and output.exists()==accepted,
                'archive framing regression '+name)
        probes.append(dict(case=name,structurally_valid=structurally_valid,
            accepted=accepted,archive_sha256=sha(archive),image_sha256=sha(output) if accepted else None))
    old_probes=old_inventory['known_archive_failures']
    require(sha(rootfile)==old_probes['fixture_sha256'] and
            [r['archive_sha256'] for r in probes]==
            [r['archive_sha256'] for r in old_probes['cases']] and
            probes[0]['image_sha256']==old_probes['cases'][0]['image_sha256'],
            'historical archive fixture drift')
    repaired=dict(source=HOST+'dobj.c',fixture_sha256=sha(rootfile),
        helper_sha256=sha(helper),cases=probes)

    # These boundaries remain explicit; they cannot be inferred from
    # the number of records parsed or a matching host binary.
    outstanding=[
        'Native DAS phase execution and booted DAIMOS acceptance are not implied by host evidence.',
        'Unselected archive index/member semantics remain lazy; selected index definitions and framing are checked.',
        'Full runtime member build-input/instruction/semantic coverage (G4), not just structure.',
        'Final private build and installation ownership guard (G7).'
    ]
    report=dict(schema='gcc-pdp6-relocation-inventory-g3-final-v163',
        parent_sha256=sha(PARENT),das_parent_sha256=sha(DAS_PARENT),
        tool_sha256=sha(Path(__file__)),source_sha256=sources,
        driver_selection=selected,companions=companions,
        kind_numbers=KINDS,families=families,evidence=evidence,suite_sha256=suites,
        optimizer_functions=parent['optimizer_functions'],rewrite_families=parent['rewrite_families'],
        output_contracts={
            'DOBJ1':'kinds 1-4; host ABI tags 71/72 or untagged; resident untagged',
            'DOBJ3':'kinds 1-4 and 7; sorted sites and nonoverlap; resident untagged',
            'DOBJ2':'kinds 5/6 and compatible local forms; extended host P10X excluded',
            'direct-DXR':'one RH bit per stored word; relative LH/full-word rejected',
            'linked-DXR':'zero-base RH bitmap; fixed-base fields; absolute WORD36',
            'MRES':'two independent halfword bits; paired DXR must also represent relocation',
            'XIP':'fixed 020, restricted final instructions, no DATA/BSS or load map',
            'fold':'DOBJ1 only; DOBJ2/DOBJ3 unsupported',
            'bootstrap':'standalone daimos-tools DOBJ1 is not integrated candidate',
            'p10super':'separate optional rewriter, not selected by GCC driver'
        },
        fixture_objects=fixtures,gcc_objects=gcc_rows,archive_inventory=archives,
        summaries={'fixtures':aggregate(fixtures),'gcc':aggregate(gcc_rows),
                   'archives':aggregate(archive_rows)},
        repaired_archive_failures=repaired,outstanding=outstanding,
        prior_inventory_sha256=sha(OLD_INVENTORY),g3_bounded_complete=True,
        source_complete=False,deployment_ready=False)
    for k in ('fixture_objects','gcc_objects','archive_inventory','summaries','kind_numbers',
              'optimizer_functions','rewrite_families'):
        require(json.loads(json.dumps(report[k]))==old_inventory[k],'structural domain drift '+k)
    require(len(families)==15 and len(evidence)==20,'final evidence domain')
    with a.output.open('x',encoding='ascii') as f:
        json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print(len(families),'source families;',len(evidence),'replay identities;',
          len(fixtures),'fixture objects;',len(gcc_rows),'GCC objects;',
          len(archive_rows),'archive member instances')
    for key,row in report['summaries'].items():
        print(key, json.dumps(row,sort_keys=True))
    print('Inventory PASS; G3 bounded host/toolchain domain reconciled. G4 semantic coverage remains open.')


if __name__=='__main__':
    main()
