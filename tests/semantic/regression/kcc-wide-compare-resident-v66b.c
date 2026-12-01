/* Independent signed and unsigned comparison truth tables.
 * Exercise original K&R relational bodies and all six operators. */
#include "../../codegen/kcc-ported/dimode-compare-registers.c"
typedef long long S;
typedef unsigned long long U;
static volatile S a,b;
static volatile U c,d;
int sgt(S x,S y) { return x > y; }
int sge(S x,S y) { return x >= y; }
int seq(S x,S y) { return x == y; }
int sne(S x,S y) { return x != y; }
int ugt(U x,U y) { return x > y; }
int uge(U x,U y) { return x >= y; }
int ueq(U x,U y) { return x == y; }
int une(U x,U y) { return x != y; }
int main(void)
{
    a=(-1180591620717411303423LL-1LL); b=(-1180591620717411303423LL-1LL); c=(U)a; d=(U)b;
    if (slt(a,b)!=0 || sle(a,b)!=1 || sgt(a,b)!=0 || sge(a,b)!=1 || seq(a,b)!=1 || sne(a,b)!=0) return 1;
    if (ult(c,d)!=0 || ule(c,d)!=1 || ugt(c,d)!=0 || uge(c,d)!=1 || ueq(c,d)!=1 || une(c,d)!=0) return 2;
    a=(-1180591620717411303423LL-1LL); b=1180591620717411303423LL; c=(U)a; d=(U)b;
    if (slt(a,b)!=1 || sle(a,b)!=1 || sgt(a,b)!=0 || sge(a,b)!=0 || seq(a,b)!=0 || sne(a,b)!=1) return 1;
    if (ult(c,d)!=0 || ule(c,d)!=0 || ugt(c,d)!=1 || uge(c,d)!=1 || ueq(c,d)!=0 || une(c,d)!=1) return 2;
    a=-1LL; b=0LL; c=(U)a; d=(U)b;
    if (slt(a,b)!=1 || sle(a,b)!=1 || sgt(a,b)!=0 || sge(a,b)!=0 || seq(a,b)!=0 || sne(a,b)!=1) return 1;
    if (ult(c,d)!=0 || ule(c,d)!=0 || ugt(c,d)!=1 || uge(c,d)!=1 || ueq(c,d)!=0 || une(c,d)!=1) return 2;
    a=0LL; b=-1LL; c=(U)a; d=(U)b;
    if (slt(a,b)!=0 || sle(a,b)!=0 || sgt(a,b)!=1 || sge(a,b)!=1 || seq(a,b)!=0 || sne(a,b)!=1) return 1;
    if (ult(c,d)!=1 || ule(c,d)!=1 || ugt(c,d)!=0 || uge(c,d)!=0 || ueq(c,d)!=0 || une(c,d)!=1) return 2;
    a=(-1180591620717411303423LL-1LL); b=-1180591620717411303423LL; c=(U)a; d=(U)b;
    if (slt(a,b)!=1 || sle(a,b)!=1 || sgt(a,b)!=0 || sge(a,b)!=0 || seq(a,b)!=0 || sne(a,b)!=1) return 1;
    if (ult(c,d)!=1 || ule(c,d)!=1 || ugt(c,d)!=0 || uge(c,d)!=0 || ueq(c,d)!=0 || une(c,d)!=1) return 2;
    a=34359738367LL; b=34359738368LL; c=(U)a; d=(U)b;
    if (slt(a,b)!=1 || sle(a,b)!=1 || sgt(a,b)!=0 || sge(a,b)!=0 || seq(a,b)!=0 || sne(a,b)!=1) return 1;
    if (ult(c,d)!=1 || ule(c,d)!=1 || ugt(c,d)!=0 || uge(c,d)!=0 || ueq(c,d)!=0 || une(c,d)!=1) return 2;
    a=34359738368LL; b=34359738367LL; c=(U)a; d=(U)b;
    if (slt(a,b)!=0 || sle(a,b)!=0 || sgt(a,b)!=1 || sge(a,b)!=1 || seq(a,b)!=0 || sne(a,b)!=1) return 1;
    if (ult(c,d)!=0 || ule(c,d)!=0 || ugt(c,d)!=1 || uge(c,d)!=1 || ueq(c,d)!=0 || une(c,d)!=1) return 2;
    a=-34359738368LL; b=-34359738369LL; c=(U)a; d=(U)b;
    if (slt(a,b)!=0 || sle(a,b)!=0 || sgt(a,b)!=1 || sge(a,b)!=1 || seq(a,b)!=0 || sne(a,b)!=1) return 1;
    if (ult(c,d)!=0 || ule(c,d)!=0 || ugt(c,d)!=1 || uge(c,d)!=1 || ueq(c,d)!=0 || une(c,d)!=1) return 2;
    a=-1LL; b=-1LL; c=(U)a; d=(U)b;
    if (slt(a,b)!=0 || sle(a,b)!=1 || sgt(a,b)!=0 || sge(a,b)!=1 || seq(a,b)!=1 || sne(a,b)!=0) return 1;
    if (ult(c,d)!=0 || ule(c,d)!=1 || ugt(c,d)!=0 || uge(c,d)!=1 || ueq(c,d)!=1 || une(c,d)!=0) return 2;
    a=0LL; b=0LL; c=(U)a; d=(U)b;
    if (slt(a,b)!=0 || sle(a,b)!=1 || sgt(a,b)!=0 || sge(a,b)!=1 || seq(a,b)!=1 || sne(a,b)!=0) return 1;
    if (ult(c,d)!=0 || ule(c,d)!=1 || ugt(c,d)!=0 || uge(c,d)!=1 || ueq(c,d)!=1 || une(c,d)!=0) return 2;
    a=1LL; b=1LL; c=(U)a; d=(U)b;
    if (slt(a,b)!=0 || sle(a,b)!=1 || sgt(a,b)!=0 || sge(a,b)!=1 || seq(a,b)!=1 || sne(a,b)!=0) return 1;
    if (ult(c,d)!=0 || ule(c,d)!=1 || ugt(c,d)!=0 || uge(c,d)!=1 || ueq(c,d)!=1 || une(c,d)!=0) return 2;
    a=1180591620717411303423LL; b=1180591620717411303422LL; c=(U)a; d=(U)b;
    if (slt(a,b)!=0 || sle(a,b)!=0 || sgt(a,b)!=1 || sge(a,b)!=1 || seq(a,b)!=0 || sne(a,b)!=1) return 1;
    if (ult(c,d)!=0 || ule(c,d)!=0 || ugt(c,d)!=1 || uge(c,d)!=1 || ueq(c,d)!=0 || une(c,d)!=1) return 2;
    a=68719476736LL; b=68719476737LL; c=(U)a; d=(U)b;
    if (slt(a,b)!=1 || sle(a,b)!=1 || sgt(a,b)!=0 || sge(a,b)!=0 || seq(a,b)!=0 || sne(a,b)!=1) return 1;
    if (ult(c,d)!=1 || ule(c,d)!=1 || ugt(c,d)!=0 || uge(c,d)!=0 || ueq(c,d)!=0 || une(c,d)!=1) return 2;
    return 0;
}
