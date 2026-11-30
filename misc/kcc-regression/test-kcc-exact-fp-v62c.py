#!/usr/bin/env python3
"""Independent rational oracle for KCC literals and folded target words."""
import os
import pathlib
import random
import re
import subprocess
import tempfile
from fractions import Fraction

PREFIX = pathlib.Path(os.environ["PDP10_PREFIX"])
MASK = (1 << 35) - 1
SIGN = 1 << 35

def normalized(x):
    e=128
    while x >= 1:
        x /= 2
        e += 1
    while x < Fraction(1,2):
        x *= 2
        e -= 1
    return x,e

def image(x, bits=62, mode="even"):
    if not x:
        return (0,) if bits==27 else (0,0)
    neg=x<0
    x,e=normalized(abs(x))
    scaled=x*(1 << bits)
    f,r=divmod(scaled.numerator,scaled.denominator)
    if mode!="truncate" and (2*r>scaled.denominator or
            (2*r==scaled.denominator and
             (mode=="away" or (mode=="positive" and not neg) or
              (mode=="even" and f&1)))):
        f+=1
    if f==1<<bits:
        f>>=1; e+=1
    if e<0: return (0,) if bits==27 else (0,0)
    if e>255: return None
    if bits==27:
        h=(e<<27)|f
        return ((-h if neg else h)&((1<<36)-1),)
    z=(e<<62)|f
    if neg: z=(-z)%(1<<71)
    h,l=divmod(z,SIGN)
    return h,l|(h&SIGN)

def from_image(w):
    if len(w)==1: h,l=w[0],0
    else: h,l=w
    neg=bool(h&SIGN)
    z=(h<<35)|(l&MASK)
    if neg: z=(-z)%(1<<71)
    e,f=divmod(z,1<<62)
    return Fraction(-f if neg else f,1<<62)*Fraction(2)**(e-128)

def decimal(x):
    """Render a dyadic rational exactly in decimal, no host floats."""
    neg=x<0; x=abs(x)
    n,d=x.numerator,x.denominator
    k=d.bit_length()-1
    assert d==1<<k
    s=str(n*5**k).zfill(k+1)
    return ("-" if neg else "")+(s[:-k]+"."+s[-k:] if k else s+".0")

def hexf(f,e,neg=False):
    return ("-" if neg else "")+"0x%xp%d"%(f,e-190)

