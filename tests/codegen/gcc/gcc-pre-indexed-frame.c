/* Keep the fixed frame offset visible to induction optimization when
   both word-array accesses can share one indexed frame coordinate.
   Materializing both call arguments locally avoids two more saves.  */
/* codegen-require-regex: "(?im)^main:" */
/* codegen-forbid-regex: "(?im)^main:[ \t]*\n[ \t]*add[ \t]+0?17,\[0*(?:4[3-7]|[5-7][0-7]|[1-7][0-7]{2,}),," */
#include "../../semantic/runtime/runtime-reduce-blt-word-copy.c"
