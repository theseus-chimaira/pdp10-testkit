/* Standalone Type 551/555 + 136 regression: no processor or guest OS. */
#include "pdp6.h"

enum {
    SELECT = 0200000, GO = 0020000, REVERSE = 0010000,
    UNIT1 = 010, UNIT2 = 020, DELAY1 = 01000, DELAY2 = 02000,
    DELAY3 = 03000,
    READ_BLOCK = 0200, READ_DATA = 0300,
    DC_INPUT = 04000 | 040 | 7, DC_READY = 01000,
    FIRST_BLOCK = 32400, BLOCK_LINES = 133 * 12
};

static IOBus bus;
static Task task;

void
setreq(IOBus *b, int dev, u8 pia)
{
    (void)b;
    (void)dev;
    (void)pia;
}

void
addtask(Task t)
{
    task = t;
}

static word
io(int dev, word signal, word data)
{
    word result;
    bus.devcode = dev;
    bus.c34 = signal;
    bus.c12 = data;
    bus.dev[dev].wake(bus.dev[dev].dev);
    result = bus.c12;
    bus.c34 = bus.c12 = 0;
    return result;
}

static void
cono(int dev, word data)
{
    io(dev, IOBUS_CONO_CLEAR, 0);
    io(dev, IOBUS_CONO_SET, data);
}

static void
ticks(int n)
{
    while(n--)
        task.f(task.arg);
}

static long
position(Dx555 *dx)
{
    return dx->cur - dx->start;
}

static Dx555 *
drive(Dt551 *dt, int unit, const char *path, long pos)
{
    Dx555 *dx = (Dx555 *)makedx(0, nil);
    dxconn(dt, dx, unit + 1);
    dx->dev.mount((Device *)dx, path);
    assert(dx->mounted && pos < dx->size);
    dx->cur = dx->start + pos;
    return dx;
}

/* Read an independently patterned block through the actual shared DCT. */
static void
readblock(Dt551 *dt, Dx555 *background, int block)
{
    int n, count;
    long pos = position(background);
    cono(DC, DC_INPUT);
    cono(UTC, SELECT | GO | READ_DATA);
    for(n = 0, count = 0; n < 4000 && !dt->ut_jb_done_flag; n++){
        ticks(1);
        assert(!dt->ut_info_error && !dt->ut_illegal_op);
        if(io(DC, IOBUS_IOB_STATUS, 0) & DC_READY){
            word actual = io(DC, IOBUS_IOB_DATAI, 0);
            word expected = ((word)(block + 1) << 18) | count;
            if(actual != expected)
                fprintf(stderr, "block %d word %d: %012lo != %012lo\n",
                    block, count, actual, expected);
            assert(count < 128 && actual == expected);
            if(++count == 128)
                cono(DC, 0);
        }
    }
    assert(count == 128 && dt->ut_jb_done_flag);
    assert(position(background) == pos - n);
}

