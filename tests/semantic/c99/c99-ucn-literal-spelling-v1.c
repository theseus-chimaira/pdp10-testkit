/* The two UCN spellings designate the same character. */
static const char a[]="\u00a3";
static const char b[]="\U000000A3";
static const char c[]="\u00a3" "1";
int main(void)
{
    unsigned int i;
    if (sizeof a != sizeof b || sizeof c != sizeof a+1) return 1;
    for (i=0;i<sizeof a;++i) if (a[i]!=b[i]) return 2;
    if (a[0]==0 || a[sizeof a-1]!=0) return 3;
    if (c[sizeof a-1]!='1' || c[sizeof a]!=0) return 4;
    return 0;
}
