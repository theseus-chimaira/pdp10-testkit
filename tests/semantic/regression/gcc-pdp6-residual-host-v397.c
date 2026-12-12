/* A normal function supplies an initialized compiler context for the
   private RTL matcher probe. Its emitted assembly must not be changed. */
unsigned probe(unsigned x)
{
    return x + 17U;
}
