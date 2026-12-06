#!/usr/bin/env python3
"""Check the DOBJ1 to DXR LH18 representability boundary.

Use actual DAS objects, selected archives, independent image/bitmap
reconstruction and guest execution. Do not treat DXR as MRES.
"""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-DAS-MIXED-REBASE-20261205-V148C.json'
O=runpy.run_path(str(ROOT/'tools/audit-pdp6-gcc-price-forms-v7.py'))
G=runpy.run_path(str(ROOT/'tools/test-das-signed-immediate-opaque-skip-v143.py'))
H=(1<<18)-1
HALT=0o254200000000


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def run(args,log):
    p=subprocess.run(list(map(str,args)),capture_output=True,text=True,timeout=60)
    log.write_text(p.stdout+p.stderr,encoding='ascii',errors='backslashreplace')
    return p.returncode==0


def obj(p):
    return O['object_data'](O['words'](p))


def expected(objects,defs,base):
    """Independently reconstruct the legacy DXR2/TX2 image and RH map."""
    tw,dw,bw,addresses,image=O['replay_image'](objects,defs,base)
    entry=O['replay_entry'](objects,addresses,base,len(image))-base
    bits=[0]*((len(image)+35)//36)
    t,d=0,tw
    left=0
    right=0
    for o in objects:
        for sec,kind,target,off,sym,add in o['relocs']:
            relative=base==0 and (kind in (1,3) or defs[o['symbols'][sym-1][0]][1]!=0)
            if relative:
                loc=(t if sec==1 else d)+off
                if kind in (3,4):
                    left+=1
                else:
                    right+=1
                    bits[loc//36]|=1<<(35-loc%36)
        t+=len(o['text'])
        d+=len(o['data'])
    return tuple([O['sixbit']('DXR2  ')&~H|entry,len(image)<<18|bw,
                  tw<<18|0o647022]+image+bits),left,right


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('old-link','prefix','work','host-source','native-source'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    w=a.work.resolve();w.mkdir(parents=True,exist_ok=False)
    tools=a.prefix.resolve()/'bin'
    old=a.old_link.resolve();new=tools/'dlink'
    parent=json.loads(PARENT.read_text())
    require(sha(old)==parent['native_build_tool_sha256']['dlink'],'old linker drift')
    require(sha(tools/'das')==parent['driver_selection']['as'],'assembler drift')
    records=[]
    fixtures={}
    def assemble(name,source,abi):
        src=w/(name+'.s');out=w/(name+'.dobj')
        if abi:
            source='.abi '+('native71' if abi==71 else 'raw72')+'\n'+source
        src.write_text(source,encoding='ascii')
        cmd=[tools/'das','-C']
        require(run(cmd+['-O',out,src],w/(name+'-assemble.log')),name+' assembly failed')
        fixtures[name]=dict(source_sha256=sha(src),object_sha256=sha(out))
        return out
    # Every location section, target section, and halfword kind.
    # Absolute symbol LH18 is a valid relocatable DXR, not a local address.
    for abi in (0,71,72):
        for location,kind,target in itertools.product(
                ('text','data'),('rh','lh','both'),('local-text','local-data','local-bss',
                'symbol-text','symbol-data','symbol-bss','symbol-abs')):
            name='%d-%s-%s-%s'%(abi,location,kind,target)
            local=target.startswith('local')
            abs_target=target=='symbol-abs'
            prefix='.text\n.entry start\n.global start\nstart: HALT\n'
            if local:
                addr='anchor'
                if target=='local-text':
                    prefix+='anchor: .word 0\n'
                elif target=='local-data':
                    prefix+='.data\nanchor: .word 0\n'
                else:
                    prefix+='.bss\nanchor: .block 2\n'
            else:
                addr='external'
                prefix+='.extern external\n'
            value=addr+',,0123' if kind=='lh' else '0123,,'+addr if kind=='rh' else addr+',,'+addr
            src=prefix+'.'+location+'\n.word '+value+'\n'
            root=assemble(name,src,abi)
            objects=[obj(root)]
            paths=[root]
            archive={}
            if not local:
                provider='.global external\n'
                if abs_target:
                    provider+='.equ external,012345\n'
                elif target=='symbol-text':
                    provider+='.text\nexternal: .word 0\n'
                elif target=='symbol-data':
                    provider+='.data\nexternal: .word 0\n'
                else:
                    provider+='.bss\nexternal: .block 2\n'
                member=assemble(name+'-provider',provider,abi)
                ap=w/(name+'.darc')
                require(run([tools/'darc','-o',ap,member],w/(name+'-archive.log')),'archive build')
                archive={'provider':O['archive'](ap)}
                paths.append(ap)
            objects,selected,defs=O['resolve'](objects,archive)
            require(len(selected)==(0 if local else 1),'archive selection mismatch')
            for base in (0,0o20,0o1000):
                oracle,left,right=expected(objects,defs,base)
                accept=left==0
                row=dict(case=name,base=base,relative_lh=left,relative_rh=right,
                    selected=selected,expected_accepted=accept,
                    oracle_sha256=hashlib.sha256(b''.join(v.to_bytes(8,'little') for v in oracle)).hexdigest())
                for tag,link in (('old',old),('new',new)):
                    out=w/(name+'-%o-'%base+tag+'.dxr')
                    log=out.with_suffix('.log')
                    ok=run([link,'-b','0%o'%base,'-o',out,*paths],log)
                    if tag=='old':
                        require(ok and O['words'](out)==oracle,'old fixed/relative encoding '+name)
                    else:
                        require(ok==accept,'new representability decision '+str(row))
                        if ok:
                            require(O['words'](out)==oracle,'new linked word or bitmap mismatch '+name)
                        else:
                            require(not out.exists() and 'LH18 relocation needs fixed-base DXR linking' in log.read_text(),
                                    'failed output or incorrect diagnostic '+name)
                    row[tag]=dict(accepted=ok)
                    if ok:row[tag]['sha256']=sha(out)
                records.append(row)
    # A real fixed-base guest reads independent LH/RH fields.
    source=('.text\n.entry start\n.global start,results_v149\n'
        'start: MOVE 1,pair\nMOVEM 1,results_v149\n'
        'MOVE 1,left\nMOVEM 1,results_v149+1\n'
        'MOVE 1,right\nMOVEM 1,results_v149+2\nHALT\n'
        '.data\nanchor: .word 0\n'
        'pair: .word anchor,,anchor\nleft: .word anchor,,0123\n'
        'right: .word 0456,,anchor\nresults_v149: .block 3\n')
    root=assemble('guest',source,0)
    objects=[obj(root)];defs=O['definitions'](objects)
    base=0o1000
    d=w/'guest';d.mkdir()
    image=d/'guest.dxr';mapping=d/'guest.map'
    require(run([new,'-b','01000','-o',image,'-M',mapping,root],d/'link.log'),'guest link failed')
    oracle,lh,rh=expected(objects,defs,base)
    require(not lh and not rh and O['words'](image)==oracle,'guest image mismatch')
    labels=G['labels'](mapping)
    # The fixture has seven text words, then the first data word.
    address=base+7
    exp=[address<<18|address,address<<18|0o123,0o456<<18|address]
    guests=G['guests'];guests.__globals__['EXPECTED']=exp
    n,actual=guests(tools,d,image,False,labels['results_v149'])
    require(actual==exp,'guest LH/RH mismatch')
    # The CLI always emits a DXR companion before an optional MRES.
    # Its MRES-specific two-bit map is not modified by the DXR guard.
    # Check an ordinary RH-only paired output remains byte-identical.
    root=assemble('mres-rh','.text\n.entry start\n.global start\nstart: HALT\n.data\n.word start\n',0)
    mres={}
    for tag,link in (('old',old),('new',new)):
        out=w/('mres-'+tag+'.dxr');package=w/('mres-'+tag+'.dobj')
        require(run([link,'-o',out,'-R',package,'-N','package','-X','start',root],
                    w/('mres-'+tag+'.log')),'RH MRES companion failed')
        mres[tag]=(sha(out),sha(package))
    require(mres['old']==mres['new'],'RH MRES companion changed')
    root=assemble('mres-both','.text\n.entry start\n.global start\nstart: HALT\n.data\n.word start,,start\n',0)
    for tag,link in (('old',old),('new',new)):
        out=w/('mres-both-'+tag+'.dxr');package=w/('mres-both-'+tag+'.dobj')
        ok=run([link,'-o',out,'-R',package,'-N','package','-X','start',root],
               w/('mres-both-'+tag+'.log'))
        require(ok==(tag=='old'),'paired MRES representability')
        if ok:
            # MRES records both halves (code 3 at image offset 1);
            # the DXR companion has only its RH bit.
            payload=obj(package)['data']
            require(payload==(O['sixbit']('MRES1 '),2<<18,(1<<18)|1,0,HALT,0,3<<32),
                    'old MRES payload')
            require(O['words'](out)[-1]==1<<34,'old DXR companion RH bit')
            mres['both-old']=(sha(out),sha(package))
        else:
            require(not out.exists() and not package.exists(),'partial paired output')
            mres['both-new']='rejected: unrepresentable DXR companion'
    record=dict(schema='dlink-lh18-dxr-v149',parent_sha256=sha(PARENT),
        host_source_sha256=sha(a.host_source),native_source_sha256=sha(a.native_source),
        old_link_sha256=sha(old),link_sha256=sha(new),das_sha256=sha(tools/'das'),
        tool_sha256=sha(Path(__file__)),fixtures=fixtures,records=records,
        oracle_sha256={k:sha(ROOT/'tools'/k) for k in ('audit-pdp6-gcc-price-forms-v7.py',
            'test-das-signed-immediate-opaque-skip-v143.py')},
        guest=dict(actual=actual,expected=exp,words=n,sha256=sha(image)),
        tools_sha256={k:sha(tools/k) for k in ('das','darc','dlink','dxrconvert','pdp6-aap-batch-v1','pdp6')},
        mres=mres,source_complete=False,deployment_ready=False)
    with (w/'results-v149.json').open('x',encoding='ascii') as f:
        json.dump(record,f,sort_keys=True,indent=2);f.write('\n')
    print(len(records),'link cells;',sum(not r['expected_accepted'] for r in records),
          'old silent LH losses rejected;',6,'guest comparisons PASS')


if __name__=='__main__':main()
