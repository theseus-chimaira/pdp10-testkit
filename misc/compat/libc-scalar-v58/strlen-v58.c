/* Scalar C reference for the v58 PDP-6 library benchmark. */
unsigned int
strlen(const char *s)
{
    unsigned int n = 0;
    while (*s++)
        ++n;
    return n;
}
