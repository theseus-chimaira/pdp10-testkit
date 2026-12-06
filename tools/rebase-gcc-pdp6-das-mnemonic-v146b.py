#!/usr/bin/env python3
"""Bind G3b2 operand repair to v144 and the actual compiler/object replay."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
REG=ROOT/'tests/semantic/regression'
PARENT=M/'PDP6-GCC-DAS-OPERAND-REBASE-20261205-V145B.json'
G3A=runpy.run_path(str(ROOT/'tools/inventory-gcc-pdp6-das-optimizer-v143.py'))
NATIVE=runpy.run_path(str(ROOT/'misc/das/check-das-native-chain.py'))
ENC=runpy.run_path(str(ROOT/'tools/test-das-mnemonic-resolution-v146b.py'))
sha,require=ENC['sha'],ENC['require']

# Bound every changed source interval; outside these intervals the
# prior source must match byte-for-byte. The compact alias table
# itself is independently decoded by the encoding replay.
REGIONS=[
    ('/* Convert the exactly matched mnemonic alphabet', 'static int lookup_op_key5(', 'static int lookup_op_key5('),
    ('static das_word_t token_key(', 'static das_word_t token_key(', 'static enum das_token classify_token('),
    ('static enum das_token classify_token(', 'static enum das_token classify_token(', 'static int isname0('),
    ('static das_word_t sixbit_mn(', '/* Exact case-insensitive keys,', 'static int das_strict_base'),
    ('#if !defined(DAS_NATIVE_PHASE1_ONLY)\nstatic int lookup_fixed_ac_alias(', '/* One 36-bit word per fixed-AC alias:', 'static das_word_t das_enc_io('),
    ('static int literal_first_token_is_operator(', 'static int literal_operator(', 'static char *das_format_u10_digits('),
    ('static int literal_first_token_is_operator(', '/* Return 2 for a word wrapper,', 'static int lit_find_text('),
    ('parse_data_word_radix(struct asmctx *c', 'parse_data_word_radix(struct asmctx *c', 'static int\nparse_data_word('),
]
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','old-prefix','prefix','work','object-work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    root=a.git_root.resolve();w=a.work.resolve();old=a.old_prefix.resolve();new=a.prefix.resolve()
    parent=json.loads(PARENT.read_text())
    source=root/'das/das.c';backup=w/'das-before-v146.c'
    before=backup.read_text();after=source.read_text()
    require(sha(backup)==parent['source_sha256']['das/das.c'],'old DAS source drift')
    of,nf=G3A['functions'](before),G3A['functions'](after)
    require(of==nf and len(nf)==47,'optimizer decision body drift')
    require(all(hashlib.sha256(v.encode()).hexdigest()==parent['optimizer_functions'][k]['sha256']
                for k,v in nf.items()),'stale optimizer ledger')
    restored=after
    changes={}
    for i,(o,n,end) in enumerate(REGIONS):
        # The old literal operator has both a prototype and a body.
        start_old=before.index(o)
        if i==6:start_old=before.index(o,start_old+1)
        ob=before[start_old:before.index(end,start_old)]
        start_new=after.index(n)
        nb=after[start_new:after.index(end,start_new)]
        require(ob!=nb,'missing changed region '+n)
        if not nb:
            require(i==0 and restored.count(end)==1,'unexpected deleted interval')
            restored=restored.replace(end,ob+end,1)
        else:
            require(restored.count(nb)==1,'ambiguous changed region '+n)
            restored=restored.replace(nb,ob,1)
        changes[str(i)+':'+o]=[hashlib.sha256(v.encode()).hexdigest() for v in (ob,nb)]
    restored=restored.replace('classify_token(c, name) != DAS_TOK_OTHER ||\n        opcode_name_known(name))','classify_token(c, name) != DAS_TOK_OTHER ||\n        lookup_op_mn(sixbit_mn(name), 0) >= 0)',1)
    restored=restored.replace('opcode_name_known(parsed.key))','lookup_op_mn(sixbit_mn(parsed.key), 0) >= 0)',1)
    require(restored==before,'unreviewed DAS source changes')
    require(hashlib.sha256(G3A['body'](after,'parse_octal_field').encode()).hexdigest()==
            parent['shared_octal_field_sha256'],'shared operand scanner drift')
    for k,h in parent['source_sha256'].items():
        if k not in ('das/das.c','das/DAS.SIXMD'):
            require(sha(root/k)==h,'tool source drift '+k)
    er=w/'mnemonic-replay-v146b/results-v146b.json'
    tr=w/'operands-v146b/results-v145b.json'
    gr=w/'g3a-replay-v146b/results-v143.json'
    r,t,g=[json.loads(p.read_text()) for p in (er,tr,gr)]
    require(r['parent_sha256']==sha(PARENT) and r['source_sha256']==t['source_sha256']==sha(source),
            'source binding mismatch')
    require(r['tool_sha256']==sha(ROOT/'tools/test-das-mnemonic-resolution-v146b.py') and
            t['tool_sha256']==sha(ROOT/'tools/test-das-operands-v145b.py') and
            g['tool_sha256']==sha(ROOT/'tools/test-das-signed-immediate-opaque-skip-v143.py'),'test drift')
    for replay in (r,t):
        for k,h in replay['oracle_sha256'].items():require(sha(ROOT/'tools'/k)==h,'oracle drift '+k)
    require(r['fixture_sha256']==sha(ROOT/'misc/das/dxr-mnemonic-symbol-v146b.s'),'fixture drift')
    for k,h in t['fixtures'].items():require(sha(ROOT/'misc/das'/k)==h,'fixture drift '+k)
    require(r['rows']==ENC['inventory'](before,after) and len(r['rows'])==457 and len(r['words'])==1371,
            'spelling domain drift')
    require(len(r['collisions'])==457 and sum(not x['old_correct'] for x in r['collisions'])==35,
            'collision domain drift')
    require(len(r['negatives'])==240 and all(not x['new'] for x in r['negatives']) and
            sum(x['old'] for x in r['negatives'])==180,'negative spelling domain')
    require(len(r['controls'])==45 and all(x['new']==x['expected'] for x in r['controls']),'extra controls')
    require(len(r['executions'])==5 and len(r['expected'])==9 and
            all(x['actual']==r['expected'] for x in r['executions']),'guest replay')
    require(r['bare_words']['old']!=r['bare_words']['new'],'bare symbol regression')
    require(len(t['matrices'])==5 and sum(x['words'] for x in t['matrices'])==4495 and
            len(t['positive'])==6 and len(t['negative'])==145 and
            all(not x['new'] for x in t['negative']) and sum(x['old'] for x in t['negative'])==115,
            'operand replay drift')
    require(len(t['executions'])==20 and sum(x['accepted'] for x in t['executions'])==15,
            'operand guest domain')
    require(len(g['results'])==10 and all(not x['mismatches'] for x in g['results'] if x['version']=='new'),
            'G3a replay drift')
    for k,h in r['tools_sha256'].items():require(sha(new/'bin'/k)==h==g['tools_sha256'][k]==t['tools_sha256'][k],'guest tool drift '+k)
    require(r['das_sha256']==t['das_sha256']==g['das_sha256']==sha(new/'bin/das') and
            r['das2_sha256']==t['das2_sha256']==g['das2_sha256']==sha(new/'bin/das2'),'new assembler binding')
    require(r['old_das_sha256']==parent['driver_selection']['as']==sha(old/'bin/das') and
            r['old_das2_sha256']==parent['das2_sha256']==sha(old/'bin/das2'),'old assembler binding')
    for k,h in parent['archives'].items():
        for prefix in (old,new):
            require(sha(prefix/'lib/gcc-lib/pdp10-dec-none/3.2'/k)==h,'archive drift '+k)
    env=dict(os.environ,PDP10_PREFIX=str(new));gcc=new/'bin/pdp10-dec-none-gcc'
    selected={}
    for k in ('cc1','as'):
        path=Path(subprocess.check_output([gcc,'-print-prog-name='+k],env=env,text=True).strip())
        selected[k]=sha(path)
    require(selected=={'cc1':parent['driver_selection']['cc1'],'as':r['das_sha256']},'driver selection drift')
    expected=parent['gcc_objects'];work=a.object_work.resolve();work.mkdir(exist_ok=False)
    g3a=json.loads((M/'PDP6-GCC-DAS-OPTIMIZER-INVENTORY-20261205-V143.json').read_text())
    for k,h in g3a['fixture_sha256'].items():require(sha(REG/k)==h,'C fixture drift '+k)
    def cell(x):
        d=work/('%s-%s-%d-%s'%(Path(x['fixture']).stem,x['arch'],x['bits'],x['opt']));d.mkdir()
        obj=d/'candidate.dobj'
        cmd=[gcc,'-march='+x['arch'],'-mlong-long-%dbit'%x['bits'],'-'+x['opt'],
             '-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),'-I'+str(ROOT/'support/include'),
             '-c',REG/x['fixture'],'-o',obj]
        with (d/'compile.log').open('w') as log:
            subprocess.run([str(x) for x in cmd],cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
        require(sha(obj)==x['object_sha256'],'GCC object drift '+d.name)
        return x
    with ThreadPoolExecutor(max_workers=4) as pool:objects=list(pool.map(cell,expected))
    require(len(objects)==72,'object replay incomplete')
    suites={'fast':'das fast input and DXR equivalence tests passed',
            'full':'das DXR binary and native self-test passed',
            'optimizer':'DAIMOS SIXBIT filter contract passed',
            'link':'DAS DOBJ/DARC/DLINK integration passed',
            'layout':'7/7 relative layout cases, DOBJ execution and DXR phase transport PASS',
            'phase':'6/6 host phase naming and transport checks PASS'}
    suite_hash={}
    for k,marker in suites.items():
        path=w/(k+'-v146b.log');require(marker in path.read_text(),'suite incomplete '+k)
        suite_hash[k]=sha(path)
    native={}
    for name in ('das','das1','das2'):
        path=w/'native-v146b'/(name+'.dxr')
        img,bss,proc=NATIVE['image_info'](path)
        subprocess.run([str(new/'bin/dxrcheck'),'-q',str(path)],check=True,timeout=30)
        native[name]=dict(image=img,bss=bss,process=proc,sha256=sha(path))
    require([native[k]['image'] for k in ('das','das1','das2')]==[378,14998,13388] and
            [native[k]['process'] for k in ('das','das1','das2')]==[1402,16857,15049],
            'native sizes drift')
    sources=dict(parent['source_sha256'],**{'das/das.c':sha(source),'das/DAS.SIXMD':sha(root/'das/DAS.SIXMD')})
    record=dict(schema='gcc-pdp6-das-mnemonic-g3b2b-v146b',parent_sha256=sha(PARENT),
        source_sha256=sources,tool_sha256=sha(Path(__file__)),reviewed_regions=changes,
        shared_octal_field_sha256=parent['shared_octal_field_sha256'],
        mnemonic_replay_sha256=sha(er),operand_replay_sha256=sha(tr),g3a_replay_sha256=sha(gr),
        driver_selection=selected,das2_sha256=r['das2_sha256'],archives=parent['archives'],
        optimizer_functions=parent['optimizer_functions'],
        rewrite_families=parent['rewrite_families'],gcc_objects=objects,suite_sha256=suite_hash,
        native_images=native,native_build_log_sha256=sha(w/'native-v146b.log'),
        native_build_tool_sha256={k:sha(new/'bin'/k) for k in ('kcc','dlink')},
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(record,f,sort_keys=True,indent=2);f.write('\n')
    print('G3b2b source rebase PASS; 72 GCC objects unchanged; 20 archives unchanged')

if __name__=='__main__':main()
