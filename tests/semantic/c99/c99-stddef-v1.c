#include <stddef.h>
struct sample { int size_t; int ptrdiff_t; int wchar_t; int x; };
int main(void) {
    int a[4]; struct sample s;
    size_t n = sizeof a; ptrdiff_t d = &a[3] - a; wchar_t c = L'A';
    void *p = NULL;
    return n != 4*sizeof(int) || d != 3 || c != L'A' || p != 0 ||
        offsetof(struct sample,x) != (char *)&s.x - (char *)&s;
}
