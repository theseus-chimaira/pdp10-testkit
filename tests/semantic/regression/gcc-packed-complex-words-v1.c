/* Packed SCmode storage contains two independent native SF words.
 * Check every incoming byte position, raw DEC floating encodings,
 * overlapping physical words, and both direct and indirect access.
 * The GNU complex extension is required to exercise this compiler bug. */
typedef __complex__ float cf;

struct record {
    unsigned char lead;
    cf value;
    unsigned char tail[2];
} __attribute__((packed));

static struct record records[4];
static volatile struct record direct;
static volatile float one = 1.0F, two = 2.0F, four = 4.0F;
volatile unsigned int fail_id;

#define CHECK(n, c) do { fail_id = (n); if (!(c)) return (n); } while (0)

static __attribute__((noinline)) void
store(volatile struct record *p, float real, float imag)
{
    cf z;
    __real__ z = real;
    __imag__ z = imag;
    p->value = z;
}

static __attribute__((noinline)) int
matches(const volatile struct record *p, float real, float imag)
{
    cf z = p->value;
    return __real__ z == real && __imag__ z == imag;
}

/* Independent physical-word oracle, using the four 9-bit C bytes. */
static __attribute__((noinline)) unsigned long
raw_word(const unsigned char *p)
{
    return ((unsigned long)p[0] << 27)
         | ((unsigned long)p[1] << 18)
         | ((unsigned long)p[2] << 9) | p[3];
}

int main(void)
{
    unsigned int i;
    cf z;
    struct record local;
    unsigned char *raw = (unsigned char *)records;

    CHECK(1, sizeof(struct record) == 11);
    for (i = 0; i < 4; ++i) {
        records[i].lead = 0100 + i;
        records[i].tail[0] = 0200 + i;
        records[i].tail[1] = 0300 + i;
        store(&records[i], one, two);
    }
    for (i = 0; i < 4; ++i) {
        CHECK(2, matches(&records[i], one, two));
        CHECK(3, raw_word(raw + 11*i + 1) == 0201400000000UL);
        CHECK(4, raw_word(raw + 11*i + 5) == 0202400000000UL);
        CHECK(5, raw[11*i] == 0100 + i && raw[11*i+9] == 0200 + i
                 && raw[11*i+10] == 0300 + i);
    }
    /* Direct dynamic member access and packed-to-packed assignment. */
    __real__ z = four;
    __imag__ z = one;
    for (i = 0; i < 4; ++i) {
        records[i].value = z;
        CHECK(6, __real__ records[i].value == four);
        CHECK(7, __imag__ records[i].value == one);
    }
    records[0].value = records[3].value;
    CHECK(8, matches(&records[0], four, one));
    CHECK(9, raw_word(raw + 1) == 0203400000000UL);
    CHECK(10, raw_word(raw + 5) == 0201400000000UL);
    for (i = 0; i < 4; ++i)
        CHECK(11, raw[11*i] == 0100 + i && raw[11*i+9] == 0200 + i
                  && raw[11*i+10] == 0300 + i);

    local.lead = 077;
    local.tail[0] = 0123;
    local.tail[1] = 0456;
    local.value = z;
    CHECK(12, matches(&local, four, one));
    CHECK(13, local.lead == 077 && local.tail[0] == 0123
              && local.tail[1] == 0456);
    direct.lead = 0111;
    direct.tail[0] = 0222;
    direct.tail[1] = 0333;
    direct.value = z;
    CHECK(14, __real__ direct.value == four && __imag__ direct.value == one);
    CHECK(15, direct.lead == 0111 && direct.tail[0] == 0222
              && direct.tail[1] == 0333);

    /* A component lvalue denotes only its own physical word. */
    for (i = 0; i < 4; ++i) {
        volatile struct record *p = &records[i];
        CHECK(16, (__real__ p->value = two) == two);
        CHECK(17, __imag__ p->value == one);
        CHECK(18, (__imag__ records[i].value = four) == four);
        CHECK(19, matches(p, two, four));
        CHECK(20, raw_word(raw + 11*i + 1) == 0202400000000UL);
        CHECK(21, raw_word(raw + 11*i + 5) == 0203400000000UL);
        CHECK(22, raw[11*i] == 0100 + i && raw[11*i+9] == 0200 + i
                  && raw[11*i+10] == 0300 + i);
    }
    __imag__ direct.value = two;
    CHECK(23, __real__ direct.value == four && __imag__ direct.value == two);
    __real__ local.value = one;
    CHECK(24, matches(&local, one, one));
    CHECK(25, local.lead == 077 && local.tail[0] == 0123
              && local.tail[1] == 0456);
    {
        struct record initialized = { 0123, z, { 0456, 0670 } };
        CHECK(26, matches(&initialized, four, one));
        CHECK(27, initialized.lead == 0123 && initialized.tail[0] == 0456
                  && initialized.tail[1] == 0670);
    }
    fail_id = 0;
    return 0;
}
