/* Exercise aligned word operands and ordinary rounded SF operations.
 * Use volatile inputs and separate calls to prevent constant folding.
 * Expected floating values are exact in the target format. */
volatile int __test_exit, fail_id;
static volatile unsigned words[] = {7U, 13U, 0U, 0777777777777U};
static volatile float values[] = {2.0f, -4.0f, 0.5f, 8.0f};
static volatile unsigned word_sink;
static volatile float float_sink;

static unsigned __attribute__((noinline)) word_ops(unsigned a, unsigned i)
{
    unsigned v = words[i];
    return ((a + v) ^ (a - v)) + a * v;
}

static unsigned __attribute__((noinline)) word_direct(unsigned a)
{
    return a + words[0] - words[1];
}

static float __attribute__((noinline)) float_ops(float a, unsigned i)
{
    float b = values[i];
    return (a + b) * b - a / b;
}

static float __attribute__((noinline)) float_direct(float a)
{
    return (a + values[0]) * values[2] - values[1];
}

int main(void)
{
    fail_id = 0;
    word_sink = word_ops(3U, 0U);
    if (word_sink != 013U) { fail_id = 1; return 1; }
    word_sink = word_ops(5U, 1U);
    if (word_sink != 053U) { fail_id = 2; return 1; }
    word_sink = word_ops(9U, 2U);
    if (word_sink != 0U) { fail_id = 3; return 1; }
    word_sink = word_direct(17U);
    if (word_sink != 11U) { fail_id = 4; return 1; }
    float_sink = float_ops(4.0f, 0U);
    if (float_sink != 10.0f) { fail_id = 5; return 1; }
    float_sink = float_ops(8.0f, 1U);
    if (float_sink != -14.0f) { fail_id = 6; return 1; }
    float_sink = float_ops(2.0f, 2U);
    if (float_sink != -2.75f) { fail_id = 7; return 1; }
    float_sink = float_direct(6.0f);
    if (float_sink != 8.0f) { fail_id = 8; return 1; }
    return 0;
}
