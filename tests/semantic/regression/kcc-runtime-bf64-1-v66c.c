/* Native 71-bit port of bf64-1.c. Original kept unchanged.
 * Compare mathematical signed values, not 64-bit sign-extension patterns.
 * Do not skip the operations on a non-64-bit target. */
extern void abort(void);
struct tmp
{
  long long int pad : 12;
  long long int field : 52;
};

struct tmp2
{
  long long int field : 52;
  long long int pad : 12;
};

struct tmp
sub (struct tmp tmp)
{
  tmp.field |= 0x0008765412345678LL;
  return tmp;
}

struct tmp2
sub2 (struct tmp2 tmp2)
{
  tmp2.field |= 0x0008765412345678LL;
  return tmp2;
}

int main(void)
{
  struct tmp tmp = {0x123, 0xFFF000FFF000FLL};
  struct tmp2 tmp2 = {0xFFF000FFF000FLL, 0x123};

  tmp = sub (tmp);
  tmp2 = sub2 (tmp2);

  if (tmp.pad != 0x123 || tmp.field != -738197547393LL)
    abort ();
  if (tmp2.pad != 0x123 || tmp2.field != -738197547393LL)
    abort ();
  return 0;
}
