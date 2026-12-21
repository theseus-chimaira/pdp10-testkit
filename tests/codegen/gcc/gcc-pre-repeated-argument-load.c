/* Each call can load the fixed pointer directly into its argument
   accumulator instead of saving the pointer and derived coordinates. */
/* codegen-require-regex: "(?ims)^main:.*?move[ \t]+1,pointer.*?move[ \t]+1,pointer" */
/* codegen-forbid-regex: "(?im)^[ \t]*move[ \t]+0?1[0-6],pointer[ \t]*$" */
#include "../../semantic/upstream/pdp10/pdp10/20020527-1.c"
