static volatile long long x=4294967296LL;
static volatile unsigned long long y=18446744073709551615ULL;
int main(void) { return x/65536LL!=65536LL || (y>>63)!=1ULL || (x*3LL)!=12884901888LL; }
