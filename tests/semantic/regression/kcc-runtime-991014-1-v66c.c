/* Native port: exact huge layout without invalid pointer construction. */

#include <stddef.h>
#include <limits.h>
extern void abort(void);
typedef typeof(sizeof(char)) Size_t;

#define bufsize 1073741568UL /* exact original PDP-10 test extent */

struct huge_struct
{
  short buf[bufsize];
  int a;
  int b;
  int c;
  int d;
};

union huge_union
{
  int a;
  char buf[bufsize];
};

unsigned long union_size()
{
  return sizeof(union huge_union);
}

unsigned long str_size()
{
  return sizeof(struct huge_struct);
}

unsigned long str_a_offset()
{
  return offsetof(struct huge_struct, a);
}

int main(void)
{
  if (CHAR_BIT != 9 || sizeof(Size_t) != 4 ||
      sizeof(short) != 2 || sizeof(int) != 4)
    abort();
  if (union_size() != 1073741568UL ||
      str_size() != 2147483152UL ||
      str_a_offset() != 2147483136UL)
    abort();
  /* Check the exact sizeof value. bufsize is aligned on 256b. */
  if (union_size() != sizeof(char) * bufsize)
    abort();

  if (str_size() != sizeof(short) * bufsize + 4*sizeof(int))
    abort();

  if (str_a_offset() != sizeof(short) * bufsize)
    abort();  

  /* Use real representable objects to verify byte and word coordinates. */
  {
    struct small { short buf[254]; int a; } obj;
    if (offsetof(struct small, a) != 508 ||
        (char *)&obj.a - (char *)&obj != 508 ||
        (unsigned long)&obj.a - (unsigned long)&obj != 127)
      abort();
  }
  return 0;
}

