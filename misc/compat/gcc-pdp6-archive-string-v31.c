/* Additional string operations from the actual compiler-owned archive. */
#include <string.h>

static char text[24];
static char tokens[24];

int main(void)
{
    char *p;
    unsigned int i;

    for (i = 0; i < sizeof text; ++i)
        text[i] = 'x';
    if (strncpy(text, "abc", 6) != text)
        return 1;
    if (text[0] != 'a' || text[1] != 'b' || text[2] != 'c'
        || text[3] != 0 || text[4] != 0 || text[5] != 0
        || text[6] != 'x')
        return 2;
    if (strncpy(text + 8, "abcdef", 3) != text + 8
        || text[8] != 'a' || text[9] != 'b' || text[10] != 'c'
        || text[11] != 'x')
        return 3;
    if (strncat(text, "defghi", 3) != text
        || strcmp(text, "abcdef") != 0 || text[7] != 'x')
        return 4;
    if (strncat(text, "zzz", 0) != text || strlen(text) != 6)
        return 5;
    if (strcspn(text, "dx") != 3 || strcspn(text, "") != 6
        || strcspn(text, "z") != 6)
        return 6;
    strcpy(tokens, ",,one,two,,three,");
    p = strtok(tokens, ",");
    if (p != tokens + 2 || strcmp(p, "one") != 0)
        return 7;
    p = strtok(0, ",");
    if (p != tokens + 6 || strcmp(p, "two") != 0)
        return 8;
    p = strtok(0, ",");
    if (p != tokens + 11 || strcmp(p, "three") != 0)
        return 9;
    if (strtok(0, ",") != 0)
        return 10;
    strcpy(tokens, "abc");
    if (strtok(tokens, "") != tokens || strtok(0, "") != 0)
        return 11;
    return 0;
}
