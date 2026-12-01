/* A native nested record must not inherit the enclosing constructor's
 * narrow packing width. Keep high byte bits and the following word. */
struct pair { unsigned char a, b; };
struct outer { struct pair inner; int guard; };

struct outer x = { { 0101, 0402 }, 012345 };
struct outer y[2] = {
    { { 0103, 0404 }, 012346 },
    { { 0105, 0406 }, 012347 }
};

int main(void)
{
    if (x.inner.a != 0101 || x.inner.b != 0402 || x.guard != 012345)
        return 1;
    if (y[0].inner.a != 0103 || y[0].inner.b != 0404 ||
        y[0].guard != 012346)
        return 2;
    if (y[1].inner.a != 0105 || y[1].inner.b != 0406 ||
        y[1].guard != 012347)
        return 3;
    return 0;
}
