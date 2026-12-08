#!/usr/bin/env python3
"""Measure actual byte printer boundaries in a fixed natural C matrix.
Do not infer instruction ownership from adjacent -dp annotations.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib,json
from pathlib import Path
import re,shlex,subprocess
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    a=argparse.ArgumentParser()
    for n in ('prefix','context','work','output'):a.add_argument('--'+n,type=Path,required=True)
    a.add_argument('--cc1-sha256',required=True)
    a=a.parse_args();a.work.mkdir()
    cc=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';assert sha(cc)==a.cc1_sha256
    r=json.loads(a.context.with_suffix('.json').read_text())
    assert r['cc1_sha256']==a.cc1_sha256 and not r['errors']
    def task(q):
        f,b,o=q['fixture'],q['bits'],q['opt'];d=a.work/q['cell'];d.mkdir()
        src=ROOT/'tests/semantic/regression'/(f+'.c')
        assert sha(src)==q['source_sha256']
        old=a.context/q['cell']/'oracle.s';assert sha(old)==q['assembly_sha256']
        if f=='gcc-packed-record-byte-position-v48d':
            hist=Path.home()/'tmp/gcc-narrow-v260.K6vwgP5M/natural-v260'/('main-candidate-%d-pdp6-%s-%s'%(b,o,f))
            cmd=json.loads((hist/'command.json').read_text())[1:]+['-dp']
            (d/'oracle.c').write_bytes(src.read_bytes())
        else:
            cmd=['-quiet','-march=pdp6','-mlong-long-%dbit'%b,'-'+o,'-std=c99','-fno-builtin','-fno-common','-ffreestanding','-dp',str(src),'-o','oracle.s']
        script='''set pagination off
set confirm off
break final.c:2604 if insn_code_number==42 || insn_code_number==45 || insn_code_number==46 || insn_code_number==48
commands
silent
printf "START %d %d %ld %d\\n", insn->fld[0].rtint, insn_code_number, (long)ftell(asm_out_file), (int)insn_default_length(insn)
continue
end
break final.c:2683 if insn_code_number==42 || insn_code_number==45 || insn_code_number==46 || insn_code_number==48
commands
silent
printf "END %d %d %ld\\n", insn->fld[0].rtint, insn_code_number, (long)ftell(asm_out_file)
continue
end
run '''+shlex.join(cmd)+'\n'
        (d/'probe.gdb').write_text(script)
        with (d/'gdb.log').open('w') as log:
            subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=240)
        log=(d/'gdb.log').read_text()
        assert 'exited normally' in log,'compiler completion'
        s=(d/'oracle.s').read_bytes();assert s==old.read_bytes(),'trace changed output'
        result=[];start=None
        for line in log.splitlines():
            if line.startswith('START '):
                assert start is None
                start=list(map(int,line.split()[1:]))
            if line.startswith('END '):
                e=list(map(int,line.split()[1:]));assert start and start[:2]==e[:2]
                text=s[start[2]:e[2]].decode()
                inst=[l.split(';',1)[0].strip() for l in text.splitlines() if re.match(r'^\s*[A-Za-z][A-Za-z0-9]*\s',l)]
                result.append(dict(uid=start[0],code=start[1],length=start[3],emitted=len(inst),instructions=inst))
                start=None
        assert start is None
        return dict(cell=q['cell'],source_sha256=sha(src),assembly_sha256=sha(d/'oracle.s'),script_sha256=sha(d/'probe.gdb'),log_sha256=sha(d/'gdb.log'),rows=result)
    def collect(q):
        try:return task(q),None
        except Exception as e:return None,dict(cell=q['cell'],error=str(e))
    with ThreadPoolExecutor(max_workers=4) as ex:done=list(ex.map(collect,r['rows']))
    rows=[r for r,e in done if r];errors=[e for r,e in done if e]
    p=dict(schema='gcc-pdp6-byte-natural-trace-v277',cc1_sha256=a.cc1_sha256,script_sha256=sha(Path(__file__)),context_sha256=sha(a.context.with_suffix('.json')),rows=rows,errors=errors,
           cases=sum(len(r['rows']) for r in rows),deviations=sum(x['length']!=x['emitted'] for r in rows for x in r['rows']))
    with a.output.open('x') as out:json.dump(p,out,sort_keys=True,indent=2);out.write('\n')
    print('COMPLETE',len(rows),'cells',p['cases'],'printer calls',p['deviations'],'deviations',len(errors),'errors')
    if errors:raise SystemExit(1)
if __name__=='__main__':main()
