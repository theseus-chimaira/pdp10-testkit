/* codegen-gcc-extra: "-std=c99" "-pedantic-errors" "-ffreestanding" */
typedef _Bool B;
struct bits {
    unsigned int left:5;
    B value:1;
    unsigned int right:5;
    B :0;
    B other:1;
};
static volatile struct bits bits = {17, -8, 23, 0};
static volatile int x=256;
int main(void)
{
    if (bits.left!=17 || bits.value!=1 || bits.right!=23 || bits.other)
        return 1;
    bits.value=0;
    bits.other=x;
    if (bits.value || !bits.other || bits.left!=17 || bits.right!=23)
        return 2;
    bits.value=x;
    bits.other^=1;
    if (!bits.value || bits.other || bits.left!=17 || bits.right!=23)
        return 3;
    return 0;
}
