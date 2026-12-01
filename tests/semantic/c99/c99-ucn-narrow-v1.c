static const char a[]="\u00a3";
int main(void) { return sizeof a<2 || a[0]==0 || a[sizeof a-1]!=0; }
