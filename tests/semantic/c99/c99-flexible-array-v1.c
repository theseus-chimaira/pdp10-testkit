#include <stddef.h>
#include <stdlib.h>
struct vector { int n; int values[]; };
int main(void) {
    struct vector *p=malloc(sizeof *p+3*sizeof(int)); int i, result;
    if (!p) return 1;
    p->n=3; for(i=0;i<3;++i) p->values[i]=i+4;
    result=p->n!=3 || p->values[0]!=4 || p->values[2]!=6 || offsetof(struct vector,values)>sizeof *p;
    free(p); return result;
}
