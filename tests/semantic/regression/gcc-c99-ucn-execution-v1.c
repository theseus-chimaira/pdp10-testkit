/* codegen-gcc-extra: "-std=c99" "-pedantic-errors" "-ffreestanding" */
#define STR(x) #x
#define CAT(a,b) a##b
#define \u03b1 7
#if !defined(\U000003B1) || \U000003B1 != 7
#error macro key
#endif
static int f\u0100\u03b2(void)
{
    const char *p=__func__;
    return p[0]=='f' && p[1]==256 && p[2]=='?' && p[3]==0;
}
static int n??/u03b3=3;
int main(void)
{
    int CAT(a,\u03b4)=4;
    int x\u03\
b5=5;
    const char *p=STR(\U000003B2);
    return !f\U00000100\U000003B2() || p[0]!='?' || p[1] ||
        n\U000003B3!=3 || a\U000003B4!=4 || x\U000003B5!=5;
}
