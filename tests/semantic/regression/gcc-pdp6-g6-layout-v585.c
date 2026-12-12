/* G6: nine independent data-layout requirements.
 * External object names bind the independent host image oracle.
 * Volatile accesses prevent folding of the initialized data reads.
 * A failure bit records a requirement without skipping later groups.
 */
#define CHECK(bit, cond) do { if (!(cond)) fail_id |= (bit); } while (0)
volatile unsigned int fail_id;
volatile signed char g6_chars_v585[9] = {
    -256, -1, 0, 1, 255, -17, 127, 0
};
volatile signed short g6_shorts_v585[7] = {
    -131072, -1, 0, 131071, -17, 012345
};
struct mixed_v585 {
    unsigned char a;
    signed short b;
    unsigned int c;
    unsigned char d;
};
volatile struct mixed_v585 g6_mixed_v585 = {
    0401, -012345, 0123456701234U, 0777
};
struct __attribute__((packed)) packed_v585 {
    unsigned char a,b,c;
    unsigned short d;
    unsigned char e;
};
volatile struct packed_v585 g6_packed_v585 = {1,2,3,0765432,4};
volatile unsigned char g6_zero_chars_v585[9];
volatile signed short g6_zero_shorts_v585[5];
volatile struct mixed_v585 g6_zero_mixed_v585[2];
const unsigned int g6_const_v585[3] = {0, 0777777777777U, 0400000000000U};
const char g6_text_a_v585[6] = "ABCDE";
const char g6_text_b_v585[9] = "12345678";
const char *const volatile g6_table_v585[5] = {
    g6_text_a_v585, g6_text_a_v585+3, g6_text_b_v585+4,
    g6_text_b_v585+7, g6_text_b_v585+8
};
struct native_v585 { unsigned char a,b,c; };
volatile struct native_v585 g6_native_v585[4] = {
    {1,2,3}, {4,5,6}, {7,010,011}, {012,013,014}
};
volatile struct packed_v585 g6_packed_array_v585[3] = {
    {1,2,3,0123456,4}, {5,6,7,0654321,010},
    {011,012,013,0777777,014}
};

int main(void)
{
    int i;
    volatile const unsigned int *cp = g6_const_v585;
    const char *p;
    volatile struct native_v585 *np = g6_native_v585;
    volatile struct packed_v585 *pp = g6_packed_array_v585;
    fail_id = 0;
    CHECK(1, sizeof(g6_chars_v585)==9);
    CHECK(1, g6_chars_v585[0]==-256 && g6_chars_v585[1]==-1 &&
             g6_chars_v585[2]==0 && g6_chars_v585[3]==1 &&
             g6_chars_v585[4]==255 && g6_chars_v585[5]==-17 &&
             g6_chars_v585[6]==127 && g6_chars_v585[7]==0 &&
             g6_chars_v585[8]==0);
    CHECK(2, sizeof(short)==2 && sizeof(g6_shorts_v585)==14);
    CHECK(2, g6_shorts_v585[0]==-131072 && g6_shorts_v585[1]==-1 &&
             g6_shorts_v585[2]==0 && g6_shorts_v585[3]==131071 &&
             g6_shorts_v585[4]==-17 && g6_shorts_v585[5]==012345 &&
             g6_shorts_v585[6]==0);
    CHECK(4, sizeof(struct mixed_v585)==12);
    CHECK(4, g6_mixed_v585.a==0401 && g6_mixed_v585.b==-012345 &&
             g6_mixed_v585.c==0123456701234U && g6_mixed_v585.d==0777);
    CHECK(8, sizeof(struct packed_v585)==6);
    CHECK(8, g6_packed_v585.a==1 && g6_packed_v585.b==2 &&
             g6_packed_v585.c==3 && g6_packed_v585.d==0765432 &&
             g6_packed_v585.e==4);
    for (i=0;i<9;i++) CHECK(16,g6_zero_chars_v585[i]==0);
    for (i=0;i<5;i++) CHECK(16,g6_zero_shorts_v585[i]==0);
    for (i=0;i<2;i++)
        CHECK(16,g6_zero_mixed_v585[i].a==0 && g6_zero_mixed_v585[i].b==0 &&
                 g6_zero_mixed_v585[i].c==0 && g6_zero_mixed_v585[i].d==0);
    g6_zero_chars_v585[8]=0777;
    g6_zero_shorts_v585[4]=-1;
    g6_zero_mixed_v585[1].c=012345;
    CHECK(16,g6_zero_chars_v585[8]==0777 && g6_zero_chars_v585[7]==0 &&
             g6_zero_shorts_v585[4]==-1 && g6_zero_shorts_v585[3]==0 &&
             g6_zero_mixed_v585[1].c==012345 && g6_zero_mixed_v585[0].c==0);
    CHECK(32,cp[0]==0 && cp[1]==0777777777777U && cp[2]==0400000000000U);
    p=g6_table_v585[0];
    CHECK(64,p==g6_text_a_v585 && p[0]=='A' && p[4]=='E' && p[5]==0);
    p=g6_table_v585[1];
    CHECK(64,p==g6_text_a_v585+3 && *p=='D');
    p=g6_table_v585[2];
    CHECK(64,p==g6_text_b_v585+4 && *p=='5');
    p=g6_table_v585[3];
    CHECK(64,p==g6_text_b_v585+7 && *p=='8');
    p=g6_table_v585[4];
    CHECK(64,p==g6_text_b_v585+8 && *p==0);
    CHECK(128,sizeof(struct native_v585)==4 && sizeof(g6_native_v585)==16);
    for (i=0;i<4;i++,np++)
        CHECK(128,np->a==1+3*i && np->b==2+3*i && np->c==3+3*i);
    CHECK(256,sizeof(g6_packed_array_v585)==18);
    for (i=0;i<3;i++,pp++) {
        unsigned short want=i==0?0123456:i==1?0654321:0777777;
        CHECK(256,pp->a==1+4*i && pp->b==2+4*i && pp->c==3+4*i &&
                  pp->d==want && pp->e==4+4*i);
    }
    g6_packed_array_v585[1].d=012345;
    CHECK(256,g6_packed_array_v585[1].d==012345 &&
              g6_packed_array_v585[1].a==5 &&
              g6_packed_array_v585[1].e==010 &&
              g6_packed_array_v585[0].e==4 &&
              g6_packed_array_v585[2].a==011 &&
              g6_packed_array_v585[2].d==0777777);
    return fail_id != 0;
}
