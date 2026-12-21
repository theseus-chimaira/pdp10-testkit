/* A frame byte pointer formed directly in an argument accumulator
   must not acquire a saved carrier solely for reuse across a call.
   The four-word local object needs no additional frame word. */
/* codegen-forbid-regex: "(?im)^main:\\s*\\n[ \\t]*add[ \\t]+0?17,\\[0?(?:[5-7]|[1-7][0-7]+),," */
#include "../../semantic/regression/byte_call_index.c"
