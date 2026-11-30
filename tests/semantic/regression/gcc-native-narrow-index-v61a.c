/* Native array references must use the complete scalar element index.
 * Exact16 objects have two native slots per word, including on stack.
 * Independent pointer consumers check the direct array paths. */
typedef unsigned int U16 __attribute__((size(16)));
typedef signed int S16 __attribute__((size(16)));
#define NOINLINE __attribute__((noinline))
#define CHECK(n,c) do { fail_id=(n); if (!(c)) return 1; } while (0)
volatile unsigned fail_id, vi, vj, vk, calls;
static volatile U16 exact[6] = {1,7,01234,065432,0177777,02345};
static volatile S16 signed16[6] = {-1,-32768,-1234,1234,32767,1};
static volatile unsigned char matrix[3][5] = {{1,2,3,4,5},{6,7,8,9,10},{11,12,13,14,15}};
static volatile short half[3][5];
static volatile U16 exact_matrix[3][5];
static const unsigned expected[6] = {1,7,01234,065432,0177777,02345};
static const int signed_expected[6] = {-1,-32768,-1234,1234,32767,1};

static unsigned NOINLINE read16(const volatile U16 *p, unsigned i)
{
    return *(p+i);
}

static int NOINLINE next_index(int n)
{
    ++calls;
    return n;
}

static int NOINLINE check_exact(void)
{
    unsigned i;
    volatile U16 local[6];
    volatile S16 local_s[6];
    for (i=0; i<6; ++i) {
        vi=i;
        CHECK(1, read16(exact,vi)==expected[i]);
        CHECK(2, exact[vi]==expected[i]);
        CHECK(3, signed16[vi]==signed_expected[i]);
        local[vi]=expected[i];
        local_s[vi]=signed_expected[i];
    }
    for (i=0; i<6; ++i) {
        vi=i;
        CHECK(4, local[vi]==expected[i]);
        CHECK(5, local_s[vi]==signed_expected[i]);
        exact[vi]=expected[5-i];
        signed16[vi]=signed_expected[5-i];
    }
    for (i=0; i<6; ++i) {
        vi=i;
        CHECK(6, exact[vi]==expected[5-i]);
        CHECK(7, signed16[vi]==signed_expected[5-i]);
        CHECK(8, read16(exact,vi)==expected[5-i]);
    }
    calls=0;
    CHECK(9, (local[next_index(1)]=0177777)==0177777 && calls==1);
    CHECK(10, local[1]==0177777 && local[0]==expected[0] && local[2]==expected[2]);
    calls=0;
    CHECK(11, (local_s[next_index(2)]=-32768)==-32768 && calls==1);
    CHECK(12, local_s[2]==-32768 && local_s[1]==signed_expected[1]);
    return 0;
}

static int NOINLINE check_rows(void)
{
    unsigned i,j;
    volatile unsigned char local_m[3][5];
    volatile short local_h[3][5];
    for (i=0; i<3; ++i) for (j=0; j<5; ++j) {
        vi=i; vj=j;
        CHECK(13, matrix[vi][vj]==i*5+j+1);
        CHECK(14, &matrix[vi][vj]==(volatile unsigned char *)&matrix+i*5+j);
        CHECK(15, &half[vi][vj]==(volatile short *)&half+i*5+j);
        CHECK(16, &exact_matrix[vi][vj]==(volatile U16 *)&exact_matrix+i*5+j);
        CHECK(17, &local_m[vi][vj]==(volatile unsigned char *)&local_m+i*5+j);
        local_m[vi][vj]=i*5+j+17;
        local_h[vi][vj]=-(int)(i*5+j+17);
        half[vi][vj]=i*5+j+37;
        exact_matrix[vi][vj]=i*5+j+57;
    }
    for (i=0; i<3; ++i) for (j=0; j<5; ++j) {
        vi=i; vj=j;
        CHECK(18, local_m[vi][vj]==i*5+j+17);
        CHECK(19, local_h[vi][vj]==-(int)(i*5+j+17));
        CHECK(20, half[vi][vj]==i*5+j+37);
        CHECK(21, exact_matrix[vi][vj]==i*5+j+57);
        CHECK(22, ((const volatile unsigned char *)&local_m)[i*5+j]==i*5+j+17);
        CHECK(23, read16((const volatile U16 *)&exact_matrix,i*5+j)==i*5+j+57);
    }
    for (i=0; i<3; ++i) {
        vi=i;
        CHECK(24, matrix[vi][2]==i*5+3);
        CHECK(25, half[vi][2]==i*5+39);
        CHECK(26, exact_matrix[vi][2]==i*5+59);
    }
    for (j=0; j<5; ++j) {
        vj=j;
        CHECK(27, matrix[2][vj]==j+11);
        CHECK(28, half[2][vj]==j+47);
        CHECK(29, exact_matrix[2][vj]==j+67);
    }
    calls=0;
    matrix[next_index(2)][next_index(4)]=77;
    CHECK(30, calls==2 && matrix[2][4]==77);
    calls=0;
    CHECK(31, matrix[next_index(2)][next_index(4)]==77 && calls==2);
    calls=0;
    CHECK(32, (matrix[next_index(2)][next_index(4)]+=1)==78 && calls==2 && matrix[2][4]==78);
    return 0;
}

static int NOINLINE check_cube(void)
{
    unsigned i,j,k;
    volatile unsigned char cube[2][3][5];
    for (i=0; i<2; ++i) for (j=0; j<3; ++j) for (k=0; k<5; ++k) {
        vi=i; vj=j; vk=k;
        cube[vi][vj][vk]=i*15+j*5+k+1;
    }
    for (i=0; i<2; ++i) for (j=0; j<3; ++j) for (k=0; k<5; ++k) {
        vi=i; vj=j; vk=k;
        CHECK(33, cube[vi][vj][vk]==i*15+j*5+k+1);
        CHECK(34, ((const volatile unsigned char *)&cube)[i*15+j*5+k]==i*15+j*5+k+1);
    }
    vi=1; vj=2; vk=3;
    CHECK(35, cube[vi][2][vk]==29 && cube[1][vj][3]==29);
    return 0;
}

int main(void)
{
    if (check_exact() || check_rows() || check_cube()) return 1;
    fail_id=0;
    return 0;
}
