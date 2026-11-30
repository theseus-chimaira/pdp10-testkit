/* Independent assembly caller and deliberately destructive ABI hooks. */
struct four { int a,b,c,d; };
unsigned long fn_entered, fn_exited, site_entered, site_exited;
int entered, exited;
extern struct four caller(void);
extern void caller_return(void);
struct four target(int a,int b,int c,int d)
{
    struct four q;
    q.a=a; q.b=b; q.c=c; q.d=d;
    return q;
}
int main(void) __attribute__((no_instrument_function));
int main(void)
{
    struct four q=caller();
    unsigned long pc=((unsigned long)caller_return & 0777777UL) |
        (01100UL << 18);
    if (q.a!=17 || q.b!=-23 || q.c!=37 || q.d!=-47) return 1;
    if (entered!=1 || exited!=1) return 2;
    if (fn_entered!=(unsigned long)target ||
        fn_exited!=(unsigned long)target) return 3;
    if (site_entered!=pc || site_exited!=pc) return 4;
    return 0;
}
