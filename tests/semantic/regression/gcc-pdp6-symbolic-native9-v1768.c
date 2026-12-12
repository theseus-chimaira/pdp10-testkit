/* V142b lowering-level controls: the assembly caller supplies arbitrary
 * signed counts and inspects pointer bits without dereferencing them. */
extern unsigned char symbol_v1614[32];
unsigned char *probe_v1614(int unused, int n)
{
    (void)unused;
    return symbol_v1614+n;
}
unsigned char *offset_v1614(int unused, int n)
{
    (void)unused;
    return symbol_v1614+4+n;
}

/* Keep the original index live through the pointer construction. */
extern unsigned char *hold_v1768(unsigned char *,int);
unsigned char *probe_live_v1768(int unused,int n)
{
    (void)unused;
    return hold_v1768(symbol_v1614+n,n);
}
unsigned char *offset_live_v1768(int unused,int n)
{
    (void)unused;
    return hold_v1768(symbol_v1614+4+n,n);
}
