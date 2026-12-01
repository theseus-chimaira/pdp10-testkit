#include "../../codegen/kcc-ported/cheap-optimizer-1-6.c"
/* Test both outcomes and all arithmetic/constant store results. */
int main(void)
{
    int x, i;
    for(i=-32;i<32;i++) {
        x=i;
        if(addarg(&x,7)!=i+7 || andarg(&x,7)!=(i&7) ||
           addone(&x)!=i+1 || complement(&x)!=~i || twice(&x)!=i+i)
            return 1;
        if(bitzero(i)!=((i&0777)==0)) return 2;
        if(bithigh(i)!=((i&0777000000000L)!=0)) return 3;
        if(storezero(&x)!=0 || x!=0) return 4;
        if(storeones(&x)!=-1 || x!=-1) return 5;
        if(bithigh(i*01000000L)!=((i*01000000L&0777000000000L)!=0))
            return 6;
    }
    return 0;
}
