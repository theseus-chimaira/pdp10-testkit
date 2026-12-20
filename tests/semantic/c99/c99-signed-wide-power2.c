/* Signed wide division must truncate toward zero, including
   values that cross the native 35-bit low limb. */
static volatile long long x;

int main(void)
{
    x = -65537LL;
    if (x / 2LL != -32768LL || x / 65536LL != -1LL)
        return 1;
    x = -65535LL;
    if (x / 65536LL != 0LL || x / -65536LL != 0LL)
        return 2;
    x = -34359738369LL;
    if (x / 65536LL != -524288LL || x / -65536LL != 524288LL)
        return 3;
    x = 34359738369LL;
    if (x / 65536LL != 524288LL || x / -65536LL != -524288LL)
        return 4;
    x = -(1LL << 69) + 1LL;
    if (x / 65536LL != -(1LL << 53) + 1LL)
        return 5;
    if (x / (1LL << 34) != -(1LL << 35) + 1LL)
        return 6;
    x = (1LL << 69) - 1LL;
    if (x / (1LL << 34) != (1LL << 35) - 1LL)
        return 7;
    return 0;
}
