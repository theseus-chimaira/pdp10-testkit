/* Actual callee-save transfer encodings: AC0 BLT control, AC17 index.
 * Measure each instruction at IT0 boundaries. Independently check the
 * setup result, copied data, stack pointer and adjacent AC/core words. */
#define threadmain price_control_threadmain
#include "test-aap-price-control-v1.c"
#undef threadmain

static const unsigned int bases[] = {020,077,0377,01777,07777,037770};
static const unsigned int offsets[] = {0,0777777,0777771,0777400};
static const unsigned int counts[] = {0,0777700};

static word value(unsigned int ac)
{
    return (0123456701234ULL ^ ((word)ac * 010101010101ULL)) & FW;
}

int threadmain(int argc,char **argv)
{
    unsigned int b,o,h,start,n,save,i,key,src,dst,end,y,x;
    word sp,control;
    (void)argc;(void)argv;debugfp=stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    key=0;
    for(b=0;b<sizeof bases/sizeof bases[0];++b)
      for(o=0;o<sizeof offsets/sizeof offsets[0];++o)
        for(h=0;h<sizeof counts/sizeof counts[0];++h)
          for(start=010;start<=016;++start)
            for(n=1;n<=017-start;++n)
              for(save=0;save<=1;++save,++key) {
                sp=((word)counts[h]<<18)|((bases[b]-offsets[o])&RT);
                src=save?start:bases[b];dst=save?bases[b]:start;
                end=dst+n-1;control=((word)src<<18)|dst;
                /* MOVEI 0,destination; HRLI 0,source. */
                cell(017,sp,sp,FW);cell(0,0,dst,FW);
                probe("setup-movei",0201,0,save?017:0,0,
                      save?offsets[o]:dst,ENTRY+1,key);
                cell(017,sp,sp,FW);cell(0,dst,control,FW);
                probe("setup-hrli",0505,0,save?0:017,0,
                      save?src:offsets[o],ENTRY+1,key);
                /* BLT 0,end. Source and destination are disjoint. */
                cell(017,sp,sp,FW);cell(0,control,0,0);
                for(i=0;i<n;++i) {
                    cell(src+i,value(start+i),value(start+i),FW);
                    cell(dst+i,0,value(start+i),FW);
                }
                if(bases[b]>020) cell(bases[b]-1,012345,012345,FW);
                cell(bases[b]+n,076543,076543,FW);
                cell(start-1,023456,023456,FW);
                if(start+n<017) cell(start+n,034567,034567,FW);
                x=save?017:0;y=save?(offsets[o]+n-1)&RT:end;
                probe(save?"save-blt":"restore-blt",0251,0,x,0,y,ENTRY+1,key);
                /* Independent scalar alternative, one instruction per word. */
                for(i=0;i<n;++i) {
                    cell(017,sp,sp,FW);
                    cell(src+i,value(start+i),value(start+i),FW);
                    cell(dst+i,0,value(start+i),FW);
                    probe(save?"save-scalar":"restore-scalar",save?0202:0200,
                          start+i,017,0,(offsets[o]+i)&RT,ENTRY+1,8*key+i);
                }
              }
    return 0;
}
