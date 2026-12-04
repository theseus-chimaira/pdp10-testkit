/* Scalar C reference for the v58 PDP-6 library benchmark. */
unsigned int
strspn(const char *s, const char *p)
{
    const char *a;
    unsigned int n = 0;
    while (*s) {
        for (a = p; *a; ++a)
            if (*s == *a)
                break;
        if (!*a)
            break;
        ++s;
        ++n;
    }
    return n;
}
