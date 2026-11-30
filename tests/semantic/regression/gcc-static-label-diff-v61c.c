/* Guest regression: the oracle uses integer word-address arithmetic, never
   C pointer subtraction.  Keep the original labels-3.c as a separate input. */
volatile unsigned fail_id;

/* The original upstream form, without requiring a second input file. */
static int __attribute__((noinline))
foo (int a)
{
  static const short ar[] = { &&l1 - &&l1, &&l2 - &&l1 };
  goto *(&&l1 + ar[a]);
 l1:
  return 1;
 l2:
  return 2;
}

static int __attribute__ ((noinline))
check (int which)
{
  static const short narrow[] = {
    &&one - &&two, 37, &&two - &&one, &&one - &&two,
    19, &&two - &&one, &&one - &&two
  };
  static const int words[] = { &&one - &&two, &&two - &&one };
  static const signed char bytes[] = { &&one - &&two, 7, &&two - &&one };
  long a = (unsigned long) &&one & 0777777;
  long b = (unsigned long) &&two & 0777777;
  long delta = 4 * (b - a);
  volatile int i;

  i = 0;
  if (narrow[i] != -delta || words[i] != -delta)
    return 10;
  i = 1;
  if (narrow[i] != 37 || words[i] != delta)
    return 11;
  i = 2;
  if (narrow[i] != delta)
    return 12;
  i = 3;
  if (narrow[i] != -delta)
    return 13;
  i = 4;
  if (narrow[i] != 19)
    return 14;
  i = 5;
  if (narrow[i] != delta)
    return 15;
  i = 6;
  if (narrow[i] != -delta)
    return 16;
  i = 0;
  if (bytes[i] != (signed char) -delta)
    return 17;
  i = 1;
  if (bytes[i] != 7)
    return 18;
  i = 2;
  if (bytes[i] != (signed char) delta)
    return 19;

  /* Both signs must be used for real computed dispatch. */
  if (which)
    {
      i = 0;
      goto *(&&two + narrow[i]);
    }
  i = 2;
  goto *(&&one + narrow[i]);
one:
  return which ? 1 : 20;
two:
  return which ? 21 : 2;
}

int main (void)
{
  int a = check (0), b = check (1);
  if (a != 2) { fail_id=a; return 1; }
  if (b != 1) { fail_id=b; return 1; }
  if (foo (0) != 1) { fail_id=22; return 1; }
  if (foo (1) != 2) { fail_id=23; return 1; }
  fail_id=0;
  return 0;
}
