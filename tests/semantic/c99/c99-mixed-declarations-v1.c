static int f(void) {
    int n=1;
    n+=2; int m=n+4; // C99 mixed declaration and comment
    for (int i=0;i<3;++i) { int n=i; m+=n; }
    if (__func__[0]!='f' || __func__[1]!=0) return -1;
    return n+m;
}
int main(void) { return f()!=13; }
