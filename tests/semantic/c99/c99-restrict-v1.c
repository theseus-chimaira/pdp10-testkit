static void add(int n, int *restrict out, const int *restrict in) {
    int i; for(i=0;i<n;++i) out[i]+=in[i];
}
int main(void) { int a[]={1,2,3}, b[]={4,5,6}; add(3,a,b); return a[0]!=5 || a[1]!=7 || a[2]!=9; }
