/* A full-word array index must not become an unrepresentable
   18-bit relocation in a byte-pointer literal.  The integer
   cancellation occurs before the pointer addition in every case. */
static char bytes[] = "abcdef";
static short halves[] = {101, 202, 303, 404, 505, 606};

char large_negative(long i) { return bytes[i - 2000000000L]; }
char large_positive(long i) { return bytes[i + 2000000000L]; }
char inside_negative(long i) { return bytes[i - 524288L]; }
char outside_negative(long i) { return bytes[i - 524289L]; }
char inside_positive(long i) { return bytes[i + 1048575L]; }
char outside_positive(long i) { return bytes[i + 1048576L]; }
short half_negative(long i) { return halves[i - 262145L]; }
short half_positive(long i) { return halves[i + 524288L]; }
char local_offset(long i) { return bytes[i + 2]; }

int main(void)
{
    volatile long large = 2000000000L;
    if (large_negative(large + 1) != 'b')
        return 1;
    if (large_positive(-large + 2) != 'c')
        return 2;
    if (inside_negative(524291L) != 'd')
        return 3;
    if (outside_negative(524293L) != 'e')
        return 4;
    if (inside_positive(-1048570L) != 'f')
        return 5;
    if (outside_positive(-1048576L) != 'a')
        return 6;
    if (half_negative(262147L) != 303)
        return 7;
    if (half_positive(-524284L) != 505)
        return 8;
    if (local_offset(1) != 'd')
        return 9;
    return 0;
}
