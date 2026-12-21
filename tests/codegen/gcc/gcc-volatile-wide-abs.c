/* An unavailable direct ABS pattern must not leave a speculative
   volatile pair load before the conditional-negate expansion.  Each
   word of the source is observed exactly once. */
/* codegen-require-regex: '(?im)^[ \t]*move[ \t]+[0-7]+,abs_source[ \t]*$' '(?im)^[ \t]*move[ \t]+[0-7]+,abs_source\+1[ \t]*$' */
/* codegen-forbid-regex: '(?ims)^[ \t]*move[ \t]+[0-7]+,abs_source[ \t]*$.*?^[ \t]*move[ \t]+[0-7]+,abs_source[ \t]*$' '(?ims)^[ \t]*move[ \t]+[0-7]+,abs_source\+1[ \t]*$.*?^[ \t]*move[ \t]+[0-7]+,abs_source\+1[ \t]*$' */
volatile long long abs_source;

long long read_abs(void)
{
  return __builtin_llabs(abs_source);
}