def make_cases(cpu):
    rng=random.Random(62003)
    ds=[]; fs=[]; ints=[]
    # Midpoints at many exponent boundaries, with tails beyond the
    # 198-decimal-place fixed grid. Compare both literal syntaxes.
    for e in (-2,-1,0,1,2,31,67,128,129,190,254,255):
        for f in (1<<61,(1<<61)+1,(1<<62)-2):
            x=Fraction(f,1<<62)*Fraction(2)**(e-128)
            ulp=Fraction(2)**(e-190)
            for v in (x,x+ulp/2,x+ulp/2-Fraction(2)**-710,
                      x+ulp/2+Fraction(2)**-710):
                w=image(v)
                if w is not None:
                    ds.append((decimal(v),w))
                    ds.append(("-"+decimal(v),image(-v)))
            ds.append((hexf(f,e),image(x)))
    # Include the rounding carry from the previous exponent bin.
    # Both sides of the midpoint must agree in decimal and hex.
    for bits, target in ((27, fs), (62, ds)):
        for f in ((1 << (bits+1))-3, (1 << (bits+1))-2,
                  (1 << (bits+1))-1):
            # f is a doubled significand in biased exponent -1.
            x=Fraction(f,1 << (bits+1))*Fraction(2)**-129
            for sign in (-1,1):
                v=sign*x
                suffix="F" if bits==27 else ""
                target.append((decimal(v)+suffix,image(v,bits)))
                target.append((("-" if sign<0 else "")+
                    "0x%xp%d"%(f,-130-bits)+suffix,image(v,bits)))
    # Literal exponents compensating long runs of digits, non-dyadic
    # decimals, exact native unsigned-word integer conversions.
    for s,x in (("35.7",Fraction(357,10)),("0.1",Fraction(1,10)),
                ("1e-38",Fraction(1,10**38)),
                ("1"+"0"*240+".0e-240",Fraction(1)),
                ("0."+"0"*220+"1e221",Fraction(1)),
                ("0x1"+"0"*80+"p-320",Fraction(1))):
        ds.append((s,image(x)))
    for f in (0,1,(1<<35)-1,1<<35,(1<<36)-1):
        ds.append(("(double)%dUL"%f,image(Fraction(f))))
    # Arithmetic oracle is independent of literal oracle: operands
    # use exact target-representable hexadecimal values.
    edge=[(1<<61,129,False),((1<<61)+1,129,False),
          ((1<<62)-1,129,False),(1<<61,68,False),
          (1<<61,67,False),((1<<61)+1,67,False),
          (1<<61,129,True),((1<<61)+1,129,True),
          ((1<<62)-1,129,True)]
    pairs=[(a,b) for a in edge for b in edge]
    pairs += [tuple((rng.randrange(1<<61,1<<62),rng.randrange(65,192),
                    bool(rng.randrange(2))) for _ in range(2))
              for _ in range(100)]
    for a,b in pairs:
        x,y=(from_image(image(Fraction(-f if neg else f,1<<62)*
                            Fraction(2)**(e-128))) for f,e,neg in (a,b))
        sa,sb=hexf(*a),hexf(*b)
        for op,v in (("+",x+y),("-",x-y),("*",x*y),("/",x/y)):
            mode=("truncate" if cpu=="ki10" and op=="/" else
                  "even" if cpu in ("pdp6","ka10","base","pdp10") else "away")
            w=image(v,mode=mode)
            if w is not None: ds.append(("(%s)%s(%s)"%(sa,op,sb),w))
        for op,v in (("==",x==y),("<",x<y),(">",x>y)):
            ints.append(("(%s)%s(%s)"%(sa,op,sb),(int(v),)))
    # 27-bit single boundaries and double->single casts that would
    # otherwise suffer double rounding through IEEE or target D.
    for e in (-2,-1,0,1,67,129,190,255):
        for f in (1<<26,(1<<26)+1,(1<<27)-2):
            x=Fraction(f,1<<27)*Fraction(2)**(e-128)
            ulp=Fraction(2)**(e-155)
            for v in (x,x+ulp/2,x+ulp/2-Fraction(2)**-700,
                      x+ulp/2+Fraction(2)**-700):
                w=image(v,27)
                if w is not None:
                    fs.append((decimal(v)+"F",w))
                    fs.append(("-"+decimal(v)+"F",image(-v,27)))
            for q in (0,1,-1):
                v=x+ulp/2+q*Fraction(2)**(e-190)
                w=image(v,27)
                if w is not None:
                    fs.append(("(float)"+decimal(v),w))
    # Exact comparisons and integer conversion immediately below
    # a boundary that host binary64 would round up to.
    ints += [("(int)0x1.fffffffffffffffp0",(1,)),
             ("(int)-0x1.fffffffffffffffp0",((1<<36)-1,)),
             ("(_Bool)0x1p-120",(1,)),
             ("(_Bool)0.0",(0,)),
             ("0x1.000000000000001p0>1.0",(1,))]
    return ds,fs,ints

def extract(asm,label):
    # All array members are emitted as native words. No parsing of
    # compiler debug comments or implementation-internal representations.
    text=asm.split(label+":",1)[1]
    result=[]
    for line in text.splitlines()[1:]:
        line=line.strip().split(";",1)[0].strip()
        if not line: continue
        if not line.startswith(".word "): break
        val=line.split()[1]
        result.append(int(val,8 if val.startswith("0") and len(val)>1 else 10)
                      & ((1<<36)-1))
    return result

def main():
    tmp=pathlib.Path(os.environ.get("TMPDIR",str(pathlib.Path.home()/"tmp")))
    tmp.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="kcc-exact-fp-v62c.",dir=tmp) as path:
        root=pathlib.Path(path)
        for cpu in ("pdp6","ka10","ki10","ks10","base","pdp10"):
            arrays=make_cases(cpu)
            src=root/(cpu+".c")
            lines=[]
            for typ,name,cases in zip(("double","float","int"),("dvals","fvals","ivals"),arrays):
                lines.append(typ+" "+name+"[]={")
                lines.extend(s+"," for s,w in cases)
                lines.append("};")
            src.write_text("\n".join(lines)+"\n",encoding="ascii")
            for opt in ("-O","-n"):
                asm=root/(cpu+opt+".s")
                proc=subprocess.run([str(PREFIX/"bin/kcc"),"-Pgnu99","-S",
                    "-v=nostats","-m=gas","-x="+cpu,opt,"-o",str(asm),str(src)],
                    cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
                if proc.returncode:
                    raise RuntimeError(proc.stdout)
                text=asm.read_text()
                for name,cases in zip(("dvals","fvals","ivals"),arrays):
                    got=extract(text,name)
                    want=[x for _,w in cases for x in w]
                    if got!=want:
                        n=2 if name=="dvals" else 1
                        for i,(s,w) in enumerate(cases):
                            if tuple(got[n*i:n*i+n])!=w:
                                raise AssertionError((cpu,opt,name,i,s,w,got[n*i:n*i+n]))
                        raise AssertionError((cpu,opt,name,len(got),len(want)))
                print(cpu,opt,sum(map(len,arrays)),"exact constants passed",flush=True)

if __name__=="__main__":
    main()
