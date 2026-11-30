/* Native 36-bit port of 980526-2.c. Preserve the nine-register
 * pressure expression and the nested device-conversion call. Do
 * not fabricate an invalid pointer from a computed integer or rely
 * on signed left-shift overflow. Independently computed 36-bit results. */
extern void abort(void);
typedef unsigned int dev_t;
typedef unsigned int kdev_t;

static volatile unsigned int count, observed, saved_hash, input;
static const char name[] = "test";

static inline kdev_t to_kdev_t(dev_t dev)
{
    unsigned int major = dev >> 8;
    unsigned int minor = dev & 0xffU;
    return (major << 22) | minor;
}

unsigned int getname(unsigned int filename)
{
	register unsigned int a1,a2,a3,a4,a5,a6,a7,a8,a9;
	a1 = filename *5 + 1;
	a2 = filename *6 + 2;
	a3 = filename *7 + 3;
	a4 = filename *8 + 4;
	a5 = filename *9 + 5;
	a6 = filename *10 + 5;
	a7 = filename *11 + 5;
	a8 = filename *12 + 5;
	a9 = filename *13 + 5;
	return a1*a2+a3*a4+a5*a6+a7*a8+a9;
}

void do_mknod(const char *filename, int mode, kdev_t dev, unsigned int hash)
{
    if (filename != name || mode != 1)
        abort();
    ++count;
    observed = dev;
    saved_hash = hash;
}

unsigned int sys_mknod(const char *filename, int mode, dev_t dev)
{
    unsigned int hash = getname(input);
    do_mknod(filename, mode, to_kdev_t(dev), hash);
    return hash;
}

int main(void)
{
    input = 0x0U;
    if (sys_mknod(name, 1, 0x12345678U) != 0x45U ||
        count != 1U || observed != 0xd15800078U || saved_hash != 0x45U)
        return 1;
    input = 0x1U;
    if (sys_mknod(name, 1, 0x0U) != 0x29cU ||
        count != 2U || observed != 0x0U || saved_hash != 0x29cU)
        return 2;
    input = 0x123456789U;
    if (sys_mknod(name, 1, 0xabcdef00U) != 0x9831b7e74U ||
        count != 3U || observed != 0x37bc00000U || saved_hash != 0x9831b7e74U)
        return 3;
    input = 0xfffffffffU;
    if (sys_mknod(name, 1, 0xffffffffU) != 0x56U ||
        count != 4U || observed != 0xfffc000ffU || saved_hash != 0x56U)
        return 4;
    input = 0x800000000U;
    if (sys_mknod(name, 1, 0x80000000U) != 0x800000045U ||
        count != 5U || observed != 0x0U || saved_hash != 0x800000045U)
        return 5;
    return 0;
}
