/* Address taking of embedded arrays of packed records. Check the
 * physical byte address independently of member access and pointer
 * arithmetic on the packed record type itself. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, selector;
struct small { unsigned char a,b,c; } __attribute__((packed));
struct cell { unsigned char before; unsigned long word; unsigned char after[2]; } __attribute__((packed));
__extension__ typedef unsigned long long wide;
struct large { unsigned char before; wide word; unsigned char after[2]; } __attribute__((packed));
#define SHAPE(N,T,S) \
struct N##_outer { unsigned long head; struct T a[4]; unsigned long tail; }; \
union N##_storage { struct N##_outer row; unsigned long raw[S+2]; }; \
static union N##_storage N##_data; \
static struct T *NI N##_address(unsigned i) { return &N##_data.row.a[i]; } \
static struct T *NI N##_indirect(struct N##_outer *p,unsigned i) { return &p->a[i]; } \
static struct T *NI N##_post(struct N##_outer *p,unsigned *i) { return &p->a[(*i)++]; } \
static int NI N##_parameter(struct N##_outer p,unsigned i) \
{ unsigned char *b=(unsigned char *)&p; \
  return (unsigned char *)&p.a[i] != b+4+S*i; } \
static int NI N##_local(unsigned i) \
{ struct N##_outer p; unsigned char *b=(unsigned char *)&p; \
  return (unsigned char *)&p.a[i] != b+4+S*i; } \
static int N##_run(unsigned id) \
{ unsigned i,j,k; unsigned char *b=(unsigned char *)&N##_data.row; \
  unsigned char *q; fail_id=id; \
  if(sizeof(struct T)!=S || sizeof(struct N##_outer)!=4*(S+2))return 1; \
  for(j=0;j<4*(S+2);++j)b[j]=(j*7+3)&0777; \
  for(i=0;i<4;++i) { selector=i;k=selector; \
    fail_id=id+1; q=(unsigned char *)N##_address(selector); if(q!=b+4+S*i)return 1; \
    fail_id=id+2; q=(unsigned char *)N##_indirect(&N##_data.row,selector); if(q!=b+4+S*i)return 1; \
    fail_id=id+3; q=(unsigned char *)N##_post(&N##_data.row,&k); if(k!=i+1 || q!=b+4+S*i)return 1; \
    fail_id=id+4; if(N##_parameter(N##_data.row,selector))return 1; \
    fail_id=id+5; if(N##_local(selector))return 1; \
    fail_id=id+6; for(j=0;j<S;++j)if(q[j]!=((4+S*i+j)*7+3&0777))return 1; \
  } return 0; }
SHAPE(s,small,3)
SHAPE(c,cell,7)
SHAPE(l,large,11)
int main(void)
{
    if(s_run(10) || c_run(20) || l_run(30))return 1;
    fail_id=0;return 0;
}
