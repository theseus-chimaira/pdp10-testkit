#!/usr/bin/env python3
"""Full-name identity across spill, phase transport, DOBJ and real links."""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREFIX = Path(os.environ['PDP10_PREFIX'])
DAS = Path(os.environ.get('DAS_ROOT', PREFIX / 'bin')) / 'das'
DAS2 = DAS.with_name('das2')
TMP = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
TMP.mkdir(parents=True, exist_ok=True)


def run(args, work, expected=True, data=None):
    p = subprocess.run(list(map(str, args)), cwd=work, input=data,
                       capture_output=True, timeout=60)
    assert (p.returncode == 0) == expected, (args,p.returncode,p.stdout,p.stderr)
    return p


def main():
    a = 's' + 'a'*61 + 'x'
    b = 's' + 'a'*61 + 'y'
    assert len(a) == len(b) == 63
    c = 'e' + 'b'*61 + 'x'
    d = 'e' + 'b'*61 + 'y'
    too_long = a + 'z'
    with tempfile.TemporaryDirectory(prefix='das-long-identifiers-v1.', dir=TMP) as path:
        w = Path(path)
        # Force more records than cache slots so the long spellings must
        # survive both scratch record writes and subsequent cache misses.
        src = w/'probe.s'
        src.write_text('.text\n.entry '+b+'\n'+a+': .word 011\n'+b+': .word 022\n'+
                       ''.join('L%03d: .word 0\n'%i for i in range(130))+
                       '.word '+a+'\n.word '+b+'\n', encoding='ascii')
        for flags in ([], ['-F']):
            outputs=[]
            for transport in ([], ['-P']):
                out=w/'probe.dxr'; labels=w/'probe.labels'
                run([DAS,'-A',*flags,*transport,'-L',labels,'-O',out,src],w)
                data=out.read_bytes()
                assert int.from_bytes(data[:8],'little') & 0o777777 == 1
                values=dict(line.split() for line in labels.read_text().splitlines())
                assert values[a]=='000000' and values[b]=='000001', values
                outputs.append((data,labels.read_bytes()))
            assert outputs[0]==outputs[1]
        # DOBJ names themselves may be all 63 characters, not just locals.
        provider=w/'provider.s'; caller=w/'caller.s'
        provider.write_text('.text\n.globl '+c+','+d+'\n'+c+': .word 011\n'+d+': .word 022\n',encoding='ascii')
        caller.write_text('.text\n.globl start\n.entry start\n.extern '+c+','+d+'\nstart: .word '+c+'\n.word '+d+'\n',encoding='ascii')
        for flags in ([], ['-F']):
            for f in (provider,caller):
                run([DAS,*flags,'-C','-O',f.with_suffix('.dobj'),f],w)
            for f in (provider,caller):
                r=run([PREFIX/'bin/pdp10-objdump','-t',f.with_suffix('.dobj')],w)
                assert c.encode() in r.stdout and d.encode() in r.stdout,r.stdout
            out=w/'linked.dxr'
            run([PREFIX/'bin/dlink','-b','1000','-o',out,caller.with_suffix('.dobj'),provider.with_suffix('.dobj')],w)
            run([PREFIX/'bin/dxrcheck','-q',out],w)
            # Host DXR word serialization is little endian 64-bit, same
            # independent reader used by the existing DOBJ tests.
            from runpy import run_path
            read=run_path(str(ROOT/'tools/test-dobj3-word36-v65f.py'))['read']
            words=read(out)
            assert words[3:7]==[0o1002,0o1003,0o11,0o22],words
        # Every name-bearing entry path must reject rather than shorten.
        bad = [('.text\n'+too_long+': .word 0\n',[]),
               ('.text\n'+a+': .word 0\n.word '+too_long+'\n',[]),
               ('.text\n'+a+': .word 0\n.entry '+too_long+'\n',[]),
               ('.text\n.globl '+too_long+'\n.word 0\n',['-C']),
               ('.text\n.equ '+too_long+',1\n.word 0\n',[]),
               ('.text\n'+a+': .word 0\n'+a+': .word 1\n',[])]
        for i,(source,options) in enumerate(bad):
            f=w/('bad%d.s'%i); f.write_text(source,encoding='ascii')
            for flags in ([], ['-F']):
                r=run([DAS,*options,*flags,'-O',w/'bad.dxr',f],w,False)
                assert b'das:' in r.stderr,r.stderr
        # Capture the actual private phase stream using a phase-2 recorder.
        # Reject the old magic and truncated new records before emission.
        cap=w/'capture';cap.mkdir();shutil.copy2(DAS,cap/'das')
        rec=cap/'das2';rec.write_text('#!/bin/sh\nfor last do :; done\ncp "$last" captured.d2r\n',encoding='ascii');rec.chmod(0o755)
        run([cap/'das','-O',w/'capture.dxr',src],w)
        stream=(w/'captured.d2r').read_bytes()
        assert len(stream)>8 and int.from_bytes(stream[:8],'little')==0o444163436470,stream[:8]
        run([DAS2,'-P','-O',w/'captured.dxr'],w,data=stream)
        for bad in ((0o444163516222).to_bytes(8,'little')+stream[8:],
                    (0o444163516223).to_bytes(8,'little')+stream[8:],
                    stream[:100]):
            r=run([DAS2,'-P','-O',w/'invalid.dxr'],w,False,data=bad)
            assert b'malformed private DASCTX' in r.stderr,r.stderr
    print('DAS 63-character identity, spill, phase pair, DOBJ/link, 12 rejection cases and 3 bad streams PASS')


if __name__=='__main__':
    main()
