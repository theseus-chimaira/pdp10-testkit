/* Top-level parameter qualification is ignored for function compatibility. */
typedef int *P;
static int f(int a[restrict static 2]);
static int f(int *p) {return p[0]+p[1];}
static int g(P restrict p);
static int g(P p){return *p;}
int main(void){int a[2]={2,3};P restrict p=a;int *restrict *q=&p;return f(a)!=5 || g(*q)!=2;}
