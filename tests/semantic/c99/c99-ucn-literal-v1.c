#include <stddef.h>
static const wchar_t w[]=L"\u03b1\u03b2";
int main(void) { return w[0]!=L'\u03b1' || w[1]!=L'\u03b2' || w[0]==w[1] || w[2]!=0; }
