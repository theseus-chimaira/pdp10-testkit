/* Exercise the zero-trip path and repeated signed/unsigned division
   in top-tested loops.  The loop header must not lose either path
   when a target declines to duplicate the expensive divide. */
extern void abort(void);

static volatile int input = 100;
int width, height;
unsigned int uwidth, uheight;

void __attribute__((noinline))
scale_signed(int ratio)
{
    while (width / height > ratio)
        height += height;
}

void __attribute__((noinline))
scale_unsigned(unsigned int ratio)
{
    while (uwidth / uheight > ratio)
        uheight += uheight;
}

int
main(void)
{
    width = input;
    height = 1;
    scale_signed(3);
    if (height != 32)
        abort();
    scale_signed(3);
    if (height != 32)
        abort();
    width = -input;
    height = 5;
    scale_signed(3);
    if (height != 5)
        abort();
    uwidth = input;
    uheight = 1;
    scale_unsigned(4);
    if (uheight != 32)
        abort();
    scale_unsigned(4);
    if (uheight != 32)
        abort();
    return 0;
}
