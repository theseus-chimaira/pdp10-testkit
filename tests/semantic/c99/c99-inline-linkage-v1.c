static int shared=3;
inline int late(int x) { static int n; return shared+x+ ++n; }
extern inline int late(int);
int early(int);
inline int early(int x) { return x+2; }
extern inline int provider(int x) { return x+3; }
static inline int internal(int x) { static int n; return x+ ++n; }
inline int omitted(int x) { return x+1; }
int (*volatile fp)(int)=late;
int main(void) {
    if (late(4)!=8 || fp(4)!=9 || fp!=late) return 1;
    if (early(2)!=4 || provider(2)!=5) return 2;
    if (internal(5)!=6 || internal(5)!=7) return 3;
    return 0;
}
