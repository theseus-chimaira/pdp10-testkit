/* Type 166 valid byte width and position domain, with independent
 * pointer increment and deposit/load oracles. All widths 1..36 and
 * valid positions, AC/core pointer and data, four fixed outer and
 * four fixed inner address classes. IBP does not access the inner
 * address, so omit redundant inner-address and data combinations.
 * Pointer-address wrap, zero-width and overlong bytes are not tested.
 */
#define PRICE_OPERANDS_NO_MAIN
#include "test-aap-price-operands-v1.c"
#undef PRICE_OPERANDS_NO_MAIN

static void all_bytes(void)
{
    unsigned int s,p,f,g,outer,inner,op,inc,roll,pos,ptr,addr,y,x;
    unsigned int key,slot;
    word mask,old,bp,next,result,deposit;
    for (s=1;s<=36;++s) {
        mask=((word)1<<s)-1;
        for (op=0133;op<=0137;++op) {
            inc=op<=0134 || op==0136;
            for (p=0;p<=(inc?36:36-s);++p)
                for (f=0;f<2;++f)
                    for (g=0;g<2;++g)
                        for (outer=0;outer<4;++outer)
                            for (inner=0;inner<4;++inner) {
                                /* IBP changes the pointer itself, not
                                 * its referenced operand. */
                                if (op==0133 && (g || inner)) continue;
                                ptr=f?DATA:3; addr=g?BYTECORE:010;
                                roll=inc&&p<s;
                                pos=inc?(roll?36-s:p-s):p;
                                y=addr; x=0;
                                if (inner&2) y=INPTR;
                                if (inner&1) { x=6; --y; }
                                bp=((word)p<<30)|((word)s<<24)|
                                   ((word)(inner>>1)<<22)|((word)x<<18)|y;
                                next=inc?((bp&(((word)1<<30)-1))+
                                      roll+((word)pos<<30)):bp;
                                if (x) cell(x,1,1,FW);
                                if (inner&2) {
                                    slot=INPTR+roll;
                                    cell(slot,addr+roll,addr+roll,FW);
                                }
                                addr+=roll;
                                old=0123456701234;
                                deposit=mask^1;
                                result=(op==0136||op==0137)?
                                       (old&~(mask<<pos))|(deposit<<pos):old;
                                cell(ptr,bp,next,FW);
                                if (op!=0133) {
                                    cell(addr,old,result,FW);
                                    if (op==0134||op==0135)
                                        cell(1,0,(old>>pos)&mask,FW);
                                    else cell(1,deposit,deposit,FW);
                                }
                                key=((((s*64+p)*2+f)*2+g)*4+inner);
                                addressed("byte-address",op,op==0133?0:1,
                                          ptr,outer,key);
                            }
        }
    }
}

int threadmain(int argc,char **argv)
{
    (void)argc;(void)argv;debugfp=stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    all_bytes();
    return 0;
}
