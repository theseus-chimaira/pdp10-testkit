/* Sequential effective addresses are not parallel effective addresses. */
volatile unsigned fail_id;
unsigned a[8];
volatile unsigned va[8];
#define NI __attribute__((noinline))
unsigned NI changing_index(unsigned i) {
    unsigned t=i;
    i=a[i];
    a[i]=t;
    return i;
}
unsigned NI changing_volatile_index(unsigned i) {
    unsigned t=i;
    i=va[i];
    va[i]=t;
    return i;
}
unsigned NI stable_index(unsigned i) {
    unsigned t=a[i];
    a[i]=i;
    i=t;
    return i;
}
unsigned NI stable_address(unsigned *p,unsigned v) {
    unsigned t=v;
    v=*p;
    *p=t;
    return v;
}
unsigned NI clear_volatile_return(volatile unsigned *p) {
    *p=0;
    return 0;
}
unsigned NI live_temporary(unsigned *p,unsigned v) {
    unsigned t=v;
    v=*p;
    *p=t;
    return v+t;
}
unsigned NI clear_return(unsigned *p) {
    *p=0;
    return 0;
}
#ifndef CASE
#define CASE 0
#endif
int main(void) {
    unsigned r;
#if CASE == 0 || CASE == 1
    a[1]=3; a[3]=7; a[0]=6;
    fail_id=1; r=changing_index(1);
    if(r!=3 || a[1]!=3 || a[3]!=1 || a[0]!=6) return 1;
#endif
#if CASE == 0 || CASE == 2
    va[1]=3; va[3]=7; va[0]=6;
    fail_id=2; r=changing_volatile_index(1);
    if(r!=3 || va[1]!=3 || va[3]!=1 || va[0]!=6) return 1;
#endif
#if CASE == 0
    a[1]=3; a[3]=7;
    fail_id=3; r=stable_index(1);
    if(r!=3 || a[1]!=1 || a[3]!=7) return 1;
    fail_id=4; r=stable_address(a+3,5);
    if(r!=7 || a[3]!=5) return 1;
    fail_id=5; r=clear_return(a+3);
    if(r!=0 || a[3]!=0 || a[1]!=1) return 1;
#endif
#if CASE == 0
    va[3]=0777777777777U; va[2]=6;
    fail_id=6; r=clear_volatile_return(va+3);
    if(r!=0 || va[3]!=0 || va[2]!=6) return 1;
    a[4]=0123456701234U;
    fail_id=7; r=live_temporary(a+4,0123);
    if(r!=0123456701357U || a[4]!=0123) return 1;
    a[1]=1; a[3]=7;
    fail_id=8; r=changing_index(1);
    if(r!=1 || a[1]!=1 || a[3]!=7) return 1;
    a[7]=0; a[0]=6;
    fail_id=9; r=changing_index(7);
    if(r!=0 || a[7]!=0 || a[0]!=7) return 1;
#endif
    fail_id=0; return 0;
}
