/* Standard offsetof must compute byte counts without constructing a
 * null pointer. Exercise header, ICE use, native word and packed offsets. */
#include <stddef.h>

struct inner { char a,b; short c; int d; long long w[2]; };
union choice { int i; struct inner in; };
struct outer {
    int first;
    struct inner in[2];
    union choice u;
    short matrix[2][3];
    char tail[5];
    int last;
};
struct packed_inner { char a; short b; int c; } __attribute__((packed));
struct packed_outer {
    char first;
    struct packed_inner in[2];
    short last;
} __attribute__((packed));

enum { member_offset = offsetof(struct outer, in[1].w[1LL]) };
typedef char offset_constant_check[member_offset == 44 ? 1 : -1];
static struct outer o;
static struct packed_outer p;
static volatile size_t observed;

int main(void)
{
    if (offsetof(struct inner, a) != 0 ||
        offsetof(struct inner, b) != 1 ||
        offsetof(struct inner, c) != 2 ||
        offsetof(struct inner, d) != 4 ||
        offsetof(struct inner, w[1]) != 16)
        return 1;
    if (sizeof(struct inner) != 24 ||
        offsetof(union choice, i) != 0 ||
        offsetof(union choice, in.w[1]) != 16)
        return 2;
    if (offsetof(struct outer, in[1].w[1LL]) != 44 ||
        offsetof(struct outer, u.in.d) != 56 ||
        offsetof(struct outer, matrix[1][2]) != 86 ||
        offsetof(struct outer, tail[4]) != 92 ||
        offsetof(struct outer, last) != 96)
        return 3;
    observed = (char *)&o.in[1].w[1] - (char *)&o;
    if (observed != offsetof(struct outer, in[1].w[1]))
        return 4;
    if (sizeof(struct packed_inner) != 7 ||
        offsetof(struct packed_inner, b) != 1 ||
        offsetof(struct packed_inner, c) != 3 ||
        offsetof(struct packed_outer, in[1].c) != 11 ||
        offsetof(struct packed_outer, last) != 15)
        return 5;
    p.in[1].c = 123456;
    if (p.in[1].c != 123456)
        return 6;
    return 0;
}
