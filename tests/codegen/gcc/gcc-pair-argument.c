/* The first ashl1 argument is a memory pair, not a prior register
   result.  Load it directly into the two ABI argument ACs rather than
   keeping a separate live pair and copying both words before the call. */
/* codegen-forbid-regex: '(?im)^[ \t]+move[ \t]+0?1,[ \t]*0?[0-7]+[ \t]*\n[ \t]+move[ \t]+0?2,[ \t]*0?[0-7]+[ \t]*\n[ \t]+pushj[ \t]+0?17,ashl1[ \t]*$' */
#include "../../semantic/runtime/runtime-reduce-dimode-shift-positive.c"
