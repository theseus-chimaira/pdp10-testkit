/* A signed packed load can already be sign-extended; a same-width
 * unsigned cast must not inherit the ordinary LDB zero-bit guarantee. */
typedef signed _KCCtype_char16 s16;
typedef unsigned _KCCtype_char16 u16;
struct packed_values {
    unsigned int prefix:5;
    s16 values[2];
    unsigned int suffix:4;
} __attribute__((packed));
static struct packed_values data;
static s16 ordinary;

unsigned int read_unsigned(const s16 *p)
{
    return (u16)*p;
}
int read_signed(const s16 *p)
{
    return *p;
}
int main(void)
{
    data.prefix = 025;
    data.suffix = 011;
    data.values[0] = -1;
    data.values[1] = -32768;
    ordinary = -1;
    if (read_unsigned(data.values) != 65535U) return 1;
    if (read_unsigned(data.values+1) != 32768U) return 2;
    if (read_unsigned(&ordinary) != 65535U) return 3;
    if (read_signed(data.values) != -1) return 4;
    if (read_signed(data.values+1) != -32768) return 5;
    if (read_signed(&ordinary) != -1) return 6;
    if (data.prefix != 025 || data.suffix != 011) return 7;
    return 0;
}
