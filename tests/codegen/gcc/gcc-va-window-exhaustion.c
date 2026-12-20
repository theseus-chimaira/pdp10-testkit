/* codegen-forbid-regex: '(?im)^take_(?:four|five):[ \t]*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:)[^\n]*\n)*?[ \t]+(?:lsh[ \t]+[0-7]+,-0?41\b|ldb[ \t]+[0-7]+,\[POINT[ \t]+2,[0-7]+,2\])' */
/* The full register window is exhausted by either fixed aggregate.
   Decoding the remaining-slot field cannot influence the result. */
#include "../../semantic/regression/gcc-va-window-exhaustion.c"
