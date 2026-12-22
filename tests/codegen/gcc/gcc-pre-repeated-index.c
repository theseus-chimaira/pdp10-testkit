/* A single-definition byte index used repeatedly in the same blocks
   should not need a bulk save frame for its quotient and remainder. */
/* codegen-require-regex: "(?im)^f2:" */
/* codegen-forbid-regex: "(?im)^f2:[ \t]*\n[ \t]*add[ \t]+0?17,\[0*(?:[3-7]|[1-7][0-7]+),," */
#include "../../semantic/validation-gcc/abi2/abi2_nested_calls_live_fields.c"
