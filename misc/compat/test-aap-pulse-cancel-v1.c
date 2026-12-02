/* Exercise the actual APR delta queue, including equal-time events.
 * The included core's unrelated sections are discarded by the linker. */
#include "apr.c"

void trace(char *fmt, ...) { (void)fmt; }

static uint64_t observed[4];
static unsigned int observations;

static void record(void *arg)
{
    Apr *apr = arg;
    observed[observations++] = apr->pulse_clock;
}

int main(void)
{
    Apr apr;
    Pulse a = { record, "a" }, b = { record, "b" }, c = { record, "c" };
    unsigned int i;

    memset(&apr, 0, sizeof apr);
    for (i = 0; i < MAXPULSE; ++i)
        pfree(&apr, &apr.pulses[i]);

    pulse(&apr, &a, 100);
    pulse(&apr, &b, 200);
    pulse(&apr, &c, 300);
    rempulse(&apr, &b);
    if (apr.pulse->p != &a || apr.pulse->t != 100 ||
        apr.pulse->next->p != &c || apr.pulse->next->t != 200)
        return 1;
    rempulse(&apr, &a);
    if (apr.pulse->p != &c || apr.pulse->t != 300)
        return 2;
    pulse(&apr, &a, 300);
    rempulse(&apr, &c);
    if (apr.pulse->p != &a || apr.pulse->t != 300 ||
        apr.pulse->next)
        return 3;
    rempulse(&apr, &b);
    if (apr.pulse->t != 300)
        return 4;
    rempulse(&apr, &a);
    if (apr.pulse != nil || apr.pulse_clock != 0)
        return 5;

    pulse(&apr, &a, 100);
    pulse(&apr, &b, 100);
    pulse(&apr, &c, 300);
    if (stepone(&apr) != 2 || apr.pulse_clock != 100 ||
        observations != 2 || observed[0] != 100 || observed[1] != 100)
        return 6;
    if (stepone(&apr) != 1 || apr.pulse_clock != 300 ||
        observations != 3 || observed[2] != 300)
        return 7;
    if (stepone(&apr) != 0 || apr.pulse_clock != 300)
        return 8;
    return 0;
}
