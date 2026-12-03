/* Direct calls to the remaining useful generic libgcc entry points. */
extern int __gcc_bcmp(const unsigned char *, const unsigned char *,
                      unsigned long);
extern void __clear_cache(char *, char *);

static unsigned char a[9] = {0, 1, 0377, 0400, 0777, 4, 5, 6, 7};
static unsigned char b[9] = {0, 1, 0377, 0400, 0777, 4, 5, 6, 7};

int main(void)
{
    unsigned i;
    for (i = 0; i < sizeof a; ++i) {
        if (__gcc_bcmp(a+i, b+i, sizeof a-i) != 0)
            return 1;
    }
    b[4] = 0;
    if (__gcc_bcmp(a, b, 4) != 0
        || __gcc_bcmp(a, b, 5) <= 0
        || __gcc_bcmp(b, a, 5) >= 0
        || __gcc_bcmp(a+3, b+3, 2) <= 0
        || __gcc_bcmp(a+4, b+4, 0) != 0)
        return 2;
    __clear_cache((char *)a, (char *)(a+sizeof a));
    if (a[4] != 0777 || b[4] != 0)
        return 3;
    return 0;
}
