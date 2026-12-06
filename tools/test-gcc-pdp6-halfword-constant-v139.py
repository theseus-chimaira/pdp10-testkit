#!/usr/bin/env python3
"""Exercise the actual halfword predicate and constructors, then link
and execute their literal instruction form. Synthetic RTL is not a
claim that ordinary C reaches either address peephole matcher.
"""
import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def probe(cc1, work, arch, bits, extended):
    src = work / 'halfword-v139.c'
    cmd = ['gdb', '-nx', '-batch', '-ex', 'set pagination off',
           '-ex', 'break rest_of_compilation', '-ex',
           'run -quiet -march=%s -mlong-long-%dbit %s -O2 %s -o %s' %
           (arch, bits, '-mextended' if extended else '-munextended',
            src, work / ('probe-%s-%d.s' % (arch, bits)))]
    expected = {}

    def add(expr):
        cmd.extend(['-ex', expr])

    def check(name, expr, value):
        if name in expected:
            raise ValueError('duplicate probe')
        expected[name] = value
        add('printf "CHECK %s %%d\\n", (int)(%s)' % (name, expr))

    def predicate(name, expr, adjacent, result):
        check(name, 'pdp10_halfword_constant_v139 (%s,%d)' % (expr, adjacent),
              int(result))

    def cint(value):
        return 'gen_rtx_CONST_INT (VOIDmode,%d)' % value

    def symbol_plus(value):
        return 'gen_rtx_CONST (SImode,gen_rtx_PLUS (SImode,$sym,%s))' % cint(value)

    add('set $sym = gen_rtx_SYMBOL_REF (SImode,"pair_v139")')
    add('set $label = gen_rtx_LABEL_REF (SImode,gen_label_rtx ())')
    numeric = (-1, 0, 1, 131070, 131071, 131072, 262142, 262143,
               262144, 1 << 24, (1 << 36) - 1)
    symbolic = (-1, 0, 1, 131070, 131071, 131072, 262143, 1 << 24)
    for i,adj in itertools.product(range(len(numeric)),(0,1)):
        value = numeric[i]
        predicate('numeric_%d_%d' % (i,adj), cint(value), adj,
                  0 <= value <= (1 << 18)-1-adj)
    for i,adj in itertools.product(range(len(symbolic)),(0,1)):
        value = symbolic[i]
        predicate('symbolic_%d_%d' % (i,adj), symbol_plus(value), adj,
                  not extended and 0 <= value <= (1 << 17)-1-adj)
    for name in ('sym','label'):
        for adj in (0,1):
            predicate('%s_%d' % (name,adj),'$'+name,adj,not extended)
    predicate('register','gen_rtx_REG (SImode,3)',0,False)
    predicate('two_symbols','gen_rtx_CONST (SImode,gen_rtx_PLUS (SImode,$sym,$label))',0,False)
    if not extended:
        add('set $dst = gen_rtx_REG (SImode,2)')
        add('set $tmp = gen_rtx_REG (SImode,1)')
        # Compare actual generated replacement with the independently
        # named literal-load constructor, then require actual recognition.
        for n,left,right in [('numeric',cint(262142),cint(262143)),
                             ('symbolic','$sym',symbol_plus(1))]:
            for code in (538,539):
                add('set $left = '+left)
                add('set $right = '+right)
                if code == 538:
                    assignments = ('$dst','$right','$left')
                else:
                    assignments = ('$tmp','$left','$dst')
                for i,expr in enumerate(assignments):
                    add('set recog_data.operand[%d] = %s' % (i,expr))
                add('set $result = gen_peephole2_%d (0,&recog_data.operand[0])' % code)
                add('set $expected = gen_move_two_halves ($dst,$left,$right)')
                check('%s_%d_rtl' % (n,code),'rtx_equal_p ($result,$expected)',1)
                check('%s_%d_recog' % (n,code),'recog ($result,0,0)',116)
    cmd.append(str(cc1))
    cp = subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                        text=True,timeout=60,check=True)
    (work / ('gdb-%s-%d.log' % (arch,bits))).write_text(cp.stdout)
    actual = dict((name,int(value)) for name,value in
                  re.findall(r'^CHECK (\w+) (-?\d+)$',cp.stdout,re.M))
    if actual != expected:
        raise ValueError('predicate or constructor mismatch %s/%d: %s' %
                         (arch,bits,[(k,v,actual.get(k)) for k,v in expected.items()
                                     if actual.get(k)!=v]))
    return dict(arch=arch,bits=bits,extended=extended,checks=actual)


