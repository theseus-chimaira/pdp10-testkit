/* Regression: load and store of a local array word must use the same
 * storage-unit MEM_OFFSET, even though its address is word based. */
int opaque_v190(unsigned long *p, unsigned long expected);
int check_words_v190(unsigned long *p, unsigned int n, unsigned long v);
int main(void)
{
        unsigned long words[17];
        unsigned int i;
        struct frame_v190 { unsigned long pre; unsigned long a[17]; unsigned long post; } f;
        for(i=0;i<17U;++i)words[i]=0UL;
        for(i=0;i<36U;++i)
                words[1U+i/3U]|=(unsigned long)((i<26U?i+33U:i-26U+16U)<<6 | i%10U)
                    <<(24U-12U*(i%3U));
        if(!opaque_v190(words,03105UL)) return 8;
        words[12]&=~07777UL;
        words[12]|=03000UL;
        if(!opaque_v190(words,03000UL))return 9;
        /* Different base and field displacement; preserve nearby words. */
        f.pre=0123456701234UL;f.post=0765432107654UL;
        for(i=0;i<17U;++i)f.a[i]=0123456703105UL;
        if(!check_words_v190(f.a,17U,0123456703105UL))return 10;
        f.a[12]&=~07777UL;
        f.a[12]|=03000UL;
        if(!opaque_v190(f.a,03000UL) || f.a[12]!=0123456703000UL)return 11;
        if(f.pre!=0123456701234UL || f.post!=0765432107654UL)return 12;
        f.a[12]=0123456703105UL;
        if(!check_words_v190(f.a,17U,0123456703105UL))return 13;
        return 0;
}
