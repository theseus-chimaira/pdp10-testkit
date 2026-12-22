/* The two 16-bit pointer difference routines should not reserve more
   than sixteen frame words merely to retain decoded pointer fields. */
/* codegen-require-regex: "(?im)^test_ptr_diff_s16:" */
/* codegen-require-regex: "(?im)^test_ptr_diff_us16:" */
/* codegen-forbid-regex: "(?im)^test_ptr_diff_(?:s16|us16):[ \t]*\n[ \t]*add[ \t]+0?17,\[0*(?:2[1-7]|[3-7][0-7]|[1-7][0-7]{2,}),," */
#include "../../semantic/runtime/runtime-byte-pointer-diff.c"
