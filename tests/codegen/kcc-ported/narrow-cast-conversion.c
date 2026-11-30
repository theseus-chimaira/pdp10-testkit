/* codegen-kcc-policy-only: yes */
/* KCC source and original assembly policies. */
/* codegen-require-regex: "(?ims)\\A(?:(?!^\\s*trne\\s*1,0*40$).)*^\\s*trne\\s*1,0*40$[^\\n]*\\n(?:(?!^\\s*trne\\s*1,0*40$).)*\\Z" "(?ims)\\A(?:(?!^\\s*trne\\s*1,0*400).)*^\\s*trne\\s*1,0*400[^\\n]*\\n(?:(?!^\\s*trne\\s*1,0*400).)*\\Z" "(?ims)\\A(?:(?!^\\s*andi\\s*1,0*77$).)*^\\s*andi\\s*1,0*77$[^\\n]*\\n(?:(?!^\\s*andi\\s*1,0*77$).)*^\\s*andi\\s*1,0*77$[^\\n]*\\n(?:(?!^\\s*andi\\s*1,0*77$).)*\\Z" "(?ims)\\A(?:(?!^\\s*andi\\s*1,0*777).)*^\\s*andi\\s*1,0*777[^\\n]*\\n(?:(?!^\\s*andi\\s*1,0*777).)*^\\s*andi\\s*1,0*777[^\\n]*\\n(?:(?!^\\s*andi\\s*1,0*777).)*\\Z" */
#include "pdp10-types.h"
typedef pdp10_int6_t s6;
typedef pdp10_uint6_t u6;
typedef pdp10_int9_t s9;
typedef pdp10_uint9_t u9;
int cs6(int x) { return (s6)x; }
int cu6(int x) { return (u6)x; }
int cs9(int x) { return (s9)x; }
int cu9(int x) { return (u9)x; }
