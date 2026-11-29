/* Local PUSHJ return words contain flags, not a C pointer selector.
 * The assembly callers know the exact return PC independently of GCC.
 * Both current and previous frame probes must produce the label pointer
 * representation used by the local GNU computed-goto implementation. */
extern void abort(void);
volatile unsigned fail_id;
static volatile unsigned side_v60o;

void *ret0_v60o(void) __attribute__((noinline));
void *ret0_v60o(void)
{
    side_v60o++;
    return __builtin_return_address(0);
}

static void *inner_v60o(volatile char *) __attribute__((noinline));
static void *inner_v60o(volatile char *p)
{
    side_v60o += *p;
    return __builtin_return_address(1);
}

void *ret1_v60o(void) __attribute__((noinline));
void *ret1_v60o(void)
{
    volatile char *p = (volatile char *)__builtin_alloca(4);
    p[0] = 2;
    return inner_v60o(p);
}

extern void check0_v60o(void);
extern void check1_v60o(void);


int main(void)
{
    fail_id = 1;
    check0_v60o();
    fail_id = 2;
    check1_v60o();
    fail_id = 3;
    if (side_v60o != 3) abort();
    fail_id = 0;
    return 0;
}
