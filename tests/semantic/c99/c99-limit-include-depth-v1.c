/* 15 nested include files and correct return to every parent. */
#include <c99-limit-includes-v1/01.h>
#if DEPTH_01!=1 || DEPTH_02!=2 || DEPTH_03!=3 || DEPTH_04!=4 || DEPTH_05!=5 || DEPTH_06!=6 || DEPTH_07!=7 || DEPTH_08!=8 || DEPTH_09!=9 || DEPTH_10!=10 || DEPTH_11!=11 || DEPTH_12!=12 || DEPTH_13!=13 || DEPTH_14!=14 || DEPTH_15!=15
#error include context lost
#endif
int main(void){return DEPTH_01+DEPTH_15!=16;}
