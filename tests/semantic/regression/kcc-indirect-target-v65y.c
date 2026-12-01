/* Indirect calls: preserved target, byte-pointer scratch expansion,
 * outgoing stack arguments, and effectful/complex designators. */
typedef int (*callback)(char *, int, int, int, int);
static volatile int effects;
static char bytes[8];

static int target(char *p, int a, int b, int c, int d)
{
    return *p + a + 3*b + 5*c + 7*d;
}

static int value(int x)
{
    ++effects;
    return x;
}

static callback get_target(void)
{
    ++effects;
    return target;
}

static int pure_call(callback fn, char *p, int i)
{
    return fn(p+i, 2, 3, 4, 5) + p[0];
}

static int nested_call(callback fn, char *p, int i)
{
    return fn(p+i, value(2), 3, 4, 5) + p[0];
}

static int volatile_call(callback volatile fn, char *p)
{
    return fn(p+2, 2, 3, 4, 5);
}

static int complex_call(char *p)
{
    return get_target()(p+2, 2, 3, 4, value(5));
}

int main(void)
{
    bytes[0] = 11;
    bytes[2] = 17;
    effects = 0;
    if (pure_call(target, bytes, 2) != 94 || effects)
        return 1;
    if (nested_call(target, bytes, 2) != 94 || effects != 1)
        return 2;
    if (volatile_call(target, bytes) != 83 || effects != 1)
        return 3;
    if (complex_call(bytes) != 83 || effects != 3)
        return 4;
    return 0;
}
