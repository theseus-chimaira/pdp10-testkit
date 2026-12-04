/* Scalar C reference for the v58 PDP-6 library benchmark. */
char *
strpbrk(const char *s, const char *p)
{
    const char *a;
    while (*s) {
        for (a = p; *a; ++a)
            if (*s == *a)
                return (char *)s;
        ++s;
    }
    return 0;
}
