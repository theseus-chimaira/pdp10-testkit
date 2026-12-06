/* Direct ordinary word operations at relocated effective addresses.
 * Independent result oracle, including physical operand/AC aliases.
 * Relocation is already resolved by the host witness generator. */
#define PRICE_OPERANDS_NO_MAIN
#include "test-aap-price-operands-v1.c"
#undef PRICE_OPERANDS_NO_MAIN

int threadmain(int argc, char **argv)
{
    unsigned int key,op,ac,ea;
    unsigned long long av,bv;
    word a,b,r;
    int got,store_ac,store_e;
    (void)argc;(void)argv;debugfp=stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    while ((got=scanf("%u %o %u %o %llo %llo",&key,&op,&ac,&ea,&av,&bv))==6) {
        a=av;b=bv;
        assert(ac<16&&ea<040000&&ea!=ENTRY&&ea!=ENTRY+1);
        assert(a<=FW&&b<=FW&&(ac!=ea||a==b));
        store_ac=1;store_e=0;
        switch(op) {
        case 0200:r=b;break;
        case 0202:r=a;store_ac=0;store_e=1;break;
        case 0270:r=a+b;break;
        case 0274:r=a-b;break;
        case 0402:r=0;store_ac=0;store_e=1;break;
        case 0403:r=0;store_e=1;break;
        case 0404:r=a&b;break;
        default:abort();
        }
        r&=FW;
        cell(ac,a,(store_ac||(store_e&&ea==ac))?r:a,FW);
        if(ea!=ac)cell(ea,b,store_e?r:b,FW);
        probe("relocation-v216",op,ac,0,0,ea,ENTRY+1,key);
    }
    return got!=EOF||ferror(stdin);
}
