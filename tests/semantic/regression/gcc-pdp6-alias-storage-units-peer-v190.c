/* Independent translation unit: force the local object to escape. */
int opaque_v190(unsigned long *p,unsigned long expected)
{
        return (p[12]&07777UL)==expected;
}
int check_words_v190(unsigned long *p,unsigned int n,unsigned long v)
{
        while(n--) if(*p++!=v)return 0;
        return 1;
}
