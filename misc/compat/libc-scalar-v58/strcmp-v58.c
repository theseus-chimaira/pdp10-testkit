/* Scalar C reference for the v58 PDP-6 library benchmark. */
int
strcmp(const char *a, const char *b)
{
    unsigned int x, y;
    do {
        x = (unsigned char)*a++;
        y = (unsigned char)*b++;
        if (x != y)
            return (int)x - (int)y;
    } while (x);
    return 0;
}
