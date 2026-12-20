/* codegen-forbid-regex: "(?im)^main:\s*\n[ \t]*add[ \t]+0?17,\[0?(?:[5-7]|[1-7][0-7]+),," */
/* Independent division result pairs must not be live before their
   dividend is evaluated.  The original sparse-array regression
   has eight sequential floor-divmod loops, no large local object,
   and needs only two frame words.  Allow four for allocation
   variation, but reject the former 18-word artificial frame. */
#include "../../semantic/regression/gcc-sparse-static-v60z.c"
