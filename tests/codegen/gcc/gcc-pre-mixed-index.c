/* Do not allocate a bulk frame merely to retain both decompositions
   of one column index for byte and halfword array accesses. */
/* codegen-gcc-extra: "-std=c99" "-pedantic-errors" "-ffreestanding" */
/* codegen-require-regex: "(?im)^check:" */
/* codegen-forbid-regex: "(?im)^check:[ \t]*\n[ \t]*add[ \t]+0?17,\[0*(?:[3-7]|[1-7][0-7]+),," */
#include "../../semantic/regression/gcc-c99-native-row-stride-v1.c"
