/* GNU implicit printf must use the variadic ABI. No stdio prototype. */
int main(void)
{
    if (printf("%d:%d\n", -12345, 6789) != 12)
        return 1;
    if (printf("%d:%d:%d\n", 1, -23456, 789) != 13)
        return 2;
    return 0;
}
