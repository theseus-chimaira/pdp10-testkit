/* A late static _exit keeps prior references local. Noreturn proof
 * must not remove alternate entry labels or calls to returning locals. */
extern void exit(int);
extern void unreachable_v65v(void);
static volatile int selector;
static volatile int count;

static void abort(void)
{
    ++count;
}

static void marked(void) __attribute__((noreturn));
static void marked(void)
{
    exit(4);
}

static void check(void)
{
    if (selector) goto resumed;
    marked();
resumed:
    ++count;
}

static void attr_check(void)
{
    marked();
    unreachable_v65v();
}

static void local_exit(void)
{
    _exit(0);
    unreachable_v65v();
}

static void _exit(int status)
{
    exit(status);
}

#ifndef __OPTIMIZE__
void unreachable_v65v(void)
{
    exit(5);
}
#endif

int main(void)
{
    void (*fn)(void) = abort;
    selector = 1;
    abort();
    fn();
    check();
    if (selector == 2)
        attr_check();
    if (count != 3)
        return 2;
    local_exit();
    return 3;
}
