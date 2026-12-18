/* A folded comparison of adjacent bitfields must retain the byte
   position of a pointer to a sub-word packed record. */
volatile int __test_exit;

struct record {
    unsigned int a:3;
    unsigned int b:5;
    unsigned int c:10;
} __attribute__((packed));

static struct record data[2] = {{5,17,0777},{3,7,0123}};

static int __attribute__((noinline))
matches(const struct record *p)
{
    return p->a == 3 && p->b == 7;
}

int main(void)
{
    if (matches(data))
        return 1;
    if (!matches(data + 1))
        return 2;
    return 0;
}
