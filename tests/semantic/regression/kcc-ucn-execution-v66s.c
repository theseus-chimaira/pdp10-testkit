/* codegen-kcc-extra: "-Pc99" */
/* KCC single-byte execution character set, independent of host locale. */
#include <stddef.h>
#include <limits.h>
#if '\u00a3' != 0xa3 || '\u0100' != 0x100 || '\u01ff' != 0x1ff
#error incorrect nine-bit UCN conversion in preprocessor
#endif
#if '\u0200' != '?' || '\U0010ffff' != '?'
#error incorrect replacement in preprocessor
#endif
#if L'\u03b1' != 0x3b1 || L'\U0001f600' != 0x1f600
#error wide UCN conversion in preprocessor
#endif
static const char a[]="\u00a3\u0100\u01ff\u0200\U0010ffff\u0024\u0040\u0060";
static const char b[]="\u0100" "\U000001ff" "1";
static const wchar_t w[]=L"\u03b1\U0001f600";
int main(void)
{
    if (CHAR_BIT!=9 || sizeof a!=9 || sizeof b!=4) return 1;
    if (a[0]!=0xa3 || a[1]!=0x100 || a[2]!=0x1ff) return 2;
    if (a[3]!='?' || a[4]!='?' || a[5]!='$' || a[6]!='@' || a[7]!='`' || a[8]!=0) return 3;
    if (b[0]!=0x100 || b[1]!=0x1ff || b[2]!='1' || b[3]!=0) return 4;
    if ('\u0100'!=0x100 || '\U000001ff'!=0x1ff || '\u0200'!='?') return 5;
    if (w[0]!=0x3b1 || w[1]!=0x1f600 || w[2]!=0) return 6;
    return 0;
}