int
main(int argc, char **argv)
{
    Dc136 *dc;
    Dt551 *dt;
    Dx555 *a, *b, *c;
    long pa, pb, pc;
    int n;

    assert(argc == 4);
    dc = (Dc136 *)makedc(0, nil);
    dc->dev.ioconnect((Device *)dc, &bus);
    dt = (Dt551 *)makedt(0, nil);
    dt->dev.ioconnect((Device *)dt, &bus);
    dtconn(dc, dt);
    a = drive(dt, 0, argv[1], FIRST_BLOCK - 18);
    b = drive(dt, 1, argv[2], FIRST_BLOCK + 20 * BLOCK_LINES);
    c = drive(dt, 2, argv[3], FIRST_BLOCK + 40 * BLOCK_LINES);

    /* A GO-preserving deselect leaves the reverse motion latched. */
    cono(UTC, SELECT | GO | REVERSE | UNIT1);
    ticks(8);
    pb = position(b);
    cono(UTC, GO | REVERSE);
    ticks(13);
    assert(dt->seldx == nil && position(b) == pb - 13);

    /* A distinct forward transport can run while B keeps reversing. */
    cono(UTC, SELECT | GO | UNIT2);
    ticks(16);
    pc = position(c);
    pb = position(b);
    cono(UTC, GO);
    readblock(dt, b, 0);
    assert(position(c) - pc == pb - position(b));
    assert(position(c) > pc && c->motion == 1 && b->motion == -1);
    puts("PASS: 128 selected data words while two other units move");

    /* Stop selected A; other drives must continue and DCT must be idle. */
    cono(UTC, SELECT);
    pa = position(a);
    pb = position(b);
    pc = position(c);
    ticks(20);
    assert(position(a) == pa && position(b) == pb - 20);
    assert(position(c) == pc + 20);
    assert(!(io(DC, IOBUS_IOB_STATUS, 0) & DC_READY));

    /* Explicit stop+deselect A, then select moving C with a delay.
     * Its motion must not be suspended by the controller's delay. */
    cono(UTC, 0);
    cono(UTC, SELECT | GO | UNIT2 | DELAY1);
    pc = position(c);
    pb = position(b);
    ticks(30);
    assert(position(c) == pc + 30 && position(b) == pb - 30);
    assert(dt->delay == 1050 - 30);

    /* Start A with a nominal start delay, deselect it during the hold.
     * The pending startup must remain local, not be lost on deselection. */
    cono(UTC, GO);
    cono(UTC, SELECT | GO | DELAY3);
    pa = position(a);
    assert(a->motion_delay == 9000);
    ticks(10);
    cono(UTC, GO);
    ticks(8989);
    assert(position(a) == pa);
    ticks(1);
    assert(position(a) == pa + 1);

    /* Re-select the reverse tape using its retained direction. */
    pb = position(b);
    cono(UTC, SELECT | GO | REVERSE | UNIT1 | READ_BLOCK);
    cono(DC, DC_INPUT);
    for(n = 0; n < 4000 && !dt->ut_jb_done_flag; n++){
        ticks(1);
        assert(!dt->ut_info_error && !dt->ut_illegal_op);
    }
    assert(dt->ut_jb_done_flag && dt->seldx == b);
    assert(io(DC, IOBUS_IOB_STATUS, 0) & DC_READY);
    /* Start inside a data block: reverse RBN encounters the preceding
     * block's reverse mark, not the current forward mark. */
    assert((pb - FIRST_BLOCK) / BLOCK_LINES == 13);
    assert(io(DC, IOBUS_IOB_DATAI, 0) == 12);
    puts("PASS: reverse block number 014 after background positioning");
    cono(UTC, SELECT | UNIT1);
    pb = position(b);
    ticks(10);
    assert(position(b) == pb && b->motion == 0);

    /* Reverse the selected forward transport; A must keep advancing.
     * The old minimum 18-line coast remains an approximation. */
    cono(UTC, 0);
    cono(UTC, SELECT | GO | UNIT2);
    pc = position(c);
    pa = position(a);
    cono(UTC, SELECT | GO | REVERSE | UNIT2 | DELAY2);
    assert(c->motion == -1 && c->motion_delay == 6750);
    assert(position(c) == pc + 18);
    pc = position(c);
    ticks(6749);
    assert(position(c) == pc && position(a) == pa + 6749);
    ticks(1);
    assert(position(c) == pc - 1 && position(a) == pa + 6750);

    /* Controller reset and removal stop motion, including unselected units. */
    io(UTC, IOBUS_IOB_RESET, 0);
    assert(dt->seldx == nil && dt->delay == 0);
    assert(!a->motion && !b->motion && !c->motion);
    pa = position(a);
    pc = position(c);
    ticks(20);
    assert(position(a) == pa && position(c) == pc);
    cono(UTC, SELECT | GO | UNIT2);
    ticks(1);
    c->dev.unmount((Device *)c);
    assert(!c->motion && !c->motion_delay && !c->mounted);
    a->dev.unmount((Device *)a);
    b->dev.unmount((Device *)b);
    free(a->start); free(a);
    free(b->start); free(b);
    free(c->start); free(c);
    free(dt); free(dc);
    puts("PASS: deselection, stop, delay, reselection, reset and detach");
    return 0;
}
