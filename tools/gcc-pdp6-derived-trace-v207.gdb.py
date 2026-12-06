import gdb
import json
from collections import Counter

counts = Counter()
splits = Counter()
late = Counter()

def code(r):
    return str(r['code'])

def child(r, n):
    return r['fld'][n]['rtx']

def shape(r, depth=0):
    c = code(r)
    if depth > 5:
        return c
    if c == 'REG':
        return 'REG:' + str(int(r['fld'][0]['rtuint']))
    if c == 'CONST_INT':
        return 'INT:' + str(int(r['fld'][0]['rtwint']))
    if c in ('MEM', 'CONST', 'SUBREG'):
        return c + '(' + shape(child(r, 0), depth+1) + ')'
    if c == 'PLUS':
        return c + '(' + shape(child(r, 0), depth+1) + ',' + shape(child(r, 1), depth+1) + ')'
    return c

class Witness(gdb.Breakpoint):
    def stop(self):
        try:
            f = gdb.newest_frame()
            x = f.read_var('x')
            r = f.read_var('reg')
            width = int(f.read_var('len'))
            pos = int(f.read_var('pos'))
            store = int(f.read_var('store'))
            sign = int(f.read_var('sign'))
            a = child(x, 0) if code(x) == 'MEM' else x
            derived = code(x) == 'MEM' and code(a) == 'PLUS' and code(child(a, 0)) == 'MEM' and code(child(a, 1)) == 'CONST_INT'
            nested = code(x) == 'MEM' and code(a) == 'MEM'
            reconstruct = (nested or derived) and pos >= 0 and width in (6,7,8,9,16,18) and pos+width <= 36
            caller = f.older()
            sal = caller.find_sal()
            site = sal.symtab.filename.split('/')[-1]+':'+str(sal.line) if sal.symtab else '?'
            row = (caller.name(), site, store, sign, width, pos, str(r['mode']), shape(r), str(x['mode']), shape(x), int(nested), int(derived), int(reconstruct), int(gdb.parse_and_eval('reload_completed')))
            counts[row] += 1
            return False
        except Exception as e:
            print('TRACE_ERROR',repr(e))
            return True

Witness('output_bitfield_move', internal=True)

class Split(gdb.Breakpoint):
    def stop(self):
        try:
            f=gdb.newest_frame()
            dest=f.read_var('dest')
            src=f.read_var('src')
            pos=int(f.read_var('pos'))
            splits[(pos,shape(dest),shape(src),int(gdb.parse_and_eval('reload_completed')))]+=1
            return False
        except Exception as e:
            print('TRACE_ERROR',repr(e))
            return True

class Late(gdb.Breakpoint):
    def stop(self):
        try:
            f=gdb.newest_frame()
            late[int(f.read_var('which_alternative'))]+=1
            return False
        except Exception as e:
            print('TRACE_ERROR',repr(e))
            return True

Split('pdp10_expand_packed_word_store_at',internal=True)
Late('pdp10_output_movsi',internal=True)

def done(event):
    for row,n in sorted(counts.items()):
        print('TRACE '+json.dumps([*row,n]))
    for row,n in sorted(splits.items()):
        print('SPLIT '+json.dumps([*row,n]))
    for alt,n in sorted(late.items()):
        print('LATE '+json.dumps([alt,n]))
    print('TRACE_DONE '+str(sum(counts.values()))+' '+str(event.exit_code))
gdb.events.exited.connect(done)
