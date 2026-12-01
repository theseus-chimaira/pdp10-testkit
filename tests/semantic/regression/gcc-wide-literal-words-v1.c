/* Native 36-bit wchar_t: compare independent word values, not another
   literal parsed by the same lexer.  Include runtime copies, static
   storage, designated overwrites, exact bounds and zero padding. */
#include <stddef.h>

typedef unsigned long W;
#define NOINLINE __attribute__((noinline))

static wchar_t a[] = L"\x1\x100\x200\x10000\x1000000\x100000000"
                     L"\x800000000\xfffffffff";
static wchar_t b[] = "\x1ff" L"\x123456789" "\0b" L"\x800000001";
static wchar_t c[2] = L"\x123456789\xfffffffff";
static wchar_t d[8] = L"\xfffffffff";
static wchar_t e[] = L"" "" L"";
static wchar_t f[] = L"\u03a9\U0001f600";
static struct { wchar_t text[6]; } g = {
    .text = L"\xfffffffff\x123456789", .text[4] = 0177
};
static struct record {
    W before;
    wchar_t text[5];
    W after;
} h = {0123456, L"\x800000001" "\x1ff", 0654321};
static const W expected_a[] = {
    1UL, 0400UL, 01000UL, 0200000UL, 0100000000UL,
    040000000000UL, 0400000000000UL, 0777777777777UL, 0UL
};
static const W expected_b[] = {
    0777UL, 0x123456789UL, 0UL, 0142UL, 0400000000001UL, 0UL
};
static volatile unsigned index_v1;
volatile unsigned fail_id;

static int NOINLINE equal(const wchar_t *s, const W *v, unsigned n)
{
    unsigned i;
    for (i = 0; i < n; ++i)
        if ((W)s[i] != v[i])
            return 0;
    return 1;
}

static int NOINLINE local(unsigned v)
{
    wchar_t small[2] = L"x";
    wchar_t large[7] = L"x";
    wchar_t exact[1] = L"x";
    wchar_t full[4] = L"\xfffffffff\x800000001";
    struct record r = {v, "\x1ff" L"\x123456789", v+1};
    struct { wchar_t text[5]; } override = {
        .text = L"\xfffffffff\x123456789", .text[1] = 7, .text[3] = 9
    };
    unsigned i;
    if (small[0] != 0170 || small[1] || exact[0] != 0170)
        return 1;
    if (large[0] != 0170)
        return 2;
    for (i = 1; i < 7; ++i)
        if (large[i])
            return 3;
    if ((W)full[0] != 0777777777777UL ||
        (W)full[1] != 0400000000001UL || full[2] || full[3])
        return 4;
    if (r.before != v || r.after != v+1 || r.text[0] != 0777 ||
        (W)r.text[1] != 0x123456789UL ||
        r.text[2] || r.text[3] || r.text[4])
        return 5;
    if ((W)override.text[0] != 0777777777777UL || override.text[1] != 7 ||
        override.text[2] || override.text[3] != 9 || override.text[4])
        return 6;
    return 0;
}

int main(void)
{
    unsigned i;
    const wchar_t *p = L"\x100000000\xfffffffff";
    wchar_t (*whole)[3] = &L"\x800000000\x123456789";
    wchar_t neg = L'\xfffffffff';
    fail_id = 1;
    if (sizeof a != 9*sizeof(wchar_t) || !equal(a,expected_a,9))
        return 1;
    fail_id = 2;
    if (sizeof b != 6*sizeof(wchar_t) || !equal(b,expected_b,6))
        return 2;
    fail_id = 3;
    if ((W)c[0] != 0x123456789UL || (W)c[1] != 0777777777777UL ||
        sizeof e != sizeof(wchar_t) || e[0])
        return 3;
    fail_id = 4;
    if ((W)d[0] != 0777777777777UL)
        return 4;
    for (i = 1; i < 8; ++i)
        if (d[i])
            return 4;
    fail_id = 5;
    if (f[0] != 0x3a9 || f[1] != 0x1f600 || f[2] ||
        L'\u03a9' != 0x3a9 || L'\U0001f600' != 0x1f600)
        return 5;
    fail_id = 6;
    if ((W)g.text[0] != 0777777777777UL || (W)g.text[1] != 0x123456789UL ||
        g.text[2] || g.text[3] || g.text[4] != 0177 || g.text[5])
        return 6;
    fail_id = 7;
    if (h.before != 0123456 || h.after != 0654321 ||
        (W)h.text[0] != 0400000000001UL || h.text[1] != 0777 ||
        h.text[2] || h.text[3] || h.text[4])
        return 7;
    fail_id = 8;
    if ((W)L'\x100000000' != 040000000000UL ||
        (W)L'\x800000000' != 0400000000000UL ||
        (W)L'\xfffffffff' != 0777777777777UL ||
        neg != -1 || L'\x800000000' >= 0)
        return 8;
    fail_id = 9;
    index_v1 = 1;
    if ((W)p[0] != 040000000000UL ||
        (W)p[index_v1] != 0777777777777UL || p[2] ||
        (W)(*whole)[0] != 0400000000000UL ||
        (W)(*whole)[index_v1] != 0x123456789UL || (*whole)[2] ||
        &p[2] - p != 2)
        return 9;
    fail_id = 10;
    if ((W)L"\x800000000\x100000000"[0] != 0400000000000UL ||
        (W)L"\x800000000\x100000000"[1] != 040000000000UL ||
        sizeof("\x1ff" L"" "\0") != 3*sizeof(wchar_t))
        return 10;
    fail_id = 11;
    i = local(index_v1);
    if (i) {
        fail_id = 0100 + i;
        return 11;
    }
    fail_id = 0;
    return 0;
}
