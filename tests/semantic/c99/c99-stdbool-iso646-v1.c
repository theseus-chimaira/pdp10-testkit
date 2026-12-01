#include <stdbool.h>
#include <iso646.h>
#if true != 1 || false != 0 || __bool_true_false_are_defined != 1
#error incorrect boolean macros
#endif
struct bits { _Bool b:1; };
int main(void) {
    volatile int v=3; bool b=v; struct bits s; unsigned x=5;
    s.b=v; x and_eq 3; x or_eq 2; x xor_eq 1;
    if (not b or not s.b or false or x not_eq 2) return 1;
    return ((3 bitand 1)!=1 or (1 bitor 2)!=3 or (3 xor 1)!=2 or (compl 0U)==0);
}
