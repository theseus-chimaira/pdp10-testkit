#define SUM(x,...) ((x)+(__VA_ARGS__))
#define LIST(...) __VA_ARGS__
#define CAT(x,...) x ## __VA_ARGS__
#define STR(...) #__VA_ARGS__
#define ID(...) __VA_ARGS__
static int item7=9;
int main(void) {
    int a[]={LIST(2,3,4)}; const char *s=STR(a,b); int n=1 ID();
    return SUM(2,3+4)!=9 || CAT(item,7)!=9 || a[2]!=4 || s[0]!='a' || s[1]!=',' || s[2]!='b' || s[3]!=0 || n!=1;
}
