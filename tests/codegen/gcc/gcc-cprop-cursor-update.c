/* Preserve the update chain for a variadic cursor across calls.
   Both repeated double-width argument walkers should need at most
   seven words in their static function frames. */
/* codegen-require-regex: "(?im)^va_double:" */
/* codegen-require-regex: "(?im)^va_long_double:" */
/* codegen-forbid-regex: "(?im)^va_(?:long_)?double:[ \t]*\n[ \t]*add[ \t]+0?17,\[0*[1-7][0-7]+,," */
#include "../../semantic/upstream/varargs/va-arg-5.c"
