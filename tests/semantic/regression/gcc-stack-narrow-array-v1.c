/* Native narrow record arrays: original storage identity, word-tail
   padding, static relocations and mixed direct/indirect accesses. */
#include "insns.h"
volatile int fail_id;
volatile int index_v1 = 1;
#define CHECK(n,c) do { fail_id=(n); if (!(c)) return (n); } while (0)
#define TEST(T,N,BASE) \
struct rec_##T { char lead; T a; T b[N]; T c; char tail; }; \
static struct rec_##T glob_##T = { 11, 12, {13,14,15,[N-1]=25}, 16, 17 }; \
static T *volatile ptr_##T = &glob_##T.b[1]; \
static __attribute__((noinline)) T *at_##T(struct rec_##T *p,int i) {return &p->b[i];} \
static int check_##T(void) { \
  struct rec_##T s; T *volatile p; int i; \
  s.lead=11; s.a=12; s.c=16; s.tail=17; \
  for(i=0;i<N;i++) s.b[i]=(T)(i+1); \
  CHECK(BASE+1,s.b[0]==1 && s.b[1]==2 && s.b[N-1]==N); \
  p=&s.a; CHECK(BASE+2,*p==12); *p=21; CHECK(BASE+3,s.a==21); \
  p=&s.c; CHECK(BASE+4,*p==16); *p=22; CHECK(BASE+5,s.c==22); \
  p=&s.b[0]; for(i=0;i<N;i++) {CHECK(BASE+6,*p==i+1); *p=(T)(i+3); ++p;} \
  for(i=0;i<N;i++) CHECK(BASE+7,s.b[i]==i+3); \
  p=at_##T(&s,index_v1); CHECK(BASE+8,*p==4); *p=23; \
  CHECK(BASE+9,s.b[1]==23 && s.lead==11 && s.a==21 && s.c==22 && s.tail==17); \
  CHECK(BASE+10,glob_##T.lead==11 && glob_##T.a==12 && glob_##T.b[0]==13 && glob_##T.b[1]==14 && glob_##T.b[2]==15 && glob_##T.b[N-1]==25 && glob_##T.c==16 && glob_##T.tail==17); \
  p=ptr_##T; CHECK(BASE+11,*p==14); *p=24; \
  CHECK(BASE+12,glob_##T.b[1]==24 && glob_##T.b[0]==13 && glob_##T.b[2]==15 && glob_##T.c==16); \
  p=&glob_##T.b[N-1]; CHECK(BASE+13,*p==25); *p=26; \
  CHECK(BASE+14,glob_##T.b[N-1]==26 && glob_##T.c==16); \
  return 0; \
}
TEST(char7,7,10)
TEST(char8,5,30)
TEST(uchar6,7,50)
int main(void) {
 if(check_char7() || check_char8() || check_uchar6()) return fail_id;
 fail_id=0; return 0;
}
