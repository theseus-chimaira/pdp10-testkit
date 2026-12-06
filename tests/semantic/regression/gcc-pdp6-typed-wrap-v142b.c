/* Typed byte-pointer adjustment functions for an independent assembly
   caller. The caller supplies synthetic canonical local pointer words;
   wrap controls are not claims about defined out-of-object C arithmetic.
   No synthetic pointer is dereferenced. Ordinary C tests are separate. */
typedef unsigned u6 __attribute__((size(6)));
typedef unsigned u7 __attribute__((size(7)));
typedef unsigned u8 __attribute__((size(8)));
typedef unsigned u16 __attribute__((size(16)));
typedef unsigned u32 __attribute__((size(32)));
#define PROBE(N,T,K) \
    T *dyn##N(T *p,int n){return p+n;} \
    T *pos##N(T *p){return p+1;} \
    T *neg##N(T *p){return p-1;} \
    T *word##N(T *p){return p+K;} \
    T *largepos##N(T *p){return p+K*131071;} \
    T *largeneg##N(T *p){return p-K*131072;} \
    T *largewrap##N(T *p){return p+K*262143;}
PROBE(6,u6,6)
PROBE(7,u7,5)
PROBE(8,u8,4)
PROBE(9,unsigned char,4)
PROBE(18,unsigned short,2)
PROBE(16,u16,2)
PROBE(32,u32,1)
