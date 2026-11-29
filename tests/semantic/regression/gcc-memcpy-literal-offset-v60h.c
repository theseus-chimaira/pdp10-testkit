/* Copy two 9-bit bytes into an aligned nonzero offset. The destination
   pointer returned by memcpy and adjacent bytes must be preserved. */
#include <string.h>

char buf[32] = "";
static volatile unsigned char *observe = (unsigned char *)buf;

int main(void)
{
    unsigned int i;
    for (i = 0; i < sizeof(buf); ++i)
        observe[i] = 0777;
    if (memcpy(buf + 16, "X\400\000Y" + 1, 2) != buf + 16)
        return 1;
    if (memcpy(buf + 8, "ABC" + 1, 2) != buf + 8)
        return 2;
    if (memcpy((buf + 24) - 4, "\001\777", 2) != buf + 20)
        return 3;
    for (i = 0; i < sizeof(buf); ++i) {
        unsigned int expected = 0777;
        switch (i) {
        case 8: expected = 'B'; break;
        case 9: expected = 'C'; break;
        case 16: expected = 0400; break;
        case 17: expected = 0; break;
        case 20: expected = 1; break;
        case 21: expected = 0777; break;
        }
        if (observe[i] != expected)
            return 4;
    }
    return 0;
}
