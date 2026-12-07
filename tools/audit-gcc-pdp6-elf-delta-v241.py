#!/usr/bin/env python3
"""Prove the exact loaded host-ELF delta of the v240 static template repair.

This is deliberately specific to the retained x86-64 PIE compiler build.
Compare all PT_LOAD bytes, not just generated source or disassembly.
The two moved DDIV strings must remain identical through their relocated
pointers. No broader host ABI or source reachability claim is made.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-DIV-LITERAL-FINAL-20261206-V240.json'
OLD=M/'PDP6-GCC-MOVE-ARITH-FINAL-20261206-V239.json'

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def digest(b):return hashlib.sha256(b).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)


class Elf:
    def __init__(self,data):
        self.data=data
        require(data[:6]==b'\x7fELF\x02\x01','ELF64 little endian')
        self.header=struct.unpack_from('<16sHHIQQQIHHHHHH',data)
        h=self.header;require(h[2]==62 and h[11]==64 and h[9] in (0,56),'x86-64 ELF layout')
        self.program=[struct.unpack_from('<IIQQQQQQ',data,h[5]+i*h[9]) for i in range(h[10])]
        sec=[struct.unpack_from('<IIQQQQIIQQ',data,h[6]+i*h[11]) for i in range(h[12])];s=sec[h[13]];names=data[s[4]:s[4]+s[5]]
        self.sections={names[t[0]:names.index(0,t[0])].decode('ascii'):t for t in sec}
    def content(self,n):
        s=self.sections[n];return self.data[s[4]:s[4]+s[5]] if s[1]!=8 else b''
    def offset(self,addr):
        s=next((x for x in self.sections.values() if x[2]&2 and x[1]!=8 and x[3]<=addr<x[3]+x[5]),None);require(s is not None,'address outside loaded section');return s[4]+addr-s[3]
    def pointer(self,addr):return struct.unpack_from('<Q',self.data,self.offset(addr))[0]
    def string(self,addr):
        o=self.offset(addr);return self.data[o:self.data.index(0,o)]


def symbols(p):
    rows=subprocess.check_output(['nm','-an',p],text=True).splitlines();return {x[2]:int(x[0],16) for l in rows if len(x:=l.split())==3 and x[2] in ('output_184','output_186','insn_data')}


def verify(old,new,sym):
    a,b=Elf(old),Elf(new);require(a.header[1]==b.header[1]==3,'PIE');require(a.program==b.program,'program headers')
    h=list(a.header);h[6]=b.header[6];require(tuple(h)==b.header,'ELF header delta beyond section table location')
    require(set(a.sections)==set(b.sections),'section domain');require(all(s==b.sections[n] for n,s in a.sections.items() if s[2]&2),'loaded section layout')
    expected=bytearray(old);allowed={'.note.gnu.build-id','.rodata','.data.rel.ro','.rela.dyn'}
    changed={n for n,s in a.sections.items() if s[2]&2 and a.content(n)!=b.content(n)};require(changed==allowed,'unexpected loaded section changes '+str(changed))
    # The sole header difference points to nonloaded section metadata.
    expected[40:48]=new[40:48]
    note=a.sections['.note.gnu.build-id'];require(note[5]==36 and a.content('.note.gnu.build-id')[:16]==b.content('.note.gnu.build-id')[:16],'build ID format');expected[note[4]+16:note[4]+36]=new[note[4]+16:note[4]+36]
    p184=sym['output_184']+16;p186=sym['output_186'];target=a.pointer(p184);require(b.pointer(p184)==target,'changed template pointer');require(a.string(target)==b'div %0,[%D2]' and b.string(target)==b'div %0,[%2]','exact template change')
    before=b'div %0,[%D2]\0ddiv %0,%2\0ddiv %0,[%D2]\0';after=b'div %0,[%2]\0ddiv %0,%2\0ddiv %0,[%D2]\0\0';off=a.offset(target);require(old[off:off+len(before)]==before and len(before)==len(after),'string extent');expected[off:off+len(before)]=after
    adjustments=[]
    for i,word in enumerate((b'ddiv %0,%2',b'ddiv %0,[%D2]')):
        ptr=p186+i*8;v=a.pointer(ptr);u=b.pointer(ptr);require(u==v-1 and a.string(v)==b.string(u)==word,'DDIV relocation semantics');struct.pack_into('<Q',expected,a.offset(ptr),u);adjustments.append((ptr,v,u))
    rela=a.sections['.rela.dyn'];require(rela[9]==24 and rela[5]%24==0,'RELA layout');refs=[]
    for k in range(rela[4],rela[4]+rela[5],24):
        ptr,typ,add=struct.unpack_from('<QQq',old,k)
        if target<=add<target+len(before):refs.append((ptr,typ,add))
        for p,v,u in adjustments:
            if ptr==p:require(typ==8 and add==v,'relative relocation');struct.pack_into('<q',expected,k+16,u)
    require(sorted(refs)==sorted([(p184,8,target)]+[(p,8,v) for p,v,u in adjustments]),'unexpected references into modified string block')
    require(all(expected[z[2]:z[2]+z[5]]==new[z[2]:z[2]+z[5]] for z in a.program if z[0]==1),'unexpected PT_LOAD bytes')
    return dict(load_segments=[dict(offset=z[2],file_bytes=z[5],memory_bytes=z[6],changed_bytes=sum(x!=y for x,y in zip(old[z[2]:z[2]+z[5]],new[z[2]:z[2]+z[5]]))) for z in a.program if z[0]==1],changed_loaded_sections=sorted(changed),template_address=target,template_pointer=p184,adjustments=[dict(address=p,old=v,new=u,string=a.string(v).decode('ascii')) for p,v,u in adjustments],text_sha256=digest(a.content('.text')),old_rodata_sha256=digest(a.content('.rodata')),new_rodata_sha256=digest(b.content('.rodata')))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('old-build','build','prefix','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();p=json.loads(PARENT.read_text());o=json.loads(OLD.read_text());require(sha(PARENT)=='dec8fb1393607b98e5412d02bdbc58766ba18177709de282c4c8b685738944fe' and sha(OLD)==p['parent_sha256'],'lineage')
    for r in (p,o):
        for n,h in r['manifests'].items():require(sha(M/n)==h,'manifest '+n)
    old=a.old_build/'cc1';new=a.build/'cc1';require(sha(old)==o['driver_selection']['cc1'] and sha(new)==p['driver_selection']['cc1']==sha(a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'),'compiler identity')
    objs=lambda b:{str(f.relative_to(b)):sha(f) for f in b.rglob('*.o')}
    x,y=objs(a.old_build),objs(a.build);require(set(x)==set(y) and len(x)==397 and {n for n in x if x[n]!=y[n]}=={'insn-output.o'},'object delta')
    for n,h in p['generated'].items():require(sha(a.build/n)==h and sha(a.old_build/n)==o['generated'][n],'generated '+n)
    s=(a.old_build/'insn-output.c').read_bytes();t=(a.build/'insn-output.c').read_bytes();needle=b'  "div %0,[%D2]",';require(s.count(needle)==1 and s.replace(needle,b'  "div %0,[%2]",')==t,'generated source delta')
    sym=symbols(old);require(sym==symbols(new) and len(sym)==3,'symbol identity');before,after=old.read_bytes(),new.read_bytes();proof=verify(before,after,sym);elf=Elf(after)
    controls=[]
    for name in ('.text','.rodata','.data.rel.ro','.rela.dyn'):
        bad=bytearray(after);bad[elf.sections[name][4]]^=1
        try:verify(before,bytes(bad),sym)
        except ValueError:controls.append(name)
        else:raise ValueError('accepted extra mutation '+name)
    result=dict(schema='gcc-pdp6-elf-delta-v241',parent_sha256=sha(PARENT),old_cc1_sha256=sha(old),cc1_sha256=sha(new),script_sha256=sha(Path(__file__)),objects_old=x,objects_new=y,generated=p['generated'],symbols=sym,proof=proof,negative_controls=controls,source_complete=False,deployment_ready=False)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 397 objects; exact loaded ELF delta and four negative controls',flush=True)

if __name__=='__main__':main()