def assembly():
    # Separate local and external symbols exercise the literal pair's
    # two independent halfword relocations; immediate instructions
    # construct the comparison word from the actual linked addresses.
    pairs = [('0777776','0777777'),('pair_a','pair_b'),
             ('pair_a','pair_a+1'),('pair_a+2','pair_b+1'),
             ('pair_external','pair_external+1'),
             ('pair_a+1','pair_external+2')]
    lines = ['.text','.global main','.global pair_external','main:']
    for i,(left,right) in enumerate(pairs,1):
        lines += [' movei 1,%o'%i,' movem 1,fail_id',
                  ' move 1,[%s,,%s]'%(left,right),' movei 2,%s'%right,
                  ' hrli 2,%s'%left,' came 1,2',' jrst fail_v139']
    lines += [' setzm fail_id',' setz 1,',' popj 17,','fail_v139:',
              ' movei 1,1',' popj 17,','.bss','.global fail_id',
              'fail_id:','.block 1','pair_a:','.block 4','pair_b:','.block 4']
    return '\n'.join(lines)+'\n'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('prefix','work'):
        p.add_argument('--'+name,type=Path,required=True)
    a = p.parse_args()
    prefix,work = a.prefix.resolve(),a.work.resolve()
    work.mkdir(parents=True,exist_ok=False)
    cc1 = prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    (work/'halfword-v139.c').write_text('int f(int x){return x+1;}\n',encoding='ascii')
    profiles = [probe(cc1,work,arch,bits,False) for arch,bits in
                itertools.product(('base','pdp6'),(71,72))]
    profiles.append(probe(cc1,work,'kl10',71,True))
    source = work/'pair-v139.s'
    source.write_text(assembly(),encoding='ascii')
    external = work/'pair-external-v139.s'
    external.write_text('.bss\n.global pair_external\npair_external:\n.block 4\n',encoding='ascii')
    support = ROOT/'support/crt0-upstream-v1.s'
    results = []
    for arch,bits,emu in itertools.product(('base','pdp6'),(71,72),('aap','simh')):
        name = '%s-%d-%s'%(arch,bits,emu)
        with (work/(name+'.log')).open('w') as log:
            subprocess.run([prefix/'bin/p10run','--machine','pdp6','--emulator',emu,
                '--gcc-extra','-mlong-long-%dbit'%bits,'--gcc-extra','-march='+arch,
                '--mode','deposit','--exec-mode','step','--step-limit','1000000',
                '--timeout','20','--workdir',work/name,'--name','pair-v139',
                '--expect','__test_exit=0','--expect','fail_id=0',
                support,source,external],env=dict(os.environ,PDP10_PREFIX=str(prefix)),
                stdout=log,stderr=subprocess.STDOUT,check=True,timeout=35)
        results.append(name)
    evidence = dict(schema='gcc-pdp6-halfword-constant-v139',cc1_sha256=sha(cc1),
                    tool_sha256=sha(Path(__file__)),profiles=profiles,
                    assembly_sha256=sha(source),external_sha256=sha(external),
                    startup_sha256=sha(support),guest_checks=results,
                    tools={n:sha(prefix/'bin'/n) for n in
                           ('pdp10-dec-none-as','dlink','p10run','pdp6','pdp6-aap','pdp6-aap-batch-v1')})
    with (work/'results-v139.json').open('x',encoding='ascii') as f:
        json.dump(evidence,f,indent=2,sort_keys=True);f.write('\n')
    print(sum(len(r['checks']) for r in profiles),'predicate/constructor checks;',
          len(results),'guest checks PASS')


if __name__ == '__main__':
    main()
