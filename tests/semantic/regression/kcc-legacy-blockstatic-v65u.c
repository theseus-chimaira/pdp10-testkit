/* GNU legacy block-static function declarations have external linkage.
 * The expired void(void) declarations do not consume the return value
 * of the later parameterless implicit-int definition. */
static volatile int calls;

static void first(void)
{
    static void target(void);
    target();
}

static void second(void)
{
    static void target(void);
    void (*fn)(void) = target;
    fn();
}

target()
{
    ++calls;
    return 17;
}

int main(void)
{
    first();
    second();
    if (calls != 2)
        return 1;
    if (target() != 17 || calls != 3)
        return 2;
    return 0;
}
