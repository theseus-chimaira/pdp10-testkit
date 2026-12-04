/* Scalar C reference for the v58 PDP-6 library benchmark. */
int
strncmp(const char *a, const char *b, unsigned int n)
{
    unsigned int x, y;
    while (n--) {
        x = (unsigned char)*a++;
        y = (unsigned char)*b++;
        if (x != y)
            return (int)x - (int)y;
        if (!x)
            break;
    }
    return 0;
}
