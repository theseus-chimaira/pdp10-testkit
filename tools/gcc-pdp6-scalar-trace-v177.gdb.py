import gdb
import json
from collections import Counter

counts=Counter()

def code(r):
    return str(r['code'])

def address(r,depth=0):
    c=code(r)
    if depth>3:return c
    if c=='REG':return 'REG:'+str(int(r['fld'][0]['rtuint']))
    if c=='PLUS':return 'PLUS('+address(r['fld'][0]['rtx'],depth+1)+','+address(r['fld'][1]['rtx'],depth+1)+')'
    if c in ('MEM','SUBREG','ADDRESSOF','CONST'):return c+'('+address(r['fld'][0]['rtx'],depth+1)+')'
    return c

class Witness(gdb.Breakpoint):
    def __init__(self,line,branch):
        super().__init__('pdp10.c:'+str(line),internal=True)
        self.branch=branch
    def stop(self):
        try:
            frame=gdb.newest_frame()
            op=frame.read_var('op')
            attrs=op['fld'][1]['rtmem']
            meta='none';typ='none';prec=0;offset='unknown';size='unknown';align=0
            if int(attrs):
                align=int(attrs['align'])
                t=attrs['expr']
                if int(t):
                    meta=str(t['common']['code'])
                    ty=t['common']['type']
                    if int(ty):
                        typ=str(ty['common']['code'])
                        if typ=='INTEGER_TYPE':prec=int(ty['type']['precision'])
                for field in ('offset','size'):
                    value=attrs[field]
                    if int(value) and code(value)=='CONST_INT':
                        if field=='offset':offset=str(int(value['fld'][0]['rtwint']))
                        else:size=str(int(value['fld'][0]['rtwint']))
            caller=frame.older()
            sal=caller.find_sal()
            site=(sal.symtab.filename.split('/')[-1]+':'+str(sal.line)) if sal.symtab else '?'
            reload=int(gdb.parse_and_eval('reload_completed'))
            row=(self.branch,str(op['mode']),address(op['fld'][0]['rtx']),int(op['frame_related']),int(op['in_struct']),int(op['volatil']),meta,typ,prec,align,offset,size,caller.name(),site,reload)
            counts[row]+=1
            return False
        except Exception as e:
            print('TRACE_ERROR',repr(e))
            return True

for line,branch in ((7334,'flag'),(7352,'frame-narrow'),(7355,'frame-si')):
    Witness(line,branch)

def done(event):
    for row,n in sorted(counts.items()):
        print('TRACE '+json.dumps([*row,n]))
    print('TRACE_DONE '+str(sum(counts.values()))+' '+str(event.exit_code))
gdb.events.exited.connect(done)
