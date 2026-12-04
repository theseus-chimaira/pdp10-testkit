/* Scalar C reference for the v58 PDP-6 library benchmark. */
char *
strstr(const char *s, const char *p)
{
    const char *a, *b;
    if (!*p)
        return (char *)s;
    while (*s) {
        a = s;
        b = p;
        while (*b && *a && *a == *b) {
            ++a;
            ++b;
        }
        if (!*b)
            return (char *)s;
        ++s;
    }
    return 0;
}
