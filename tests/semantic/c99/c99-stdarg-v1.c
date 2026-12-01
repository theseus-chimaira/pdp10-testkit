#include <stdarg.h>
struct sample { int va_list; };
static int f(int n, ...) {
    va_list a,b; int x,y,z;
    va_start(a,n); x=va_arg(a,int); va_copy(b,a);
    y=va_arg(a,int); z=va_arg(b,int); va_end(b); va_end(a);
    return x+y+z;
}
int main(void) { return f(2,10,7)!=24; }
