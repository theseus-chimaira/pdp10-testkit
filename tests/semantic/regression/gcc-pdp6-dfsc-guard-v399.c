/* DFSC is deliberately unavailable on pre-KI10 processors. */
double probe_dfsc(double value, int scale)
{
    return __builtin_dfsc(value, scale);
}
